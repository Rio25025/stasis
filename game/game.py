"""우주선 한 척의 상태와 하루의 규칙.

하루의 흐름
    낮   : 선원을 깨우고(wake) 사건을 푼다(resolve).
    저녁 : finish_day()가 일, 지시, 위험, 배급, 전력, 탐사, 회복을 차례로 정산한다.
    아침 : 밤 정산을 본 뒤 next_day()가 다음 날을 열고 그날의 사건을 고른다.

Game은 여러 선원과 자원이 함께 바뀌는 '순서'를 맡는다 (식당의 주방장).
선원 한 명의 상태는 Crew, 기록은 Journal, 사건·지형·위험·엔딩·지시는 각자의 클래스에 맡긴다.
Game은 Controller(입력)나 Renderer(그림)를 모른다. 그래서 화면 없이도 시험할 수 있다.
"""

import json
import random
from dataclasses import asdict
from pathlib import Path

from crew import HP_MAX, Crew
from diary import Diary
from ending import Ending
from event import Event
from expedition import Expedition
from journal import Journal
from memory import Memory
from order import Order
from story import STORY
from terrain import Terrain
from threat import Threat

# 방 7개. 이 순서로 이어져 있고, 끝(에어록)에서 다시 처음(함교)으로 돌아온다.
ROOMS = ["함교", "회의실", "선실", "동면실", "창고", "수리실", "에어록"]

# story.json의 데이터를 객체로 바꿔 둔다. 이름(id)으로 찾는다. 예) EVENTS["signal"]
TERRAINS = {}
for data in STORY["terrains"]:
    TERRAINS[data["name"]] = Terrain(data)
EVENTS = {}
for data in STORY["events"]:
    EVENTS[data["id"]] = Event(data)
THREATS = {}
for data in STORY["threats"]:
    THREATS[data["id"]] = Threat(data)
ORDERS = {}
for data in STORY["orders"]:
    ORDERS[data["id"]] = Order(data)
ENDINGS = []                       # 엔딩은 순서가 중요해서 목록 (위에서부터 조건을 본다)
for data in STORY["endings"]:
    ENDINGS.append(Ending(data))

# 규칙 숫자. 밸런스를 바꾸고 싶으면 코드 곳곳을 찾지 말고 여기만 고친다.
START_FOOD = 12
START_POWER = 24
START_PARTS = 4
FOOD_PER_DAY = 6       # 미라가 기르는 식량 (후유증·약하면 절반씩)
POWER_PER_DAY = 5      # 카이가 모으는 전력
REPAIR_PER_DAY = 2     # 도윤이 부품 1개로 고치는 양 (도윤이 죽으면 카이가 절반 속도로)
WAKE_COST = 4          # 한 명 깨우는 전력
SOLAR = 4              # 밤마다 태양광 전력
ENGINE_GOAL = 40       # 이만큼 고치면 출발할 수 있다 (tools/balance.py로 맞춘 값)
EVENTS_PER_DAY = 2     # 하루에 일어나는 사건 수 (조건이 맞는 것 중 최대)
DEADLINE = 30          # 이 날 밤이 지나면 폭풍


class Game:
    SAVE_VERSION = 17  # 저장 형식이 바뀔 때마다 올린다. 다른 형식의 파일은 읽지 않는다

    def __init__(self):
        """새 게임의 시작값."""
        self.day = 1
        self.phase = "day"         # "day"(낮) / "report"(밤 정산) / "end"(끝)
        self.ending = ""           # 끝났으면 엔딩 id
        self.food = START_FOOD
        self.power = START_POWER
        self.parts = START_PARTS
        self.engine = 0
        self.crew = []             # 선원 8명 (처음엔 다 잠들어 있다)
        for data in STORY["crew"]:
            self.crew.append(Crew(data["name"]))
        self.journal = Journal(self.resources())
        self.memory = Memory()
        self.trip = None           # 밖에 나간 탐사 (Expedition). 한 번에 한 팀, 없으면 None
        self.today = []            # 오늘 일어난 사건 id
        self.resolved = []         # 오늘 푼 사건 id
        self.done_events = []      # 지금까지 일어난 사건 id (같은 사건은 한 번만)

    def resources(self):
        return {"food": self.food, "power": self.power, "parts": self.parts, "engine": self.engine}

    def add_resource(self, name, amount):
        """자원 하나를 바꾼다 ("food", "power", "parts", "engine"). 0 아래로는 내려가지 않는다."""
        if name == "food":
            self.food = max(0, self.food + amount)
        elif name == "power":
            self.power = max(0, self.power + amount)
        elif name == "parts":
            self.parts = max(0, self.parts + amount)
        elif name == "engine":
            self.engine = max(0, self.engine + amount)

    # ------------------------------------------------------------ 선원 찾기
    def find(self, name):
        """이름으로 선원 객체를 찾는다. 예) game.find("잭").hp"""
        for person in self.crew:
            if person.name == name:
                return person
        return None

    def awake_crew(self):
        """깨어 있는 사람 (탐사 나간 사람 포함)."""
        people = []
        for person in self.crew:
            if person.awake:
                people.append(person)
        return people

    def is_away(self, person):
        return self.trip is not None and self.trip.member == person.name

    def on_ship(self, name):
        """깨어 있고, 탐사 나가지 않고 배에 있는가."""
        person = self.find(name)
        return person.awake and not self.is_away(person)

    def eaters(self):
        """배에 있는 깨어 있는 사람. 저녁 배급 대상이고, 일을 하는 사람들이다."""
        people = []
        for person in self.awake_crew():
            if not self.is_away(person):
                people.append(person)
        return people

    def place(self, person):
        """지금 있는 방. 보통은 자기 방이고, "gather" 사건이 있는 날은 엮인 사람들이 사건 방에 모인다."""
        for event_id in self.today:
            event = EVENTS[event_id]
            if event.gather and event.involves(person.name):
                return event.room
        return person.home

    def people_in(self, room):
        people = []
        for person in self.eaters():
            if self.place(person) == room:
                people.append(person)
        return people

    # ------------------------------------------------------------ 체력, 죽음
    def change_hp(self, person, amount):
        """체력을 바꾸고 밤 정산에 하트를 남긴다. 0이 되면 죽는다."""
        if amount == 0 or person.dead:
            return
        self.journal.mark(person.name, "하트", amount)
        died = person.change_hp(amount)
        if died:
            self._die(person)

    def _die(self, person):
        """죽으면 동료들이 선장을 덜 따른다. 가까운 사이면 더 (−2)."""
        self.journal.mark(person.name, "해골")
        self.journal.note("death", person.name)
        self.set_order(person, "")
        person.awake = False
        person.dead = True
        if self.is_away(person):
            self._lost_outside(person)      # 탐사 중에 죽었으면 돌아오지 못한 것
        for other in self.eaters():
            if person.name in other.close:
                other.change_affinity(-2)
            else:
                other.change_affinity(-1)

    # ------------------------------------------------------------ 지시
    def orders_for(self, person):
        """그 사람에게 내릴 수 있는 지시들."""
        orders = []
        for order in ORDERS.values():
            if order.who == person.name:
                orders.append(order)
        return orders

    def set_order(self, person, order_id):
        """지시를 건다 ("" 이면 거둔다). 걸려 있는 동안 지시의 기억("remember")을 배가 기억한다.
        받을 때 하는 말을 돌려준다."""
        if person.order != "":
            for fact in ORDERS[person.order].facts:
                self.memory.forget(fact)             # 거두면 그 기억도 잊는다
        person.order = order_id
        if order_id == "":
            return []
        for fact in ORDERS[order_id].facts:
            self.memory.remember(fact, self.day)
        return ORDERS[order_id].say

    # ------------------------------------------------------------ 동면실
    def wake(self, index):
        """캡슐에서 깨운다. 전력 4. 결과를 노아의 말로 돌려준다."""
        person = self.crew[index]
        if person.dead or person.awake:
            return "깨울 수 없습니다."
        if self.power < WAKE_COST:
            return "전력 4가 부족합니다."
        self.power = self.power - WAKE_COST
        person.wake()
        self.journal.note("woke", person.name)
        return f"{person.name} 각성. 오늘과 내일은 일을 절반만 합니다."

    def hibernate(self, index):
        """다시 재운다. 탐사 중이거나 사건에 엮인 사람은 못 재운다."""
        person = self.crew[index]
        if self.is_away(person) or self.event_of(person) is not None:
            return f"{person.name}은(는) 지금 재울 수 없습니다."
        self.set_order(person, "")
        person.sleep()
        self.journal.note("slept", person.name)
        return f"{person.name} 재동면."

    # ------------------------------------------------------------ 사건(!)
    def pick_events(self):
        """조건이 맞는 사건 중 최대 2개. 한 사람이 두 사건에 엮이지 않게 한다.
        운은 날짜로 정한다: 같은 날이면 다시 불러와도 같은 사건이 나온다."""
        candidates = []
        for event in EVENTS.values():
            if event.can_happen(self):
                candidates.append(event)
        random.Random(self.day).shuffle(candidates)    # 날짜를 씨앗으로 섞는다
        self.today = []
        self.resolved = []
        busy = []                                      # 오늘 이미 사건에 엮인 사람
        for event in candidates:
            if len(self.today) == EVENTS_PER_DAY:
                break
            someone_busy = False
            for name in event.who:
                if name in busy:
                    someone_busy = True
            if not someone_busy:
                self.today.append(event.id)
                self.done_events.append(event.id)      # 같은 사건은 한 번만
                for name in event.who:
                    busy.append(name)

    def open_events(self):
        """오늘 사건 중 아직 안 푼 것. 이게 남아 있으면 하루를 마칠 수 없다."""
        waiting = []
        for event_id in self.today:
            if event_id not in self.resolved:
                waiting.append(event_id)
        return waiting

    def event_of(self, person):
        """그 사람이 엮인 안 푼 사건 (없으면 None)."""
        for event_id in self.open_events():
            if EVENTS[event_id].involves(person.name):
                return event_id
        return None

    def event_in(self, room):
        """그 방에서 기다리는 안 푼 사건 (없으면 None)."""
        for event_id in self.open_events():
            if EVENTS[event_id].room == room:
                return event_id
        return None

    def choices(self, event_id):
        return EVENTS[event_id].choices(self)

    def resolve(self, event_id, number):
        """선택지를 고른다. 효과를 적용하고 결과 대사를 돌려준다."""
        choice = self.choices(event_id)[number]
        self._apply(choice)
        self.resolved.append(event_id)
        return choice.get("result", [])

    def _targets(self, name):
        """사건 결과의 이름: "모두"면 배에 있는 사람 전부, 아니면 그 사람 한 명."""
        if name == "모두":
            return self.eaters()
        return [self.find(name)]

    def _apply(self, data):
        """사건·위험 결과를 적용한다: 자원("effects"), 체력("hp"), 호감도("affinity"), 기억("remember").
        자원은 0 아래로, 엔진은 목표 위로 가지 않는다. 잠든 사람에게는 효과가 없다."""
        effects = data.get("effects", {})
        for resource in effects:
            self.add_resource(resource, effects[resource])
        if self.engine > ENGINE_GOAL:
            self.engine = ENGINE_GOAL
        hp_table = data.get("hp", {})
        for name in hp_table:
            for person in self._targets(name):
                if person.awake:
                    self.change_hp(person, hp_table[name])
        affinity_table = data.get("affinity", {})
        for name in affinity_table:
            for person in self._targets(name):
                if person.awake:
                    person.change_affinity(affinity_table[name])
        for fact in data.get("remember", []):
            self.memory.remember(fact, self.day)

    def room_lines(self, room):
        """방 살펴보기: 사람이 있으면 한 명씩 한마디, 없으면 방 안내.
        위험의 흔적이 있는 방이면 흔적과, 그걸 읽는 사람(잭·소피아)의 해석을 덧붙인다.
        [["말하는 사람", "대사"], ...] 말하는 사람이 ""이면 서술."""
        lines = []
        people = self.people_in(room)
        for person in people:
            lines.append([person.name, person.chat_line(self.day)])
        if len(people) == 0:
            lines.append(["", STORY["rooms"][room]])
        for threat in THREATS.values():
            clues = threat.clues_in(self, room)
            if len(clues) > 0:
                for clue in clues:
                    lines.append(["", clue])
                for line in threat.readings(self):
                    lines.append(line)
        return lines

    # ------------------------------------------------------------ 저녁: 탐사
    def can_explore(self, person):
        """탐사를 보낼 수 있는 사람: 배에 있고 체력 2 이상, 사건에 엮이지 않은 사람."""
        return person in self.eaters() and person.hp >= 2 and self.event_of(person) is None

    def trips(self):
        """보낼 수 있는 (지형, 선원 번호) 전부. 이미 한 팀이 나가 있으면 없다."""
        choices = []
        if self.trip is not None:
            return choices
        for land in TERRAINS:
            for index, person in enumerate(self.crew):
                if self.can_explore(person):
                    choices.append((land, index))
        return choices

    def trip_risk(self, index, land):
        """사고 확률(%). 저녁 화면의 위험 표시와 실제 결과가 같은 계산을 쓴다."""
        return TERRAINS[land].risk_for(self.crew[index], self.on_ship("소피아"))

    def send(self, index, land):
        """탐사를 보낸다. 밤 정산에 지형 + 배낭을, 아침 일지에 출발 쪽을 남긴다."""
        if (land, index) not in self.trips():
            return False
        person = self.crew[index]
        self.trip = Expedition(person.name, land, TERRAINS[land].days)
        self.journal.mark(person.name, TERRAINS[land].icon)
        self.journal.mark(person.name, "배낭")
        self.journal.note("trip_out", person.name, land)
        return True

    def default_fed(self):
        """저녁 화면의 처음 값: 식량이 되는 만큼 앞사람부터 먹인다."""
        names = []
        for person in self.eaters():
            if len(names) < self.food:
                names.append(person.name)
        return names

    # ------------------------------------------------------------ 밤 정산
    def finish_day(self, fed=None, trip=None):
        """하루를 정산한다. 안 푼 사건이 있으면 아무것도 하지 않는다.
        fed: 먹일 사람 이름 목록 (None이면 처음 값), trip: (지형, 선원 번호) 또는 None.
        순서가 중요하다: 일해서 번 자원과 위험으로 잃은 자원을 먼저 반영해야 배급할 양이 맞다.
        돌려주는 값: 위험이 덮친 대사 (밤 정산 전에 보여 준다)."""
        if self.phase != "day" or len(self.open_events()) > 0:
            return []
        engine_before = self.engine
        # 1. 일 (탐사 중이면 탐사 하루)
        for person in self.awake_crew():
            if self.is_away(person):
                self._expedition_day(person)
            elif person.hp > 1:              # 하트 1개면 일을 못 한다
                self._work(person)
        # 2. 걸어 둔 지시
        for person in self.eaters():
            if person.order != "" and person.hp > 1:
                ORDERS[person.order].apply(self, person)
        if self.engine > ENGINE_GOAL:
            self.engine = ENGINE_GOAL
        self._note_engine(engine_before)
        # 3. 위험 → 4. 배급 → 5. 전력 → 6. 탐사 출발 → 7. 회복
        lines = self._threats()
        if fed is None:
            fed = self.default_fed()
        self._feed(fed)
        self._use_power()
        if trip is not None:
            self.send(trip[1], trip[0])      # 새 탐사대는 회복 전에 떠나서 오늘 밤 회복을 못 받는다
        self._recover()
        for person in self.awake_crew():
            if person.recovery > 0:
                person.recovery = person.recovery - 1   # 후유증이 하루씩 풀린다
        self.phase = "report"
        return lines

    def _work(self, person):
        """역할대로 하루 일한다. 후유증 중이면 절반, 약하면 또 절반 (둘 다면 1/4).
        레아·에밀·잭·소피아·마르코는 자원을 만들지 않고, 배에 있는 것만으로 도움이 된다."""
        divisor = 1
        if person.recovery > 0:
            divisor = divisor * 2
        if person.weak:
            divisor = divisor * 2
        if person.name == "미라":
            amount = FOOD_PER_DAY // divisor
            self.food = self.food + amount
            self.journal.mark("미라", "통조림", amount)
        elif person.name == "카이":
            amount = POWER_PER_DAY // divisor
            self.power = self.power + amount
            self.journal.mark("카이", "배터리", amount)
            if self.find("도윤").dead:
                self._repair(divisor * 2, "카이")    # 고칠 사람이 없으면 카이가 남는 시간에 (절반 속도)
        elif person.name == "도윤":
            self._repair(divisor, "도윤")

    def _repair(self, divisor, worker):
        """부품 1개로 엔진을 고친다. 고칠 양이 0이면(너무 약하면) 부품을 버리지 않게 손대지 않는다."""
        amount = REPAIR_PER_DAY // divisor
        if amount > ENGINE_GOAL - self.engine:
            amount = ENGINE_GOAL - self.engine          # 목표보다 더 고치지는 않는다
        if amount <= 0 or self.parts == 0:
            return
        self.parts = self.parts - 1
        self.engine = self.engine + amount
        self.journal.mark(worker, "엔진", amount)
        if worker != "도윤" and not self.memory.knows("대신_수리"):
            self.memory.remember("대신_수리", self.day)      # 처음 대신 고친 날만 일지에 쓴다
            self.journal.note("backup_repair", worker)

    def _note_engine(self, before):
        """엔진 수리가 시작·절반·거의 완성 문턱을 넘은 날 일지에 메모한다 (가장 높은 문턱 하나만)."""
        stages = [
            (ENGINE_GOAL * 5 // 6, "engine_almost"),
            (ENGINE_GOAL // 2, "engine_half"),
            (1, "engine_start"),
        ]
        for threshold, kind in stages:
            if before < threshold <= self.engine:
                self.journal.note(kind, "도윤")
                return

    def _threats(self):
        """오늘이 덮치는 날인 위험을 처리한다. 결과를 적용하고, 지나갔다고 기억한다."""
        lines = []
        for threat in THREATS.values():
            if threat.strike != self.day or not threat.active(self):
                continue
            outcome = threat.outcome(self)
            self._apply(outcome)
            self.memory.remember(threat.id + "_끝", self.day)
            effects = outcome.get("effects", {})
            if effects.get("food", 0) != 0 or effects.get("parts", 0) != 0:
                self.journal.note("threat_damage")
            else:
                self.journal.note("threat_blocked")
            for line in outcome.get("lines", []):
                lines.append(line)
        return lines

    def _feed(self, fed):
        """저녁 배급. 먹은 사람은 굶은 날이 0, 못 먹은 사람은 체력 1과 호감도 1이 깎인다.
        저녁 화면에서 고른 뒤 식량이 줄었을 수 있어서, 남은 식량만큼만 다시 센다."""
        served = []
        for person in self.eaters():
            if person.name in fed and len(served) < self.food:
                served.append(person.name)
        self.food = self.food - len(served)
        for person in self.eaters():
            if person.name in served:
                person.eat()
            else:
                person.hungry = person.hungry + 1
                self.journal.mark(person.name, "빈그릇")
                if person.hungry >= 3:
                    self.journal.note("starving_long", person.name)
                else:
                    self.journal.note("starved", person.name)
                person.change_affinity(-1)
                self.change_hp(person, -1)       # 0이 되면 굶어 죽는다

    def power_need(self):
        """밤 전력 소비 = 기본 2 + 깨어 있는 사람 수."""
        return 2 + len(self.awake_crew())

    def _use_power(self):
        """밤 전력: 태양광 +4, 소비는 power_need(). 모자라면 뒤쪽 사람부터 다시 잠든다.
        전력이 모자라서 죽지는 않는다 (안전장치가 캡슐로 돌려보낸다)."""
        people = self.eaters()
        people.reverse()                         # 뒤쪽 사람부터
        for person in people:
            if self.power + SOLAR >= self.power_need():
                break
            self.set_order(person, "")
            person.sleep()
            self.journal.mark(person.name, "배터리", "x")
            self.journal.note("power_short", person.name)
        self.power = max(0, self.power + SOLAR - self.power_need())

    def _recover(self):
        """밤마다: 체력 회복(가까운 사람이 있으면 빨리), 에밀의 치료, 레아의 다독임."""
        people = self.eaters()
        for person in people:
            friend_here = False
            for name in person.close:
                if self.on_ship(name):
                    friend_here = True
            if person.can_heal(friend_here):
                self.change_hp(person, 1)
                person.rest = 0
                self.journal.note("healed", person.name)
        if self.on_ship("에밀"):
            patient = None                       # 가장 많이 다친 사람 (체력이 제일 낮은 사람)
            for person in people:
                if person.hp < HP_MAX:
                    if patient is None or person.hp < patient.hp:
                        patient = person
            if patient is not None:
                self.change_hp(patient, 1)
                self.journal.note("healed", patient.name)
        if self.on_ship("레아"):
            saddest = None                       # 가장 서운한 사람 (호감도가 제일 낮은 사람)
            for person in people:
                if person.name != "레아":
                    if saddest is None or person.affinity < saddest.affinity:
                        saddest = person
            if saddest is not None:
                saddest.change_affinity(1)

    # ------------------------------------------------------------ 탐사 진행
    def _expedition_day(self, person):
        """탐사 중인 사람의 하루. 돌아올 날이면 사고 굴림 → 얻은 것 → 귀환 대사."""
        trip = self.trip
        land = TERRAINS[trip.land]
        if not trip.pass_day():
            self.journal.mark(person.name, land.icon)       # 아직 밖에 있다: 지형 + 배낭
            self.journal.mark(person.name, "배낭")
            return
        risk = land.risk_for(person, self.on_ship("소피아"))
        # 같은 날, 같은 사람, 같은 지형이면 저장을 다시 불러와도 결과가 같다.
        roll = random.Random(f"{self.day}-{person.name}-{trip.land}").randint(1, 100)
        damage = Expedition.damage(roll, risk, self.on_ship("에밀"))
        food, parts = land.loot_for(person, self.on_ship("마르코"))   # 함수가 값 두 개를 돌려주면 이렇게 나눠 받는다
        if damage > 0:
            self.change_hp(person, -damage)        # 0이 되면 _die → _lost_outside
            if person.dead:
                return
            food = food // 2                       # 다쳐서 오면 얻은 것도 절반
            parts = parts // 2
        self.food = self.food + food
        self.parts = self.parts + parts
        self.journal.mark(person.name, land.icon)
        if food > 0:
            self.journal.mark(person.name, "통조림", food)
        if parts > 0:
            self.journal.mark(person.name, "부품", parts)
        if damage > 0:
            kind = "hurt"
        else:
            kind = "ok"
        for line in land.story_lines(kind, person.name):
            self.journal.news.append(line)
        self.journal.note("trip_" + kind, person.name, land.name)
        self.trip = None

    def _lost_outside(self, person):
        """탐사에서 돌아오지 못했다."""
        land = TERRAINS[self.trip.land]
        self.journal.mark(person.name, land.icon)
        for line in land.story_lines("lost", person.name):
            self.journal.news.append(line)
        self.journal.note("trip_lost", person.name, land.name)
        self.trip = None

    # ------------------------------------------------------------ 아침 일지
    def diary_pages(self):
        """오늘 아침 선장 일지 쪽들. 어젯밤 메모는 여기서 꺼내 쓰고 비운다."""
        return Diary(self).write(self.journal.take_notes())

    def today_omens(self):
        """오늘 사건과 위험의 전조 글 (일지 마지막 쪽들)."""
        omens = []
        for event_id in self.today:
            if EVENTS[event_id].omen != "":
                omens.append(EVENTS[event_id].omen)
        for threat in THREATS.values():
            text = threat.omen_for(self)
            if text != "":
                omens.append(text)
        return omens

    def days_left(self):
        """폭풍까지 남은 날 (오늘 포함). 30일 차 아침이면 1."""
        return DEADLINE - self.day + 1

    # ------------------------------------------------------------ 출발과 엔딩
    def can_launch(self):
        """낮이고, 엔진을 다 고쳤고, 배에 깨어 있는 사람이 있으면 출발할 수 있다."""
        return self.phase == "day" and self.engine >= ENGINE_GOAL and len(self.eaters()) > 0

    def launch(self):
        """출발한다. 잠든 사람은 캡슐째 함께 가고, 탐사 중인 사람은 남겨진다."""
        if not self.can_launch():
            return False
        self.ending = self.choose_ending("launch")
        self.phase = "end"
        return True

    def lost_crew(self):
        """잃은 사람: 죽었거나, 탐사 중이라 남겨지는 사람."""
        lost = []
        for person in self.crew:
            if person.dead or self.is_away(person):
                lost.append(person)
        return lost

    def choose_ending(self, when):
        """끝나는 방식(when)에 맞는 엔딩 중 처음으로 조건이 맞는 것의 id."""
        for ending in ENDINGS:
            if ending.matches(self, when):
                return ending.id
        return when

    def ending_info(self):
        for ending in ENDINGS:
            if ending.id == self.ending:
                return ending
        return None

    def next_day(self):
        """밤 정산을 본 뒤 다음 날로. 전원 사망이나 30일이 지나면 끝."""
        if self.phase != "report":
            return
        all_dead = True
        for person in self.crew:
            if not person.dead:
                all_dead = False
        if all_dead:
            self.ending = self.choose_ending("dead")
        elif self.day >= DEADLINE:
            self.ending = self.choose_ending("storm")
        if self.ending != "":
            self.phase = "end"
            return
        self.day = self.day + 1
        self.phase = "day"
        self.journal.new_day(self.resources())
        self.pick_events()

    # ------------------------------------------------------------ 저장
    PLAIN = ["day", "phase", "ending", "food", "power", "parts", "engine", "today", "resolved", "done_events"]

    def save(self, path, label=""):
        """JSON 파일로 저장한다. label: 발표 장면 이름 (평소 저장에는 없다).
        새 파일(.tmp)을 다 쓴 뒤 바꿔 끼워서, 저장 중 전원이 나가도 예전 파일은 남는다."""
        data = {
            "day": self.day, "phase": self.phase, "ending": self.ending,
            "food": self.food, "power": self.power, "parts": self.parts, "engine": self.engine,
            "today": self.today, "resolved": self.resolved, "done_events": self.done_events,
        }
        # dataclass는 asdict()로 사전이 된다.
        data["crew"] = []
        for person in self.crew:
            data["crew"].append(asdict(person))
        data["journal"] = asdict(self.journal)
        data["memory"] = asdict(self.memory)
        if self.trip is not None:
            data["trip"] = asdict(self.trip)
        else:
            data["trip"] = None
        payload = {"version": self.SAVE_VERSION, "label": label, "game": data}
        temporary = Path(path).with_suffix(".tmp")
        temporary.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        temporary.replace(path)

    @staticmethod   # Game.load(경로)처럼 객체 없이 불러서 새 Game을 만든다
    def load(path):
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        if payload.get("version") != Game.SAVE_VERSION:
            raise ValueError("저장 형식이 다릅니다.")
        data = payload["game"]
        game = Game()
        game.day = data["day"]
        game.phase = data["phase"]
        game.ending = data["ending"]
        game.food = data["food"]
        game.power = data["power"]
        game.parts = data["parts"]
        game.engine = data["engine"]
        game.today = data["today"]
        game.resolved = data["resolved"]
        game.done_events = data["done_events"]
        # 사전을 다시 객체로: Crew(**사전)은 Crew(name=..., awake=..., ...)와 같다.
        game.crew = []
        for person in data["crew"]:
            game.crew.append(Crew(**person))
        game.journal = Journal(**data["journal"])
        game.memory = Memory(**data["memory"])
        if data["trip"] is not None:
            game.trip = Expedition(**data["trip"])
        return game

    @staticmethod
    def read_label(path):
        """저장 파일의 장면 이름만 읽는다 (발표 장면 목록). 없으면 파일 이름."""
        try:
            payload = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return Path(path).stem
        label = payload.get("label", "")
        if label == "":
            return Path(path).stem
        return label
