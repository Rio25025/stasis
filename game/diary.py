"""선장 일지: 아침마다 어젯밤 일(배급, 탐험)과 지금 상태를 1~3쪽 고른다.

문장은 작가가 story.json의 "diary"에 상황별로 써 둔다. Diary는 오늘 상황에 맞는 것을 골라
이름만 끼워 넣는다. 한 쪽 = 아이콘 하나 + 글 한 조각.

    pages = Diary(game).write(notes)
    # [{"icon": "빈그릇", "text": "어젯밤 잭의 밥이 모자랐다. …"}, ...]
"""

from crew import HP_LOW
from story import STORY

DIARY = STORY["diary"]
MAX_PAGES = 3                                     # 하루 일지는 최대 3쪽
NIGHT_ORDER = ["death", "trip_lost", "trip_hurt", "trip_ok", "trip_item",
               "starving_long", "starved", "healed"]          # 간밤의 일: 중요한 것부터
STORM_PAGES = {7: "storm_7", 3: "storm_3", 1: "storm_1"}       # 폭풍까지 남은 날 → 쪽
# 이름 끝 글자에 받침이 있으면 앞의 것, 없으면 뒤의 것. (도윤이 / 소피아가)
PARTICLES = {"이": ["이", "가"], "은": ["은", "는"], "을": ["을", "를"], "과": ["과", "와"], "의": ["의", "의"]}


def attach(word, particle):
    """attach("도윤", "이") → "도윤이", attach("카이", "이") → "카이가".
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
    """["잭"] → "잭", ["잭", "카이"] → "잭과 카이", ["잭", "카이", "도윤"] → "잭, 카이와 도윤" (3명까지)."""
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return attach(names[0], "과") + " " + names[1]
    return names[0] + ", " + attach(names[1], "과") + " " + names[2]


def fill(text, names, days_left=0, item=""):
    """글 속의 {이름이}, {남은날}, {장비} 같은 자리를 채운다."""
    who = ""
    if len(names) > 0:
        who = join_names(names[:3])
    for particle in PARTICLES:
        slot = "{이름" + particle + "}"
        if who == "":
            text = text.replace(slot, "")
        else:
            text = text.replace(slot, attach(who, particle))
    text = text.replace("{이름}", who)
    text = text.replace("{남은날}", str(days_left))
    text = text.replace("{장비}", item)
    return text


class Diary:
    """하루치 선장 일지를 만든다. 게임 상태는 읽기만 하고 바꾸지 않는다."""
    # 만드는 곳: game.py diary_pages  Diary(self).write(self.notes)  (매일 아침)
    # 받는 것  : game.notes = 어젯밤 end_day가 남긴 메모. 예) [["starved", "잭"], ["trip_ok", "카이"]]
    # 돌려줌   : 일지 쪽 목록 → controller.py morning이 사건 쪽 앞에 붙인다

    def __init__(self, game):
        self.game = game

    def write(self, notes):
        """notes(어젯밤 메모 [[종류, 이름], ...] 주운 장비는 [종류, 이름, 장비])와 지금 상태로 쪽 목록을 만든다."""
        # 순서: (2일 차면 첫날 쪽) → 어젯밤 일(_night) → 폭풍 경고 → 지금 상태(_status) → 아무것도 없으면 조용한 밤
        # 결과: 앞에서부터 최대 3쪽
        pages = []
        if self.game.day == 2:
            pages.append(self._page("first_day", []))
        pages = pages + self._night(notes)
        days = self.game.days_left()
        if days in STORM_PAGES:
            pages.append(self._page(STORM_PAGES[days], []))
        pages = pages + self._status(notes)
        if len(pages) == 0:
            pages.append(self._page("quiet", []))
        return pages[:MAX_PAGES]

    def _page(self, kind, names, item=""):
        """그 상황의 문장 중 하나로 쪽을 만든다. 날짜로 골라서 날마다 다른 문장이 나온다."""
        # 받는 것: kind = 상황 이름 (story.json "diary"의 열쇠), names = 문장에 끼울 이름들
        # 돌려줌 : {"kind": "diary", "icon": 아이콘 이름, "text": 완성된 문장} → views/journal_view.py _diary가 그린다
        variants = DIARY["pages"][kind]
        text = variants[self.game.day % len(variants)]
        icon = DIARY["icons"][kind].replace("{장비}", item)     # 주운 장비 쪽은 그 장비의 아이콘
        return {"kind": "diary", "icon": icon, "text": fill(text, names, self.game.days_left(), item)}

    def _night(self, notes):
        """어젯밤 메모를 종류별로 모아, NIGHT_ORDER 순서대로 한 쪽씩. 죽은 사람은 다른 쪽에서 뺀다.
        탐험에서 죽은 사람은 '돌아오지 않았다' 쪽으로만 쓴다."""
        names_by_kind = {}
        found_item = ""
        for note in notes:
            kind = note[0]
            name = note[1]
            if kind == "trip_item":
                found_item = note[2]
            if kind not in names_by_kind:
                names_by_kind[kind] = []
            if name not in names_by_kind[kind]:
                names_by_kind[kind].append(name)
        lost = names_by_kind.get("trip_lost", [])
        dead = []
        for name in names_by_kind.get("death", []):
            if name not in lost:
                dead.append(name)
        names_by_kind["death"] = dead
        pages = []
        for kind in NIGHT_ORDER:
            if kind not in names_by_kind:
                continue
            names = []
            for name in names_by_kind[kind]:
                if kind == "death" or kind == "trip_lost" or name not in dead + lost:
                    names.append(name)
            if len(names) > 0:
                pages.append(self._page(kind, names, found_item))
        return pages

    def _status(self, notes):
        """밤사이 일과 상관없이 지금 눈에 띄는 상태. 어젯밤 쪽에 이미 나온 사람은 빼고 쓴다."""
        game = self.game
        people = game.alive_crew()
        mentioned = []
        for note in notes:
            mentioned.append(note[1])
        pages = []
        saddest = None             # 호감도 2 이하 중 가장 낮은 사람
        fondest = None             # 호감도 8 이상 중 가장 높은 사람
        hurt = []
        for person in people:
            if person.affinity <= 2 and (saddest is None or person.affinity < saddest.affinity):
                saddest = person
            if person.affinity >= 8 and (fondest is None or person.affinity > fondest.affinity):
                fondest = person
            if person.hp <= HP_LOW and person.name not in mentioned:
                hurt.append(person.name)
        if saddest is not None:
            pages.append(self._page("affinity_low", [saddest.name]))
        if len(hurt) > 0:
            pages.append(self._page("hurt_still", hurt))
        if len(people) > 0 and game.food < len(people):
            pages.append(self._page("food_low", []))
        if fondest is not None:
            pages.append(self._page("affinity_high", [fondest.name]))
        if len(people) > 0 and game.food >= 3 * len(people):
            pages.append(self._page("food_plenty", []))
        return pages
