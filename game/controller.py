"""버튼 입력을 지금 화면에서 할 일로 바꾼다 (식당의 직원).

화면은 네 가지뿐이다. self.screen에 지금 화면 이름이 적혀 있다.
    "title"   : 타이틀 (새로 시작 / 이어서 하기 / 발표 장면 / 조작 안내)
    "scenes"  : 발표 장면 고르기
    "journal" : 선장 일지. 프롤로그, 아침 일지, 사건 장면, 선택지, 결과, 엔딩 장면을 모두 종이 쪽으로 보여 준다
    "ration"  : 저녁 배급. 누구를 먹일지 고르고 달(밤으로)
    "end"     : 엔딩 화면
handle()은 화면 이름으로 담당 함수를 골라 버튼을 넘긴다. 규칙 계산은 전부 Game(self.game)에 묻는다.

    버튼 이름: "up" "down" "left" "right" "confirm"(A) "cancel"(B)
"""

from pathlib import Path

from game import EVENTS, ITEM_ORDER, Game
from story import STORY

# 배급 화면의 칸 번호:   0  1  2  3   (방에 선 네 사람, 왼쪽부터)
#                       4    5    6   (아래 띠: 배낭, 장비, 달)
BAG = 4
GEAR = 5
MOON = 6
CELLS = 7
DOWN = {0: 4, 1: 4, 2: 5, 3: 5, 4: 1, 5: 2, 6: 3}   # 아래 버튼을 누르면 가는 칸 (윗줄 ↔ 아랫줄)
UP = {0: 4, 1: 4, 2: 5, 3: 5, 4: 1, 5: 2, 6: 3}     # 위 버튼도 줄이 두 개뿐이라 같은 곳으로 간다


class Controller:
    def __init__(self, paginate, save_path):
        self.game = Game()
        self.paginate = paginate              # 대사를 종이 한 쪽에 맞게 나누는 함수 (Renderer가 준다)
        self.save_path = Path(save_path)
        self.scene_dir = self.save_path.parent / "scenes"   # 발표 장면 (tools/make_scenes.py가 만든다)
        self.screen = "title"
        self.cursor = 0                       # 메뉴·선택지·배급 칸에서 고른 번호
        self.message = ""                     # 타이틀 아래 알림
        self.pages = []                       # 일지 쪽들 [{"kind": ...}, ...]
        self.page_index = 0                   # 지금 보는 쪽
        self.after_journal = "ration"         # 일지를 다 읽으면 갈 화면
        self.fed = []                         # 배급 화면: 먹일 사람 이름
        self.explorer = None                  # 배급 화면: 탐험 갈 사람 이름 (없으면 None)
        self.item = None                      # 배급 화면: 들고 갈 장비 (없으면 None)

    def handle(self, action):
        """버튼 하나를 처리한다. 사전에서 지금 화면의 담당 함수를 찾아 부른다."""
        handlers = {
            "title": self._title,
            "scenes": self._scenes,
            "journal": self._journal,
            "ration": self._ration,
            "end": self._end,
        }
        handler = handlers[self.screen]
        handler(action)

    def move(self, action, count):
        """위아래로 커서 이동. % 덕분에 맨 위에서 위로 가면 맨 아래로 간다."""
        if action == "up":
            self.cursor = (self.cursor - 1) % count
        if action == "down":
            self.cursor = (self.cursor + 1) % count

    # ------------------------------------------------------------ 일지 쪽 만들기
    def text_pages(self, lines):
        """대사 [["말하는 사람", "대사"], ...]를 종이 쪽들로 바꾼다."""
        pages = []
        for speaker, part in self.paginate(lines):
            pages.append({"kind": "text", "speaker": speaker, "lines": part})
        return pages

    def open_journal(self, pages, after):
        self.pages = pages
        self.page_index = 0
        self.cursor = 0
        self.after_journal = after
        self.screen = "journal"

    def morning(self):
        """아침: 선장 일지 → 오늘의 사건(장면 → 선택지). 다 읽으면 배급 화면으로."""
        pages = self.game.diary_pages()
        for event_id in self.game.today:
            pages = pages + self.event_pages(event_id)
        self.open_journal(pages, "ration")

    def event_pages(self, event_id):
        """사건 하나: 장면(그 사람의 표정에 맞는 것) → 선택지 쪽."""
        pages = self.text_pages(EVENTS[event_id].scene_for(self.game))
        pages.append({"kind": "choice", "event": event_id})
        return pages

    # ------------------------------------------------------------ 타이틀
    def title_items(self):
        """타이틀 메뉴: 새로 시작, (저장이 있으면) 이어서 하기, (장면이 있으면) 발표 장면, 조작 안내."""
        items = ["new"]
        if self.save_path.exists():
            items.append("continue")
        if len(self.scene_files()) > 0:
            items.append("scenes")
        items.append("help")
        return items

    def scene_files(self):
        if not self.scene_dir.is_dir():
            return []
        return sorted(self.scene_dir.glob("*.json"))

    def _title(self, action):
        items = self.title_items()
        if action == "up" or action == "down":
            self.move(action, len(items))
        elif action == "confirm":
            item = items[self.cursor]
            if item == "new":
                self.start()
            elif item == "continue":
                self.load(self.save_path)
            elif item == "scenes":
                self.screen = "scenes"
                self.cursor = 0
            else:
                self.open_journal(self.text_pages(STORY["tutorial"]), "title")

    def _scenes(self, action):
        """발표 장면 고르기. 장면 파일은 그대로 두고, 이어서 하는 진행은 save.json에 저장된다."""
        files = self.scene_files()
        if action == "up" or action == "down":
            self.move(action, len(files))
        elif action == "confirm":
            self.load(files[self.cursor])
        elif action == "cancel":
            self.screen = "title"
            self.cursor = 0

    def start(self):
        """새 게임: 프롤로그를 읽고 1일 차 배급부터."""
        self.game = Game()
        self.game.pick_events()
        pages = self.text_pages(STORY["prologue"])
        for event_id in self.game.today:
            pages = pages + self.event_pages(event_id)
        self.open_journal(pages, "ration")

    def load(self, path):
        try:
            self.game = Game.load(path)
        except (OSError, ValueError, KeyError, TypeError):
            self.message = "저장을 읽지 못했습니다."
            return
        self.morning()

    # ------------------------------------------------------------ 일지
    def _journal(self, action):
        """좌우 = 쪽 넘기기. 선택지 쪽에서는 위아래로 고르고 A로 정한다 (고르기 전엔 못 넘긴다)."""
        page = self.pages[self.page_index]
        if page["kind"] == "choice":
            choices = self.game.choices(page["event"])
            if action == "up" or action == "down":
                self.move(action, len(choices))
            elif action == "confirm":
                result = self.game.resolve(page["event"], self.cursor)
                # 고른 선택지 쪽을 빼고, 그 자리에 결과 쪽들을 끼워 넣는다 (다시 고를 수 없게).
                before = self.pages[:self.page_index]
                after = self.pages[self.page_index + 1:]
                self.pages = before + self.text_pages(result) + after
                self.cursor = 0
                if self.page_index >= len(self.pages):
                    self.close_journal()
            return
        if action == "right" or action == "confirm":
            self.page_index = self.page_index + 1
            if self.page_index >= len(self.pages):
                self.close_journal()
        elif action == "left" and self.page_index > 0:
            if self.pages[self.page_index - 1]["kind"] != "choice":
                self.page_index = self.page_index - 1

    def close_journal(self):
        """일지를 다 읽었다. 배급으로 가거나, 엔딩 화면이나 타이틀로."""
        self.screen = self.after_journal
        self.cursor = 0
        if self.screen == "ration":
            self.fed = self.game.default_fed()
            self.explorer = None              # 오늘 밤 탐험 갈 사람 (없으면 None)
            self.item = None                  # 들고 갈 장비 (없으면 None)
            self.cursor = MOON                # 커서는 달(밤으로)에서 시작

    # ------------------------------------------------------------ 저녁 배급
    def _ration(self, action):
        """선원 네 명 + 배낭 + 장비 + 달. 좌우·위아래로 고르고 A를 누른다.
        선원 = 통조림 켜기/끄기, 배낭 = 다음 사람(또는 안 보냄), 장비 = 다음 장비(또는 없음), 달 = 밤으로."""
        if action == "left":
            self.cursor = (self.cursor - 1) % CELLS
        elif action == "right":
            self.cursor = (self.cursor + 1) % CELLS
        elif action == "down":
            self.cursor = DOWN[self.cursor]
        elif action == "up":
            self.cursor = UP[self.cursor]
        elif action == "confirm" and self.cursor == MOON:
            self.night()
        elif action == "confirm" and self.cursor == BAG:
            self.explorer = self.next_explorer()
        elif action == "confirm" and self.cursor == GEAR:
            self.item = self.next_item()
        elif action == "confirm":
            person = self.game.crew[self.cursor]
            if person.dead:
                return
            if person.name in self.fed:
                self.fed.remove(person.name)
            elif len(self.fed) < self.game.food:     # 식량이 남아 있을 때만 켤 수 있다
                self.fed.append(person.name)

    def next_explorer(self):
        """배낭 칸의 다음 후보: 안 보냄 → 살아 있는 사람 차례로 → 다시 안 보냄."""
        choices = [None]
        for person in self.game.alive_crew():
            choices.append(person.name)
        number = choices.index(self.explorer)
        return choices[(number + 1) % len(choices)]

    def next_item(self):
        """장비 칸의 다음 후보: 없음 → 가진 장비 차례로 → 다시 없음."""
        choices = [None]
        for item in ITEM_ORDER:
            if self.game.items[item] > 0:
                choices.append(item)
        number = choices.index(self.item)
        return choices[(number + 1) % len(choices)]

    def night(self):
        """밤: 정산하고 자동 저장. 끝났으면 엔딩 장면, 아니면 다음 날 아침."""
        self.game.end_day(self.fed, self.explorer, self.item)
        try:
            self.game.save(self.save_path)
        except OSError:
            self.message = "저장 실패"
        if self.game.ending != "":
            ending = self.game.ending_info()
            self.open_journal(self.text_pages(ending.scene), "end")
        else:
            self.morning()

    def _end(self, action):
        if action == "confirm":
            self.screen = "title"
            self.cursor = 0
