"""STASIS/30 게임 규칙의 지휘자. 화면/LCD 없이도 테스트할 수 있다.

Game은 '배 전체'와 '하루의 흐름'을 맡는다. 한 사람, 사건 하나, 지형 하나의 일은 각자의 클래스가 한다.
    crew.py       Crew        선원 한 명 (체력, 호감도, 깨우기·재우기)
    event.py      Event       사건 하나 (일어날 수 있나, 고를 수 있는 선택지)
    terrain.py    Terrain     탐사 지형 하나 (위험, 가져오는 것, 돌아와서 하는 말)
    expedition.py Expedition  밖에 나가 있는 탐사 한 팀
    journal.py    Journal     하루 일지 (글 기록, 그림 기록, 아침 자원, 아침 이야기)
    memory.py     Memory      배가 기억하는 일 (예전에 고른 것, 지나간 위험)
    threat.py     Threat      다가오는 위험 하나 (흔적, 읽는 사람, 덮치는 날, 결과)
    ending.py     Ending      엔딩 하나 (어떻게 끝났나 + 조건 + 장면)
    order.py      Order       선장이 내리는 지시 하나 (매일 밤 효과)

하루의 흐름:
    낮   : 방을 돌며 사건(!)을 해결한다. 동면실에서 깨우거나 재울 수 있다.
    저녁 : finish_day(), 선원들이 각자 역할대로 일하고, 배급하고, 탐사를 보낸다.
    밤   : 보고를 확인하면 next_day(), 다음 날 사건을 고른다.
"""

import json
import random
from dataclasses import asdict
from pathlib import Path

from crew import AFFINITY_MAX, HOME, HP_MAX, RECOVERY_DAYS, Crew
from ending import Ending
from event import Event
from expedition import FLARE_POWER, GEAR, Expedition
from journal import Journal
from memory import Memory
from order import Order
from story import STORY
from terrain import Terrain
from threat import Threat

# 낮에 좌우로 둘러보는 방 7개. 이 순서대로 이어져 있고, 끝에서 다시 처음으로 돌아온다.
ROOMS = ("함교", "회의실", "선실", "동면실", "창고", "수리실", "에어록")
# story.json의 지형·사건을 객체로 바꿔 둔다. 이름(id)으로 찾는다.
TERRAINS = {data["name"]: Terrain(data) for data in STORY["terrains"]}   # 탐사할 수 있는 지형 4개
EVENTS = {data["id"]: Event(data) for data in STORY["events"]}          # 사건(!) 목록
THREATS = {data["id"]: Threat(data) for data in STORY["threats"]}       # 다가오는 위험들
ENDINGS = [Ending(data) for data in STORY["endings"]]                   # 엔딩들 (위에서부터 조건 확인)
ORDERS = {data["id"]: Order(data) for data in STORY["orders"]}          # 선원에게 내릴 수 있는 지시들

# 규칙을 바꾸고 싶으면 숫자를 코드 곳곳에서 찾지 말고 이 상수를 수정한다.
WAKE_COST = 4                # 한 명 깨우는 데 드는 전력
SOLAR = 4                    # 밤마다 태양광으로 들어오는 전력
ENGINE_GOAL = 12
SURVEY_DAYS = 3              # 소피아가 조사한 지형에 ★ 보너스가 붙어 있는 날 수
EVENTS_PER_DAY = 2           # 하루에 일어나는 사건 수 (조건이 맞는 것만, 최대 이만큼)
DEADLINE = 30
VOTE_AVERAGE = 3             # 배에 있는 사람들의 평균 호감도가 이 이하면 불신임 경고
VOTE_GRACE = 2               # 경고 뒤 이만큼 밤이 지나도 못 올리면 투표로 노아가 강제 종료된다
VOTE_MIN_CREW = 3            # 배에 있는 사람이 이보다 적으면 투표는 없다


class Game:
    """하루의 흐름과 배 전체의 자원을 맡는다. Controller/Renderer를 import하지 않는다."""

    def __init__(self):
        # 새 게임의 시작값.
        self.day = 1
        self.phase = "day"
        self.food = 12
        self.power = 24
        self.parts = 8
        self.engine = 0
        # 리스트 컴프리헨션: story.json의 8명을 각각 Crew 객체로 만든다.
        self.crew = [Crew(person["name"]) for person in STORY["crew"]]
        self.journal = Journal(self.resources())   # 하루 일지
        self.trip = None        # 밖에 나가 있는 탐사 (Expedition). 한 번에 한 팀, 없으면 None
        self.memory = Memory()  # 배가 기억하는 일
        self.surveyed = {}      # 소피아가 조사한 지형 → ★ 보너스가 남은 날
        self.has_tool = True    # 배에 공구가 있는가 (탐사에서 잃을 수 있다)
        self.today = []         # 오늘 일어난 사건 id 목록
        self.resolved = []      # 오늘 해결한 사건 id
        self.done_events = []   # 지금까지 일어났던 사건 id (같은 사건은 한 번만)
        self.distrust = 0       # 평균 호감도가 낮은 채로 지난 밤 수 (불신임 투표 카운트다운)
        self.vote_left = 0      # 불신임 투표까지 남은 날 (0이면 경고 없음)
        self.ending = ""        # 끝났으면 엔딩 id (story.json의 "endings"), 아직이면 ""

    @property
    def report(self):
        """오늘의 글 기록 (일지의 lines를 바로 꺼내 보는 지름길)."""
        return self.journal.lines

    def resources(self):
        """지금 자원: 식량, 전력, 부품, 엔진."""
        return {"food": self.food, "power": self.power, "parts": self.parts, "engine": self.engine}

    # ------------------------------------------------------------ 선원 찾기
    def find(self, name):
        """이름으로 선원을 찾는다."""
        return next(person for person in self.crew if person.name == name)

    def awake_crew(self):
        """깨어 있는 선원 (탐사 나간 사람 포함)."""
        return [person for person in self.crew if person.awake]

    def is_away(self, person):
        """그 사람이 지금 탐사 나가 있는가."""
        return self.trip is not None and self.trip.member == person.name

    def on_ship(self, name):
        """그 선원이 깨어 있고, 탐사 나가지 않고 배에 있는가."""
        person = self.find(name)
        return person.awake and not self.is_away(person)

    def eaters(self):
        """배에 있는 깨어 있는 선원. 저녁 배급 대상이기도 하다. (탐사 나간 사람은 밖에서 해결한다)"""
        return [person for person in self.awake_crew() if not self.is_away(person)]

    def place(self, person):
        """그 사람이 지금 있는 곳. 보통은 자기 방.
        사건에 "gather": true가 있으면, 그날은 엮인 사람들이 사건 장소에 모여 있다 (다툼처럼)."""
        if self.is_away(person):
            return "탐사지"
        for event_id in self.today:
            event = EVENTS[event_id]
            if event.gather and event.involves(person.name):
                return event.room
        return person.home

    def people_in(self, room):
        """그 방에 지금 있는 선원 목록."""
        return [person for person in self.awake_crew() if self.place(person) == room]

    # ------------------------------------------------------------ 체력과 호감도 (배 전체에 미치는 일)
    def change_hp(self, person, amount):
        """체력을 바꾸고 일지에 남긴다. 0이 되면 죽는다."""
        if not amount or person.dead:
            return
        died = person.change_hp(amount)
        self.journal.mark(person.name, "하트", amount)
        if died:
            self._die(person)

    def change_affinity(self, person, amount):
        """호감도를 바꾸고, 경계선을 넘으면 일지에 남긴다."""
        crossed = person.change_affinity(amount)
        if crossed == "low":
            self.journal.write(f"경고 · {person.name}의 호감도가 바닥이다")
            self.journal.mark(person.name, "찡그림")
        elif crossed == "high":
            self.journal.write(f"{person.name} · 선장을 믿기 시작했다")
            self.journal.mark(person.name, "웃음")

    def average_affinity(self):
        """배에 있는 깨어 있는 사람들의 평균 호감도."""
        people = self.eaters()
        return sum(person.affinity for person in people) / len(people) if people else AFFINITY_MAX

    def _die(self, person):
        """체력이 0이 되어 죽었다. 동료들은 슬퍼하고 선장을 덜 좋아하게 된다. 가까운 사람은 더."""
        self.journal.write(f"{person.name} · 사망")
        self.journal.mark(person.name, "해골")
        self.set_order(person, "")
        person.awake, person.dead = False, True
        if self.is_away(person):
            self._lost_outside(person)
        for other in self.eaters():
            self.change_affinity(other, -1)
            if person.name in other.close:
                self.change_affinity(other, -1)

    # ------------------------------------------------------------ 동면관
    def wake(self, index):
        """캡슐에서 깨운다. 전력 4 소비, 후유증 이틀."""
        person = self.crew[index]
        if person.dead:
            return f"{person.name}의 캡슐은 비어 있습니다."
        if person.awake:
            return "이미 깨어 있습니다."
        if self.power < WAKE_COST:
            return "각성에 필요한 전력 4가 부족합니다."
        self.power -= WAKE_COST
        person.wake()
        return f"{person.name} 각성. 오늘과 내일은 작업량이 절반입니다."

    def hibernate(self, index):
        """다시 캡슐에 넣는다. 탐사 중이거나 사건에 엮인 사람은 못 넣는다."""
        person = self.crew[index]
        if not person.awake:
            return "이미 동면 중입니다."
        if self.is_away(person):
            return f"{person.name}은(는) 탐사 중이라 재울 수 없습니다."
        if self.event_of(person):
            return f"{person.name}은(는) 지금 사건에 엮여 있습니다. 먼저 해결하세요."
        self.set_order(person, "")
        person.sleep()
        return f"{person.name} 재동면. 다시 깨우면 후유증이 이틀 적용됩니다."

    # ------------------------------------------------------------ 저녁: 배급과 탐사 준비
    def default_fed(self):
        """저녁 화면의 기본값: 식량이 되는 만큼 앞사람부터 먹인다."""
        return [person.name for person in self.eaters()[:self.food]]

    def can_explore(self, person):
        """탐사를 보낼 수 있는 사람: 배에 있고, 체력이 하트 2개 이상이고, 사건에 엮이지 않음."""
        return person.awake and not self.is_away(person) and person.hp >= 2 and not self.event_of(person)

    def trips(self):
        """저녁 화면에서 고를 수 있는 탐사: [(지형, 선원 번호), ...]. 한 번에 한 팀만 나간다."""
        if self.trip is not None:
            return []
        return [(land, index) for land in TERRAINS
                for index, person in enumerate(self.crew) if self.can_explore(person)]

    def gear_slots(self):
        """들고 갈 수 있는 장비 칸 수. 마르코(탐사 관리)가 배에 있으면 짐을 잘 꾸려 2칸."""
        return 2 if self.on_ship("마르코") else 1

    def gear_cost(self, land, gear):
        """장비의 값: (식량, 전력)."""
        food = TERRAINS[land].days if "비상식량" in gear else 0
        power = FLARE_POWER if "조명탄" in gear else 0
        return food, power

    def gear_ok(self, land, gear, food_left):
        """그 장비 조합을 들고 갈 수 있는가. food_left는 저녁 배급을 하고 남을 식량."""
        food, power = self.gear_cost(land, gear)
        return (len(gear) <= self.gear_slots() and len(set(gear)) == len(gear)
                and all(item in GEAR for item in gear)
                and ("공구" not in gear or self.has_tool)
                and food <= food_left and power <= self.power)

    def trip_risk(self, index, land, gear=()):
        """사고 확률(%). 계산은 지형(Terrain)이 한다. 저녁 화면의 위험 색 점과 실제 결과가 이걸 같이 쓴다."""
        return TERRAINS[land].risk_for(self.crew[index], land in self.surveyed, gear)

    def send(self, index, land, gear=()):
        """탐사를 보낸다. 다음 날부터 배에 없다."""
        gear = list(gear)
        if (land, index) not in self.trips() or not self.gear_ok(land, gear, self.food):
            return False
        person = self.crew[index]
        food, power = self.gear_cost(land, gear)
        self.food -= food
        self.power -= power
        self.trip = Expedition(person.name, land, gear, TERRAINS[land].days)
        self.journal.write(f"{person.name} · {land}(으)로 출발 ({self.trip.days_left}일)")
        # 밤 결과 그림에는 넣지 않는다: 방금 저녁 화면에서 직접 고른 것이라 다시 보여 줄 필요가 없다.
        return True

    # ------------------------------------------------------------ 사건(!)
    def pick_events(self):
        """오늘의 사건을 고른다. 조건이 맞는 것 중에서 최대 EVENTS_PER_DAY개.
        한 사람이 두 사건에 동시에 엮이지 않게 한다. 운은 날짜로 정한다 (같은 날이면 결과가 같다)."""
        candidates = [event for event in EVENTS.values() if event.can_happen(self)]
        random.Random(self.day).shuffle(candidates)
        self.today, self.resolved, busy = [], [], set()
        for event in candidates:
            if len(self.today) == EVENTS_PER_DAY:
                break
            if busy.isdisjoint(event.who):
                self.today.append(event.id)
                self.done_events.append(event.id)
                busy.update(event.who)

    def open_events(self):
        """오늘 사건 중 아직 해결하지 않은 것."""
        return [event_id for event_id in self.today if event_id not in self.resolved]

    def event_of(self, person):
        """그 사람이 엮인 '해결 안 된' 사건 id. 없으면 None."""
        for event_id in self.open_events():
            if EVENTS[event_id].involves(person.name):
                return event_id
        return None

    def event_in(self, room):
        """그 방에서 해결을 기다리는 사건 id. 없으면 None."""
        for event_id in self.open_events():
            if EVENTS[event_id].room == room:
                return event_id
        return None

    def choices(self, event_id):
        """그 사건에서 지금 고를 수 있는 선택지. (판단은 사건 객체가 한다)"""
        return EVENTS[event_id].choices(self)

    def resolve(self, event_id, number):
        """선택지를 고른다. 자원·체력·호감도 변화를 적용하고, 결과 대사를 돌려준다."""
        choice = self.choices(event_id)[number]
        for key, amount in choice.get("effects", {}).items():
            setattr(self, key, max(0, getattr(self, key) + amount))
        self.engine = min(self.engine, ENGINE_GOAL)   # 엔진은 목표치를 넘지 않는다
        self._apply_people(choice.get("hp", {}), self.change_hp)
        self._apply_people(choice.get("affinity", {}), self.change_affinity)
        self._remember(choice)
        self.resolved.append(event_id)
        self.journal.write(f"사건 · {EVENTS[event_id].title}: {choice['text']}")
        return choice.get("result", [])

    def _remember(self, data):
        """선택지나 위험 결과에 적힌 "remember"/"forget"을 기억에 반영한다."""
        for fact in data.get("remember", []):
            self.memory.remember(fact, self.day)
        for fact in data.get("forget", []):
            self.memory.forget(fact)

    def _apply_people(self, table, change):
        """사건 결과의 {"이름": 숫자} 표를 적용한다. "모두"는 배에 있는 깨어 있는 사람 전부."""
        for name, amount in table.items():
            people = self.eaters() if name == "모두" else [self.find(name)]
            for person in people:
                if person.awake:
                    change(person, amount)

    # ------------------------------------------------------------ 방 살펴보기
    def clues(self, room):
        """오늘 그 방에 보이는 위험의 흔적들. (위험마다 Threat가 알려 준다)"""
        return [text for threat in THREATS.values() for text in threat.clues_in(self, room)]

    def inspect(self, room):
        """방 설명 + 단서 + 이 방에 있는 선원의 대사를 모은다. [[말하는 사람, 대사], ...]"""
        lines = [["시설 안내", STORY["rooms"][room]]]
        for threat in THREATS.values():
            clues = threat.clues_in(self, room)
            lines += [["관찰", clue] for clue in clues]
            if clues:
                # 흔적을 읽는 사람(잭 등)이 배에 있으면, 이 방에 없어도 무전으로 해석해 준다.
                lines += threat.readings(self)
        for person in self.people_in(room):
            profile = STORY["crew"][self.crew.index(person)]
            lines.append([person.name, profile["recovery_line"] if person.recovery else profile["line"]])
        return lines

    # ------------------------------------------------------------ 하루 정산
    def finish_day(self, fed=None, trip=None):
        """하루를 정산한다. 해결 안 된 사건이 있으면 정산하지 않는다.

        fed  : 저녁을 먹을 사람 이름 목록 (None이면 기본값: 식량이 되는 만큼 앞사람부터)
        trip : 오늘 밤 내보낼 탐사 (지형, 선원 번호, 장비 목록). None이면 안 보낸다.
        """
        if self.phase != "day" or self.open_events():
            return []
        for person in self.awake_crew():
            if self.is_away(person):
                self._expedition_day(person)   # 탐사 중인 사람: 하루 줄이고, 다 되면 돌아온다
            elif person.hp <= 1:
                self.journal.write(f"{person.name} · 몸이 너무 약해 일을 못 함")
                self.journal.mark(person.name, "금간하트", "x")
            else:
                self._work(person)
        self._orders()
        event_lines = self._threats()
        self._feed(self.default_fed() if fed is None else fed)
        self._use_power()
        if trip is not None:                    # 탐사는 오늘 밤 꾸려서 내일 아침 떠난다.
            self.send(trip[1], trip[0], trip[2] if len(trip) > 2 else ())
        self._recover()
        for person in self.awake_crew():
            person.pass_night()
        # ★ 보너스는 하루씩 줄고, 0이 되면 사라진다.
        self.surveyed = {land: days - 1 for land, days in self.surveyed.items() if days > 1}
        self._check_vote()
        self.phase = "report"
        return event_lines

    def _work(self, person):
        """역할대로 하루 일한다. 후유증 중이면 절반, 체력이 하트 2개 이하면 또 절반."""
        divisor = (2 if person.recovery else 1) * (2 if person.weak else 1)
        if person.name == "미라":
            amount = 6 // divisor
            self.food += amount
            self.journal.write(f"미라 · 식량 +{amount}")
            self.journal.mark("미라", "통조림", amount)
        elif person.name == "카이":
            amount = 6 // divisor
            self.power += amount
            self.journal.write(f"카이 · 전력 +{amount}")
            self.journal.mark("카이", "배터리", amount)
        elif person.name == "도윤":
            if self.engine >= ENGINE_GOAL:
                self.journal.write("도윤 · 엔진 수리 완료 상태")
            elif self.parts == 0:
                self.journal.write("도윤 · 부품 부족으로 수리 대기")
                self.journal.mark("도윤", "부품", "x")
            else:
                amount = min(4 // divisor, ENGINE_GOAL - self.engine)
                self.parts -= 1
                self.engine += amount
                self.journal.write(f"도윤 · 수리 +{amount}, 부품 -1")
                self.journal.mark("도윤", "엔진", amount)
        elif person.name == "소피아":
            self._survey()
        else:  # 레아, 에밀, 잭, 마르코: 자원은 바뀌지 않지만 있으면 도움이 된다
            self.journal.write(f"{person.name} · {person.role}")

    def _survey(self):
        """지질 조사: ★가 없는 지형 하나를 골라 SURVEY_DAYS일 동안 보너스를 붙인다 (순서대로 돌아가며)."""
        candidates = [land for land in TERRAINS if land not in self.surveyed]
        if not candidates:
            return
        land = candidates[self.day % len(candidates)]
        self.surveyed[land] = SURVEY_DAYS
        self.journal.write(f"소피아 · 조사: {land} ★")
        self.journal.mark("소피아", TERRAINS[land].icon)
        self.journal.mark("소피아", "별")

    def _threats(self):
        """오늘이 덮치는 날인 위험을 처리한다. 결과의 자원 변화와 기억을 반영하고, 대사를 돌려준다."""
        lines = []
        for threat in THREATS.values():
            if threat.strike != self.day or not threat.active(self):
                continue
            outcome = threat.outcome(self)
            for key, amount in outcome.get("effects", {}).items():
                setattr(self, key, max(0, getattr(self, key) + amount))
            self._remember(outcome)
            self.memory.remember(threat.done_fact, self.day)
            loss = -outcome.get("effects", {}).get("food", 0)
            self.journal.write(f"위험 · {threat.id}: 식량 -{loss}")
            lines += outcome.get("lines", [])
        return lines

    def _feed(self, fed):
        """저녁 배급: 먹은 사람은 굶은 날이 0, 못 먹은 사람은 체력 1·호감도 1이 깎인다."""
        eaters = self.eaters()
        fed = [person.name for person in eaters if person.name in fed][:self.food]
        self.food -= len(fed)
        hungry = [person.name for person in eaters if person.name not in fed]
        self.journal.write(f"배급 · 식량 -{len(fed)}" + (f" (굶음: {', '.join(hungry)})" if hungry else ""))
        for person in eaters:
            if person.name in fed:
                person.eat()
            else:
                person.hungry += 1
                self.journal.mark(person.name, "빈그릇")
                self.change_affinity(person, -1)
                self.change_hp(person, -1)          # 체력 0이면 굶어 죽는다

    def _use_power(self):
        """밤 전력: 태양광 +4, 소비는 기본 2 + 깨어 있는 인원. 모자라면 뒤쪽 선원부터 재동면 (전력으로는 죽지 않는다)."""
        for person in reversed(self.eaters()):
            if self.power + SOLAR >= self.power_need():
                break
            self.set_order(person, "")
            person.sleep()
            self.journal.write(f"안전장치 · {person.name} 전력 부족으로 재동면")
            self.journal.mark(person.name, "배터리", "x")
            self.journal.mark(person.name, "달")
        power_use = self.power_need()
        self.power += SOLAR - power_use
        self.journal.write(f"태양광 +{SOLAR} / 전력 소비 -{power_use}")

    def power_need(self):
        """밤 전력 소비 = 기본 2 + 깨어 있는 인원."""
        return 2 + len(self.awake_crew())

    def _recover(self):
        """밤마다: 체력 회복, 에밀의 치료, 레아의 다독임."""
        people = self.eaters()
        for person in people:
            fast = any(self.on_ship(name) for name in person.close)   # 가까운 사람이 있으면 빨리 낫는다
            if person.can_heal(fast):
                self.change_hp(person, 1)
                person.rest = 0
        if self.on_ship("에밀"):                # 에밀(치료): 가장 다친 사람 체력 +1
            hurt = [person for person in people if person.hp < HP_MAX]
            if hurt:
                self.change_hp(min(hurt, key=lambda person: person.hp), 1)
        if self.on_ship("레아"):                # 레아(분위기 관리): 호감도가 가장 낮은 사람 +1
            others = [person for person in people if person.name != "레아" and person.affinity < AFFINITY_MAX]
            if others:
                self.change_affinity(min(others, key=lambda person: person.affinity), 1)

    def _check_vote(self):
        """평균 호감도가 낮으면 경고, 그대로 VOTE_GRACE밤이 지나면 불신임 투표 (Frostpunk의 추방처럼)."""
        self.vote_left = 0
        if len(self.eaters()) < VOTE_MIN_CREW or self.average_affinity() > VOTE_AVERAGE:
            self.distrust = 0
            return
        self.distrust += 1
        if self.distrust > VOTE_GRACE:
            self.ending = self.choose_ending("vote")
            self.journal.write("불신임 투표 · 선원들이 노아의 강제 종료를 결정했다")
        else:
            self.vote_left = VOTE_GRACE - self.distrust + 1
            self.journal.write(f"경고 · 선장에 대한 불신이 퍼지고 있다 (투표까지 {self.vote_left}일)")

    # ------------------------------------------------------------ 탐사 진행
    def _expedition_day(self, person):
        """탐사 중인 사람의 하루. 돌아올 날이면 결과를 정산한다."""
        trip = self.trip
        land = TERRAINS[trip.land]
        if not trip.pass_day():
            self.journal.write(f"{person.name} · 탐사 중 ({trip.land}, {trip.days_left}일 남음)")
            self.journal.mark(person.name, land.icon)
            self.journal.mark(person.name, "배낭")
            return
        index = self.crew.index(person)
        risk = self.trip_risk(index, trip.land, trip.gear)
        food, parts = land.loot_for(person, trip.land in self.surveyed, trip.gear)
        roll = random.Random(f"{self.day}-{person.name}-{trip.land}").randint(1, 100)
        damage = Expedition.damage(roll, risk, self.on_ship("에밀"))
        line = f"{person.name} · {trip.land}에서 귀환"
        if damage:
            self.change_hp(person, -damage)    # 0이 되면 _die → 돌아오지 못한다
            if person.dead:
                return
            food, parts = food // 2, parts // 2
            self.change_affinity(person, -1)   # 다쳐서 돌아오면 선장을 덜 좋아하게 된다
            line += f" · 사고로 체력 -{damage}"
        if "비상식량" not in trip.gear:
            self.change_hp(person, -1)         # 비상식량 없이 나갔으면 굶주린 채 돌아온다
            if person.dead:
                return
            line += " · 굶주린 채 돌아옴"
        self.food += food
        self.parts += parts
        gains = [f"{name} +{amount}" for name, amount in (("식량", food), ("부품", parts)) if amount]
        self.journal.write(f"{line} · " + (", ".join(gains) or "빈손"))
        self.journal.mark(person.name, land.icon)
        if food:
            self.journal.mark(person.name, "통조림", food)
        if parts:
            self.journal.mark(person.name, "부품", parts)
        self.journal.news += land.story_lines("hurt" if damage else "ok", person.name)
        self.trip = None

    def _lost_outside(self, person):
        """탐사에서 돌아오지 못했다 (체력 0). 들고 간 공구도 잃는다."""
        land = TERRAINS[self.trip.land]
        self.journal.write(f"{person.name} · {land.name}에서 돌아오지 못했다")
        self.journal.mark(person.name, land.icon)
        self.journal.news += land.story_lines("lost", person.name)
        if "공구" in self.trip.gear:
            self.has_tool = False
        self.trip = None

    def take_news(self):
        """아침에 보여 줄 대사를 꺼내고 비운다."""
        return self.journal.take_news()

    # ------------------------------------------------------------ 말 걸기: 이야기하기와 지시하기
    def chat(self, person):
        """선장과 이야기한다. 하루 한 번은 호감도 +1. 그 사람의 한마디를 돌려준다."""
        if person.talked != self.day:
            person.talked = self.day
            self.change_affinity(person, 1)
        return [[person.name, person.chat_line()]]

    def orders_for(self, person):
        """그 사람에게 내릴 수 있는 지시들."""
        return [order for order in ORDERS.values() if order.who == person.name]

    def set_order(self, person, order_id):
        """지시를 걸거나("" 이면 거둔다). 걸려 있는 동안 지시의 기억("remember")을 배가 기억한다.
        받을 때 하는 말을 돌려준다."""
        if person.order:
            for fact in ORDERS[person.order].facts:
                self.memory.forget(fact)
        person.order = order_id
        if not order_id:
            return []
        order = ORDERS[order_id]
        for fact in order.facts:
            self.memory.remember(fact, self.day)
        return order.say

    def _orders(self):
        """밤마다: 걸어 둔 지시의 효과. 배에 있고 일할 수 있는 사람만."""
        for person in self.eaters():
            if person.order and person.hp > 1:
                ORDERS[person.order].apply(self, person)
        self.engine = min(self.engine, ENGINE_GOAL)

    # ------------------------------------------------------------ 탈출과 엔딩
    def can_launch(self):
        """출발할 수 있나: 낮이고, 엔진을 다 고쳤고, 깨어 있는 사람이 배에 한 명이라도 있다."""
        return self.phase == "day" and self.engine >= ENGINE_GOAL and bool(self.eaters())

    def launch(self):
        """엔진을 고쳐 출발한다. 잠든 사람은 캡슐째 함께 떠나고, 탐사 중인 사람은 남겨진다."""
        if not self.can_launch():
            return False
        self.ending = self.choose_ending("launch")
        self.phase = "end"
        return True

    def lost_crew(self):
        """잃은 사람: 죽은 사람과, 탐사 중이라 출발할 때 남겨지는 사람."""
        return [person for person in self.crew if person.dead or self.is_away(person)]

    def choose_ending(self, when):
        """그 끝나는 방식(when)에 맞는 엔딩 중 처음으로 조건이 맞는 것의 id."""
        for ending in ENDINGS:
            if ending.matches(self, when):
                return ending.id
        return when

    def ending_info(self):
        """지금 엔딩의 Ending 객체 (끝나지 않았으면 None)."""
        return next((ending for ending in ENDINGS if ending.id == self.ending), None)

    def next_day(self):
        """밤 보고 확인 후 날짜를 1일 올리고, 그날의 사건을 고른다. 30일차·투표·전원 사망이면 끝."""
        if self.phase != "report":
            return
        if not self.ending and all(person.dead for person in self.crew):
            self.ending = self.choose_ending("dead")
        if not self.ending and self.day >= DEADLINE:
            self.ending = self.choose_ending("storm")   # 30일 동안 떠나지 못했다: 폭풍
        if self.ending:
            self.phase = "end"
            return
        self.day += 1
        self.phase = "day"
        self.journal.new_day(self.resources())
        self.pick_events()

    # ------------------------------------------------------------ 저장
    SAVE_VERSION = 14
    PLAIN = ("day", "phase", "food", "power", "parts", "engine", "surveyed", "has_tool",
             "today", "resolved", "done_events", "distrust", "vote_left", "ending")

    def save(self, path):
        """저장 중 중단되어도 이전 파일을 보존하도록 완성된 파일을 교체한다."""
        path = Path(path)
        data = {key: getattr(self, key) for key in self.PLAIN}
        data["crew"] = [asdict(person) for person in self.crew]
        data["journal"] = asdict(self.journal)
        data["trip"] = asdict(self.trip) if self.trip else None
        data["memory"] = asdict(self.memory)
        payload = {"version": self.SAVE_VERSION, "game": data}
        temporary = path.with_suffix(".tmp")
        try:
            temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)

    @classmethod
    def load(cls, path):
        """save.json을 다시 Game 객체로 복구하고 값이 정상인지 검사한다."""
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        if payload.get("version") != cls.SAVE_VERSION:
            raise ValueError("지원하지 않는 저장 형식입니다.")
        data = payload["game"]
        game = cls()
        for key in cls.PLAIN:
            setattr(game, key, data[key])
        game.crew = [Crew(**person) for person in data["crew"]]
        game.journal = Journal(**data["journal"])
        game.trip = Expedition(**data["trip"]) if data["trip"] else None
        game.memory = Memory(**data["memory"])
        if not game.is_valid():
            raise ValueError("저장 데이터의 값이 올바르지 않습니다.")
        return game

    def is_valid(self):
        """불러온 값이 정상인지 (음수 자원, 없는 사건, 없는 지형 등이 없는지)."""
        return (
            type(self.day) is int and 1 <= self.day <= DEADLINE
            and self.phase in ("day", "report", "end")
            and all(type(value) is int and value >= 0 for value in self.resources().values())
            and self.engine <= ENGINE_GOAL
            and [person.name for person in self.crew] == [person["name"] for person in STORY["crew"]]
            and all(type(person.awake) is bool and 0 <= person.recovery <= RECOVERY_DAYS
                    and (person.awake or person.recovery == 0)
                    and person.hungry >= 0 and person.hp in range(HP_MAX + 1)
                    and person.affinity in range(AFFINITY_MAX + 1)
                    and not (person.dead and person.awake)
                    and (person.order == "" or person.order in ORDERS) for person in self.crew)
            and (self.trip is None or (self.trip.land in TERRAINS and self.trip.member in HOME
                                       and all(item in GEAR for item in self.trip.gear)))
            and all(land in TERRAINS for land in self.surveyed) and type(self.has_tool) is bool
            and all(event_id in EVENTS for event_id in self.today + self.resolved + self.done_events)
            and all(isinstance(line, str) for line in self.journal.lines)
            and all(isinstance(fact, str) and type(day) is int for fact, day in self.memory.facts.items())
            and type(self.distrust) is int
            and self.ending in [""] + [ending.id for ending in ENDINGS]
        )
