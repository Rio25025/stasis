"""게임의 규칙. 하루는 이렇게 흘러간다.

    아침 : 선장 일지를 읽고, 오늘 사건이 있으면 선택지를 고른다 (resolve)
    저녁 : 누구를 먹일지, 누구를 무엇과 탐험 보낼지 정하고 밤으로 (end_day)
           → 배급(굶주림, 회복) → 탐험(식량, 장비, 부상) → 다음 날 사건 고르기
    14일째 밤이 지나면 엔딩

이 게임의 핵심은 "선택이 쌓인다"는 것이다.
사건에서 고른 것이 호감도와 기억(memory)을 바꾸고, 그게 뒤의 사건(if/unless, affinity_min)과
엔딩을 바꾼다. 예) 1일 차에 신호에 응답했나 → 11일 차 구조선 응답 → 14일째 구조 엔딩.

Game은 Controller(입력)나 Renderer(그림)를 모른다. 그래서 화면 없이도 시험할 수 있다.
"""

import json
import random
from dataclasses import asdict
from pathlib import Path

from crew import Crew, HEAL_DAYS, HP_MAX
from diary import Diary
from ending import Ending
from event import Event
from memory import Memory
from story import STORY

# story.json의 사건과 엔딩을 객체로 바꿔 둔다.
EVENTS = {}
for data in STORY["events"]:
    EVENTS[data["id"]] = Event(data)
ENDINGS = []                     # 엔딩은 순서가 중요해서 목록 (위에서부터 조건을 본다)
for data in STORY["endings"]:
    ENDINGS.append(Ending(data))

# 규칙 숫자. 밸런스를 바꾸고 싶으면 여기만 고친다 (tools/balance.py로 확인).
START_FOOD = 9        # 처음 통조림 수 (tools/balance.py로 맞춘 값)
START_ITEMS = {"조명탄": 1, "공구": 1, "붕대": 0}   # 처음 장비
ITEM_ORDER = ["조명탄", "공구", "붕대"]             # 장비 칸에서 바뀌는 순서, 탐험에서 주울 때도 이 순서로 고른다
TRIP_RISK = 30         # 탐험에서 다칠 확률(%)
FLARE_RISK = 10        # 조명탄을 들고 가면 다칠 확률(%)
TRIP_EXTRA_RISK = 15   # 오늘 밤 굶었거나, 체력이 2 이하면 각각 더하는 위험(%)
TOOL_BONUS = 2         # 공구를 들고 가면 더 가져오는 식량
EVENTS_PER_DAY = 3     # 하루에 일어나는 사건 수 (조건이 맞는 것 중 최대)
DEADLINE = 14          # 이 날 밤이 지나면 엔딩


def priority(event):
    """사건을 고르는 순위. 작을수록 먼저. 예정일이 빠를수록(밀린 사건일수록) 먼저,
    호감도 조건이 있는 개인 사건은 100을 더해 다른 사건이 다 들어간 뒤에 들어간다."""
    if len(event.affinity_min) > 0:
        return event.day + 100
    return event.day


class Game:
    SAVE_VERSION = 3   # 저장 형식이 바뀔 때마다 올린다. 다른 형식의 파일은 읽지 않는다

    def __init__(self):
        """새 게임의 시작값."""
        self.day = 1
        self.food = START_FOOD
        self.crew = []                 # 선원 4명
        for data in STORY["crew"]:
            self.crew.append(Crew(data["name"]))
        self.memory = Memory()         # 이전 선택을 기억한다 (뒤의 사건과 엔딩의 조건)
        self.items = {}                # 장비 이름 → 개수
        for item in START_ITEMS:
            self.items[item] = START_ITEMS[item]
        self.notes = []                # 어젯밤 일 메모 [[종류, 이름], ...] → 아침 일지
        self.today = []                # 오늘 일어나는 사건 id
        self.done_events = []          # 지금까지 일어난 사건 id (같은 사건은 한 번만)
        self.ending = ""               # 끝났으면 엔딩 id

    # ------------------------------------------------------------ 선원 찾기
    def find(self, name):
        """이름으로 선원 객체를 찾는다. 예) game.find("잭").hp"""
        for person in self.crew:
            if person.name == name:
                return person
        return None

    def alive_crew(self):
        people = []
        for person in self.crew:
            if not person.dead:
                people.append(person)
        return people

    def dead_crew(self):
        people = []
        for person in self.crew:
            if person.dead:
                people.append(person)
        return people

    def average_affinity(self):
        """살아 있는 사람들의 평균 호감도 (아무도 없으면 0)."""
        people = self.alive_crew()
        if len(people) == 0:
            return 0
        total = 0
        for person in people:
            total = total + person.affinity
        return total / len(people)

    def days_left(self):
        """폭풍까지 남은 날 (오늘 포함). 마지막 날(14일 차) 아침이면 1."""
        return DEADLINE - self.day + 1

    # ------------------------------------------------------------ 체력과 죽음
    def change_hp(self, person, amount):
        """체력을 바꾼다. 0이 되면 죽고, 동료들이 선장을 덜 따른다 (친한 사이면 더)."""
        if person.dead:
            return
        died = person.change_hp(amount)
        if not died:
            return
        person.dead = True
        self.notes.append(["death", person.name])
        for other in self.alive_crew():
            if person.name in other.close:
                other.change_affinity(-2)
            else:
                other.change_affinity(-1)

    # ------------------------------------------------------------ 사건
    def pick_events(self):
        """조건이 맞는 사건 중 최대 EVENTS_PER_DAY개. 한 사람이 두 사건에 엮이지 않게 한다.
        밀린 사건(예정일이 빠른 것)이 먼저, 개인 사건은 자리가 남을 때. 같은 순위끼리는 섞는다.
        운은 날짜로 정한다: 같은 날이면 다시 불러와도 같은 사건이 나온다."""
        candidates = []
        for event in EVENTS.values():
            if event.can_happen(self):
                candidates.append(event)
        random.Random(self.day).shuffle(candidates)     # 날짜를 씨앗으로 섞는다
        candidates.sort(key=priority)                   # 순위대로 줄 세운다 (같은 순위는 섞인 순서 그대로)
        self.today = []
        busy = []                                       # 오늘 이미 사건에 엮인 사람
        for event in candidates:
            if len(self.today) == EVENTS_PER_DAY:
                break
            someone_busy = False
            for name in event.who:
                if name in busy:
                    someone_busy = True
            if not someone_busy:
                self.today.append(event.id)
                self.done_events.append(event.id)
                for name in event.who:
                    busy.append(name)

    def choices(self, event_id):
        return EVENTS[event_id].choices(self)

    def resolve(self, event_id, number):
        """선택지를 고른다. 효과를 적용하고 결과 대사를 돌려준다.
        효과: 식량("effects"), 체력("hp"), 호감도("affinity"), 기억("remember"). "모두" = 살아 있는 사람 전부.
        결과 대사는 효과를 적용하기 전의 표정으로 고른다 (장면을 본 그 표정 그대로)."""
        choice = self.choices(event_id)[number]
        result = EVENTS[event_id].result_for(self, choice)
        self.food = self.food + choice.get("effects", {}).get("food", 0)
        if self.food < 0:
            self.food = 0
        hp_table = choice.get("hp", {})
        for name in hp_table:
            for person in self._targets(name):
                self.change_hp(person, hp_table[name])
        affinity_table = choice.get("affinity", {})
        for name in affinity_table:
            for person in self._targets(name):
                person.change_affinity(affinity_table[name])
        for fact in choice.get("remember", []):
            self.memory.remember(fact, self.day)
        for item in choice.get("uses_item", []):
            self.items[item] = self.items[item] - 1
        for item in choice.get("gives_item", []):
            self.items[item] = self.items[item] + 1
        return result

    def _targets(self, name):
        """사건 결과의 이름: "모두"면 살아 있는 사람 전부, 아니면 그 사람 (죽었으면 아무도 없음)."""
        if name == "모두":
            return self.alive_crew()
        person = self.find(name)
        if person.dead:
            return []
        return [person]

    # ------------------------------------------------------------ 저녁: 배급과 밤
    def default_fed(self):
        """배급 화면의 처음 값: 식량이 되는 만큼 앞사람부터 먹인다."""
        names = []
        for person in self.alive_crew():
            if len(names) < self.food:
                names.append(person.name)
        return names

    def end_day(self, fed, explorer=None, item=None):
        """밤: 먹은 사람은 회복에 가까워지고, 못 먹은 사람은 체력이 깎인다 (이틀 연속이면 호감도도).
        explorer(이름)가 있으면 item(장비 이름 또는 None)을 들고 밤사이 탐험을 다녀온다.
        마지막 날 밤이 지났거나 모두 죽었으면 엔딩, 아니면 다음 날 사건을 고른다."""
        self.notes = []
        for person in self.alive_crew():
            if person.name in fed and self.food > 0:
                self._eat(person)
            else:
                self._starve(person)
        if explorer is not None and not self.find(explorer).dead:
            self._explore(self.find(explorer), item)
        if len(self.alive_crew()) == 0:
            self.ending = self.choose_ending("dead")
        elif self.day >= DEADLINE:
            self.ending = self.choose_ending("last_day")
        else:
            self.day = self.day + 1
            self.pick_events()

    def _eat(self, person):
        """통조림 하나를 먹는다. 이틀 연속 먹으면 체력 +1 (친한 사람이 살아 있으면 하루만에)."""
        self.food = self.food - 1
        person.hungry = 0
        person.rest = person.rest + 1
        days_needed = HEAL_DAYS
        for name in person.close:
            if not self.find(name).dead:
                days_needed = 1
        if person.hp < HP_MAX and person.rest >= days_needed:
            person.change_hp(1)
            person.rest = 0
            self.notes.append(["healed", person.name])

    def _starve(self, person):
        """굶는다: 체력 −1. 하루는 참아 주지만, 이틀 연속 굶기면 그때부터 호감도도 −1."""
        person.hungry = person.hungry + 1
        person.rest = 0
        if person.hungry >= 3:
            self.notes.append(["starving_long", person.name])
        else:
            self.notes.append(["starved", person.name])
        if person.hungry >= 2:
            person.change_affinity(-1)
        self.change_hp(person, -1)      # 0이 되면 굶어 죽는다

    # ------------------------------------------------------------ 탐험
    def trip_risk(self, person, item, hungry):
        """다칠 확률(%). 조명탄이면 낮고, 오늘 밤 굶었거나(hungry) 약하면 높다.
        배급 화면도 이걸로 위험을 미리 보여 준다 (hungry = 오늘 밤 안 먹이기로 했는지)."""
        if item == "조명탄":
            risk = FLARE_RISK
        else:
            risk = TRIP_RISK
        if hungry:
            risk = risk + TRIP_EXTRA_RISK
        if person.hp <= 2:
            risk = risk + TRIP_EXTRA_RISK
        return risk

    def _explore(self, person, item):
        """밤사이 탐험. 굴림(1~100)이 위험 이하면 다친다.
        같은 날 같은 사람이면 저장을 다시 불러와도 결과가 같다 (날짜와 이름이 굴림의 씨앗)."""
        if item is not None and self.items[item] == 0:
            item = None                                   # 없는 장비는 들고 갈 수 없다
        roll = random.Random(f"{self.day}-{person.name}").randint(1, 100)
        hurt = roll <= self.trip_risk(person, item, person.hungry > 0)
        if item == "조명탄":
            self.items["조명탄"] = self.items["조명탄"] - 1  # 조명탄은 한 번 쓰면 없어진다
        food = 2 + roll % 3                               # 2~4개
        if item == "공구":
            food = food + TOOL_BONUS
        if hurt:
            food = food // 2                              # 다쳐서 오면 절반
            damage = 2
            if item == "붕대":
                damage = 1
                self.items["붕대"] = self.items["붕대"] - 1
            if item == "공구":
                self.items["공구"] = self.items["공구"] - 1   # 다치면서 공구를 잃어버렸다
            self.change_hp(person, -damage)
            if person.dead:
                self.notes.append(["trip_lost", person.name])
                return
            self.notes.append(["trip_hurt", person.name])
        else:
            self.notes.append(["trip_ok", person.name])
            if roll >= 80:                                # 운이 좋으면 장비를 하나 주워 온다
                found = ITEM_ORDER[roll % 3]
                self.items[found] = self.items[found] + 1
                self.notes.append(["trip_item", person.name, found])
        self.food = self.food + food

    def diary_pages(self):
        """오늘 아침 선장 일지 쪽들."""
        return Diary(self).write(self.notes)

    # ------------------------------------------------------------ 엔딩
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

    # ------------------------------------------------------------ 저장
    def save(self, path, label=""):
        """JSON 파일로 저장한다. label: 발표 장면 이름 (평소 저장에는 없다).
        새 파일(.tmp)을 다 쓴 뒤 바꿔 끼워서, 저장 중 전원이 나가도 예전 파일은 남는다."""
        crew = []
        for person in self.crew:
            crew.append(asdict(person))         # dataclass는 asdict()로 사전이 된다
        data = {
            "day": self.day, "food": self.food, "items": self.items, "crew": crew, "memory": self.memory.facts,
            "notes": self.notes, "today": self.today, "done_events": self.done_events, "ending": self.ending,
        }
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
        game.food = data["food"]
        game.items = data["items"]
        game.crew = []
        for person in data["crew"]:
            game.crew.append(Crew(**person))     # Crew(**사전)은 Crew(name=..., hp=..., ...)와 같다
        game.memory = Memory(data["memory"])
        game.notes = data["notes"]
        game.today = data["today"]
        game.done_events = data["done_events"]
        game.ending = data["ending"]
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
