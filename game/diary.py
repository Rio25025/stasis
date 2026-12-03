"""선장 일지: 아침마다 어젯밤 일, 지금 상태, 오늘의 전조를 2~4쪽 고른다.

문장은 작가가 story.json의 "diary"(상황별)와 사건의 "omen"에 써 둔다.
Diary는 그중 오늘 상황에 맞는 것을 골라 이름만 끼워 넣는다. 한 쪽 = 아이콘 하나 + 글 한 조각.

    pages = Diary(game).write(notes)
    # [{"icon": "금간하트", "text": "잭이 동굴에서 다리를 절며 들어왔다. …"}, ...]

쪽의 순서: 첫 일지(2일 차) → 간밤의 일(NIGHT_ORDER) → 폭풍까지 남은 날 → 지금 상태 → 오늘의 전조.
쓸 게 하나도 없으면 "별일 없는 밤" 한 쪽.
"""

from crew import HP_LOW
from story import STORY

DIARY = STORY["diary"]
MAX_PAGES = 4          # 하루 일지는 최대 4쪽 (전조 쪽 포함)
OMEN_ICON = "!"        # 전조 쪽의 아이콘: 방에 뜨는 노란 '!'와 같은 모양
NIGHT_ORDER = [        # 간밤의 일: 중요한 것부터
    "death", "trip_lost", "trip_hurt", "trip_ok", "trip_out", "power_short", "starving_long",
    "starved", "threat_damage", "threat_blocked", "backup_repair", "woke", "healed",
    "engine_almost", "engine_half", "engine_start", "slept",
]
STORM_PAGES = {10: "storm_10", 5: "storm_5", 1: "storm_1"}     # 폭풍까지 남은 날 → 쪽
# 이름 끝 글자에 받침이 있으면 앞의 것, 없으면 뒤의 것. (도윤이 / 레아가)
PARTICLES = {"이": ["이", "가"], "은": ["은", "는"], "을": ["을", "를"], "과": ["과", "와"], "의": ["의", "의"]}


def attach(word, particle):
    """attach("도윤", "이") → "도윤이", attach("레아", "이") → "레아가".
    한글 글자는 (코드 - 0xAC00) % 28 이 받침 번호다. 0이면 받침이 없다."""
    last = word[-1]
    has_final = False
    if "가" <= last <= "힣":
        if (ord(last) - 0xAC00) % 28 != 0:
            has_final = True
    if has_final:
        return word + PARTICLES[particle][0]
    return word + PARTICLES[particle][1]


def join_names(names):
    """["잭"] → "잭", ["잭", "미라"] → "잭과 미라", ["잭", "미라", "카이"] → "잭, 미라와 카이" (3명까지)."""
    names = names[:3]
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return attach(names[0], "과") + " " + names[1]
    return names[0] + ", " + attach(names[1], "과") + " " + names[2]


def fill(text, names, land="", days_left=0):
    """글 속의 {이름이}, {지형}, {남은날} 같은 자리를 채운다."""
    who = ""
    if len(names) > 0:
        who = join_names(names)
    for particle in PARTICLES:
        slot = "{이름" + particle + "}"
        if who == "":
            text = text.replace(slot, "")
        else:
            text = text.replace(slot, attach(who, particle))
    text = text.replace("{이름}", who)
    text = text.replace("{지형}", land)
    text = text.replace("{남은날}", str(days_left))
    return text


class Diary:
    """하루치 선장 일지를 만든다. 게임 상태는 읽기만 하고 바꾸지 않는다."""

    def __init__(self, game):
        self.game = game

    def write(self, notes):
        """notes(어젯밤 메모 [[종류, 이름, 지형], ...])와 지금 상태로 쪽 목록을 만든다.
        전조 쪽은 꼭 넣고 맨 뒤에 둔다. 플레이어가 오늘 어디로 가 볼지 알게 해 준다."""
        stories = []
        stories = stories + self._first_day()
        stories = stories + self._night(notes)
        stories = stories + self._storm()
        stories = stories + self._status(notes)
        omens = []
        for text in self.game.today_omens():
            if len(omens) < MAX_PAGES - 1:
                omens.append({"icon": OMEN_ICON, "text": text})
        stories = stories[:MAX_PAGES - len(omens)]      # 전조 자리를 남기고 자른다
        if len(stories) == 0:
            stories = [self._page("quiet", [])]
        return stories + omens

    def _page(self, kind, names, land=""):
        """그 상황의 문장 중 하나로 쪽을 만든다. 날짜로 골라서 날마다 다른 문장이 나온다."""
        variants = DIARY["pages"][kind]
        code = 0
        for letter in kind:                 # 종류 이름의 글자 코드를 더한 값 (종류마다 다르게 고르려고)
            code = code + ord(letter)
        text = variants[(self.game.day + code) % len(variants)]
        icon = DIARY["icons"].get(kind, "달")
        icon = icon.replace("{지형}", land)
        return {"icon": icon, "text": fill(text, names, land, self.game.days_left())}

    def _first_day(self):
        if self.game.day == 2:
            return [self._page("first_day", [])]
        return []

    def _night(self, notes):
        """어젯밤 메모를 종류별로 모아, NIGHT_ORDER 순서대로 한 쪽씩."""
        names_by_kind = {}         # 종류 → [이름들]
        land_by_kind = {}          # 종류 → 지형 (처음 적힌 것)
        for kind, name, land in notes:
            if kind not in names_by_kind:
                names_by_kind[kind] = []
                land_by_kind[kind] = land
            if name != "" and name not in names_by_kind[kind]:
                names_by_kind[kind].append(name)
        lost = names_by_kind.get("trip_lost", [])
        dead = []                  # 배에서 죽은 사람 (밖에서 죽은 사람은 '실종'으로만 쓴다: 선장은 아직 모른다)
        for name in names_by_kind.get("death", []):
            if name not in lost:
                dead.append(name)
        pages = []
        for kind in NIGHT_ORDER:
            if kind not in names_by_kind:
                continue
            if kind == "death":
                names = dead
            elif kind == "trip_lost":
                names = names_by_kind[kind]
            else:
                names = []         # 죽은 사람은 굶주림·회복 같은 다른 쪽에서 뺀다
                for name in names_by_kind[kind]:
                    if name not in dead:
                        names.append(name)
            # 이름이 들어가는 문장인데 이름이 하나도 안 남았으면 그 쪽은 쓰지 않는다.
            needs_name = False
            for text in DIARY["pages"][kind]:
                if "{이름" in text:
                    needs_name = True
            if len(names) > 0 or not needs_name:
                pages.append(self._page(kind, names, land_by_kind[kind]))
        return pages

    def _storm(self):
        days = self.game.days_left()
        if days in STORM_PAGES:
            return [self._page(STORM_PAGES[days], [])]
        return []

    def _status(self, notes):
        """밤사이 일과 상관없이 지금 눈에 띄는 상태. 어젯밤 쪽에 이미 나온 사람은 빼고 쓴다."""
        game = self.game
        people = game.eaters()
        mentioned = []
        for kind, name, land in notes:
            mentioned.append(name)
        pages = []
        saddest = None             # 호감도 2 이하 중 가장 낮은 사람
        for person in people:
            if person.affinity <= 2:
                if saddest is None or person.affinity < saddest.affinity:
                    saddest = person
        if saddest is not None:
            pages.append(self._page("affinity_low", [saddest.name]))
        hurt = []
        dazed = []
        for person in people:
            if person.hp <= HP_LOW and person.name not in mentioned:
                hurt.append(person.name)
            if person.recovery > 0 and person.name not in mentioned:
                dazed.append(person.name)
        if len(hurt) > 0:
            pages.append(self._page("hurt_still", hurt))
        if len(dazed) > 0:
            pages.append(self._page("recovering", dazed))
        if len(people) > 0 and game.food < len(people):
            pages.append(self._page("food_low", []))
        if len(people) > 0 and game.power <= game.power_need():
            pages.append(self._page("power_low", []))
        fondest = None             # 호감도 8 이상 중 가장 높은 사람
        for person in people:
            if person.affinity >= 8:
                if fondest is None or person.affinity > fondest.affinity:
                    fondest = person
        if fondest is not None:
            pages.append(self._page("affinity_high", [fondest.name]))
        if len(people) > 0 and game.food >= 3 * len(people):
            pages.append(self._page("food_plenty", []))
        return pages
