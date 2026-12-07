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

# [이 파일의 자리]
#   만드는 곳 : main.py  app = Controller(renderer.paginate, SAVE_PATH)
#   부르는 곳 : bonnet.py 반복문(PC는 main.py tick)이 버튼마다 app.handle(action)
#   읽는 곳   : screen.py Renderer.draw(app)가 app.screen, app.cursor, app.pages 등을 읽어 그림을 그린다
#   묻는 곳   : 규칙은 전부 self.game(Game, game.py)에 묻는다
#
# [화면이 바뀌는 길] (self.screen 값)
#   "title" ──새로 시작──> start() ──> "journal"(프롤로그 + 1일 차 사건) ──다 읽음──> "ration"
#   "ration" ──달(A)──> night() ──> "journal"(다음 날 아침) ──다 읽음──> "ration" ... 반복
#   마지막 밤이 지나면 night() ──> "journal"(엔딩 장면) ──다 읽음──> "end" ──A──> "title"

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
        # 부르는 곳: main.py  Controller(renderer.paginate, SAVE_PATH)
        # 받는 것  : paginate = Renderer가 빌려준 쪽 나누기 함수, save_path = save.json 경로
        # 결과     : 아래 칸들(진행 담당의 메모장)이 처음 값으로 채워진다. screen이 "title"이라 타이틀에서 시작
        self.game = Game()                    # → game.py Game.__init__ (1일 차, 식량 9, 4명). 새로 시작하면 start()가 다시 만든다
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
        # 부르는 곳: bonnet.py 반복문 app.handle(action) (PC는 main.py tick)
        # 받는 것  : action = inputs.Buttons가 걸러 준 버튼 이름 하나. 예) "confirm"
        # 결과     : self.screen에 맞는 담당 함수(_title, _journal, _ration ...)가 실행된다
        handlers = {
            "title": self._title,
            "scenes": self._scenes,
            "journal": self._journal,
            "ration": self._ration,
            "end": self._end,
        }
        handler = handlers[self.screen]       # 괄호가 없으니 함수를 꺼내기만 한다
        handler(action)                       # 여기서 실행. 예) self._title("confirm")

    def move(self, action, count):
        """위아래로 커서 이동. % 덕분에 맨 위에서 위로 가면 맨 아래로 간다."""
        # 부르는 곳: _title, _scenes, _journal(선택지 쪽)
        # 받는 것  : action = "up"/"down", count = 지금 메뉴의 줄 수
        # 결과     : self.cursor 숫자만 바뀐다. 화살표는 Renderer가 cursor를 보고 다시 그린다
        if action == "up":
            self.cursor = (self.cursor - 1) % count
        if action == "down":
            self.cursor = (self.cursor + 1) % count

    # ------------------------------------------------------------ 일지 쪽 만들기
    def text_pages(self, lines):
        """대사 [["말하는 사람", "대사"], ...]를 종이 쪽들로 바꾼다."""
        # 부르는 곳: start, event_pages, _title(조작 안내), _journal(결과 대사), night(엔딩 장면)
        # 받는 것  : lines = story.json의 대사 목록
        # 보내는 곳: self.paginate = screen.py Renderer.paginate (폰트 폭을 재서 6줄씩 자른다)
        # 돌려줌   : [{"kind": "text", "speaker": 이름, "lines": [줄, ...]}, ...] 쪽 목록
        pages = []
        for speaker, part in self.paginate(lines):
            pages.append({"kind": "text", "speaker": speaker, "lines": part})
        return pages

    def open_journal(self, pages, after):
        # 부르는 곳: start, morning, _title(조작 안내), night(엔딩 장면)
        # 받는 것  : pages = 보여 줄 쪽 목록, after = 다 읽으면 갈 화면 ("ration" / "title" / "end")
        # 결과     : self.screen = "journal". 다음 그림부터 JournalView가 그려지고, 다음 버튼부터 _journal이 받는다
        self.pages = pages
        self.page_index = 0
        self.cursor = 0
        self.after_journal = after
        self.screen = "journal"

    def morning(self):
        """아침: 선장 일지 → 오늘의 사건(장면 → 선택지). 다 읽으면 배급 화면으로."""
        # 부르는 곳: night(다음 날로 넘어갈 때), load(저장을 불러왔을 때)
        # 결과     : [어젯밤 일지 쪽들 + 사건 장면 쪽들 + 선택지 쪽] 으로 일지 화면을 연다
        pages = self.game.diary_pages()                  # → game.py diary_pages → diary.py Diary.write (어젯밤 메모를 글로)
        for event_id in self.game.today:                 # game.today는 end_day가 pick_events로 미리 채워 둔 것
            pages = pages + self.event_pages(event_id)
        self.open_journal(pages, "ration")

    def event_pages(self, event_id):
        """사건 하나: 장면(그 사람의 표정에 맞는 것) → 선택지 쪽."""
        # 부르는 곳: start, morning
        # 받는 것  : event_id = 사건 이름. 예) "signal"
        # 돌려줌   : [장면 대사 쪽들..., {"kind": "choice", "event": event_id}]
        #            선택지 쪽에는 사건 이름만 적어 두고, 보기 내용은 그릴 때·고를 때 game.choices()로 묻는다
        pages = self.text_pages(EVENTS[event_id].scene_for(self.game))   # → event.py scene_for (호감도 표정에 맞는 장면)
        pages.append({"kind": "choice", "event": event_id})
        return pages

    # ------------------------------------------------------------ 타이틀
    def title_items(self):
        """타이틀 메뉴: 새로 시작, (저장이 있으면) 이어서 하기, (장면이 있으면) 발표 장면, 조작 안내."""
        # 부르는 곳: _title(무엇을 골랐나 알려고), views/title_view.py draw_title(글자를 쓰려고)
        # 돌려줌   : 예) ["new", "scenes", "help"]. 둘이 같은 목록을 쓰니 그림과 처리가 항상 맞는다
        items = ["new"]
        if self.save_path.exists():
            items.append("continue")
        if len(self.scene_files()) > 0:
            items.append("scenes")
        items.append("help")
        return items

    def scene_files(self):
        # 부르는 곳: title_items, _scenes, views/title_view.py draw_scenes
        # 돌려줌   : scenes 폴더 안 .json 파일 경로 목록 (이름순). 폴더가 없으면 []
        if not self.scene_dir.is_dir():
            return []
        return sorted(self.scene_dir.glob("*.json"))

    def _title(self, action):
        # 부르는 곳: handle (screen == "title")
        # 받는 것  : action = 버튼 이름
        # 결과     : 위아래 → cursor만 바뀜 / A → 고른 메뉴 실행 (대부분 screen이 바뀜)
        items = self.title_items()
        if action == "up" or action == "down":
            self.move(action, len(items))
        elif action == "confirm":
            item = items[self.cursor]
            if item == "new":
                self.start()                                  # → 새 게임, screen = "journal"
            elif item == "continue":
                self.load(self.save_path)                     # → save.json 불러오기, screen = "journal"
            elif item == "scenes":
                self.screen = "scenes"                        # → 발표 장면 목록 화면
                self.cursor = 0
            else:
                self.open_journal(self.text_pages(STORY["tutorial"]), "title")   # → 조작 안내를 일지 화면으로, 다 읽으면 타이틀

    def _scenes(self, action):
        """발표 장면 고르기. 장면 파일은 그대로 두고, 이어서 하는 진행은 save.json에 저장된다."""
        # 부르는 곳: handle (screen == "scenes")
        # 결과     : 위아래 → cursor / A → 그 장면 파일로 load / B → 타이틀로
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
        # 부르는 곳: _title ("새로 시작"), main.py (--new)
        # 결과     : self.game이 새 게임이 되고, [프롤로그 + 1일 차 사건] 으로 일지 화면이 열린다
        self.game = Game()                                    # → game.py Game.__init__
        self.game.pick_events()                               # → game.py pick_events: self.game.today = ["signal", ...]
        pages = self.text_pages(STORY["prologue"])            # 프롤로그 대사 → 쪽들
        for event_id in self.game.today:
            pages = pages + self.event_pages(event_id)        # 사건마다 장면 쪽 + 선택지 쪽을 뒤에 붙인다
        self.open_journal(pages, "ration")                    # → screen = "journal", 다 읽으면 배급

    def load(self, path):
        # 부르는 곳: _title ("이어서 하기"), _scenes (발표 장면)
        # 받는 것  : path = 저장 파일 경로
        # 결과     : 성공 → self.game이 저장된 게임으로 바뀌고 그날 아침 일지가 열린다
        #            실패 → self.message에 알림 (타이틀 아래에 보인다)
        try:
            self.game = Game.load(path)                       # → game.py Game.load (JSON → Game)
        except (OSError, ValueError, KeyError, TypeError):
            self.message = "저장을 읽지 못했습니다."
            return
        self.morning()

    # ------------------------------------------------------------ 일지
    def _journal(self, action):
        """좌우 = 쪽 넘기기. 선택지 쪽에서는 위아래로 고르고 A로 정한다 (고르기 전엔 못 넘긴다)."""
        # 부르는 곳: handle (screen == "journal")
        # 결과     : 보통 쪽 → page_index가 바뀜 (마지막 쪽 다음이면 close_journal)
        #            선택지 쪽 → 위아래로 cursor, A면 game.resolve로 결과를 적용하고 결과 대사 쪽을 끼워 넣음
        page = self.pages[self.page_index]
        if page["kind"] == "choice":
            choices = self.game.choices(page["event"])        # → event.py choices: 지금 고를 수 있는 보기만
            if action == "up" or action == "down":
                self.move(action, len(choices))
            elif action == "confirm":
                result = self.game.resolve(page["event"], self.cursor)   # → game.py resolve: 식량·체력·호감도·기억이 바뀌고 결과 대사가 온다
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
        # 부르는 곳: _journal (마지막 쪽을 넘겼을 때)
        # 결과     : self.screen = self.after_journal (open_journal 때 정해 둔 곳)
        #            배급 화면이면 먹일 사람 기본값을 game.default_fed()로 채우고 커서를 달에 둔다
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
        # 부르는 곳: handle (screen == "ration")
        # 결과     : 방향키 → cursor(0~6) / A → 칸에 따라 self.fed, self.explorer, self.item이 바뀌거나 night()
        #            여기서는 고르기만 한다. 실제로 먹고 탐험하는 건 달을 눌렀을 때 game.end_day가 한다
        if action == "left":
            self.cursor = (self.cursor - 1) % CELLS
        elif action == "right":
            self.cursor = (self.cursor + 1) % CELLS
        elif action == "down":
            self.cursor = DOWN[self.cursor]
        elif action == "up":
            self.cursor = UP[self.cursor]
        elif action == "confirm" and self.cursor == MOON:
            self.night()                                      # → 밤 정산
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
        # 부르는 곳: _ration (배낭 칸에서 A)
        # 돌려줌   : 다음 탐험 후보 이름 (또는 None) → self.explorer에 들어간다
        choices = [None]
        for person in self.game.alive_crew():
            choices.append(person.name)
        number = choices.index(self.explorer)
        return choices[(number + 1) % len(choices)]

    def next_item(self):
        """장비 칸의 다음 후보: 없음 → 가진 장비 차례로 → 다시 없음."""
        # 부르는 곳: _ration (장비 칸에서 A)
        # 돌려줌   : 다음 장비 이름 (또는 None) → self.item에 들어간다
        choices = [None]
        for item in ITEM_ORDER:
            if self.game.items[item] > 0:
                choices.append(item)
        number = choices.index(self.item)
        return choices[(number + 1) % len(choices)]

    def night(self):
        """밤: 정산하고 자동 저장. 끝났으면 엔딩 장면, 아니면 다음 날 아침."""
        # 부르는 곳: _ration (달 칸에서 A)
        # 보내는 것: 배급 화면에서 고른 self.fed, self.explorer, self.item → game.end_day
        # 결과     : 게임이 하루 진행되고 save.json에 저장된다
        #            끝났으면 엔딩 장면 일지(다 읽으면 "end"), 아니면 morning()으로 다음 날 아침 일지
        self.game.end_day(self.fed, self.explorer, self.item)   # → game.py end_day: 먹기/굶기, 탐험, 엔딩 판정, 다음 날 사건
        try:
            self.game.save(self.save_path)                      # → game.py save
        except OSError:
            self.message = "저장 실패"
        if self.game.ending != "":
            ending = self.game.ending_info()                    # → 고른 Ending 객체 (ending.py)
            self.open_journal(self.text_pages(ending.scene), "end")
        else:
            self.morning()

    def _end(self, action):
        # 부르는 곳: handle (screen == "end")
        # 결과     : A → 타이틀로
        if action == "confirm":
            self.screen = "title"
            self.cursor = 0
