"""버튼 입력을 지금 화면에서 할 일로 바꾼다 (식당의 직원).

self.screen에 지금 화면 이름("room", "evening" …)이 적혀 있고,
handle()은 그 이름으로 담당 함수를 골라 버튼을 넘긴다. 화면을 바꿀 땐 self.screen = "..." 한 줄이면 된다.
규칙 계산(사건이 있나, 출발할 수 있나)은 전부 Game(self.game)에 묻고, Controller는 화면만 바꾼다.

    버튼 이름: "up" "down" "left" "right" "confirm"(A) "cancel"(B)
"""

from pathlib import Path

from game import EVENTS, ROOMS, TERRAINS, Game
from story import STORY

STEP = {"left": -1, "right": 1, "up": -1, "down": 1}   # 버튼 → 움직일 칸 수
PER_ROW = 4                 # 캡슐과 저녁 화면 얼굴은 한 줄에 4명


class Controller:
    def __init__(self, paginate, save_path):
        self.game = Game()
        self.paginate = paginate              # 대사를 화면 크기에 맞게 쪽으로 나누는 함수 (Renderer가 준다)
        self.save_path = Path(save_path)
        self.scene_dir = self.save_path.parent / "scenes"   # 발표 장면 (tools/make_scenes.py가 만든다)
        self.screen = "title"
        self.cursor = 0                       # 메뉴에서 고른 줄 번호. 저녁 화면에서는 [줄, 칸]
        self.room_index = ROOMS.index("동면실")   # 지금 있는 방의 번호 (처음엔 동면실)
        self.message = ""                     # 방 화면 알림 ("!" = 사건이 남아서 하루를 못 마친다)
        self.pages = []                       # 대사를 쪽으로 나눈 것
        self.page_index = 0                   # 지금 보는 쪽
        self.after_dialogue = "room"          # 대사를 다 읽으면 갈 화면
        self.diary = []                       # 아침 일지 쪽들
        self.diary_index = 0
        self.event_id = None                  # 지금 선택지를 고르는 사건
        self.order_rows = []                  # 지시 메뉴의 줄들 [(종류, 이름, 지시 id), ...]
        self.fed = []                         # 저녁 화면: 먹일 사람 이름
        self.land = None                      # 저녁 화면: 보낼 지형 (None = 안 보냄)
        self.who = 0                          # 저녁 화면: 보낼 사람 순번

    def handle(self, action):
        """버튼 하나를 처리한다. 사전에서 지금 화면의 담당 함수를 찾아 부른다."""
        handlers = {
            "title": self._title,
            "scenes": self._scenes,
            "dialogue": self._dialogue,
            "room": self._room,
            "pods": self._pods,
            "choice": self._choice,
            "orders": self._orders,
            "launch": self._launch,
            "confirm": self._confirm,
            "evening": self._evening,
            "report": self._report,
            "diary": self._diary,
            "end": self._end,
        }
        handler = handlers[self.screen]
        handler(action)

    def dialogue(self, lines, after):
        """대사를 쪽으로 나눠 보여 주고, 다 읽으면 after 화면으로. 대사가 없으면 바로 after."""
        self.pages = self.paginate(lines)
        self.page_index = 0
        self.after_dialogue = after
        if len(self.pages) > 0:
            self.screen = "dialogue"
        else:
            self.screen = after

    def move(self, action, count):
        """메뉴 커서 이동. % 덕분에 맨 위에서 위로 가면 맨 아래로 간다."""
        self.cursor = (self.cursor + STEP[action]) % count

    def save(self):
        try:
            self.game.save(self.save_path)
        except OSError:
            self.message = "저장 실패"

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
                self.dialogue(STORY["tutorial"], "title")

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
        """새 게임: 프롤로그를 보여 주고 동면실에서 시작한다."""
        self.game = Game()
        self.room_index = ROOMS.index("동면실")
        self.dialogue(STORY["prologue"], "room")

    def load(self, path):
        try:
            self.game = Game.load(path)
        except (OSError, ValueError, KeyError, TypeError):
            self.message = "저장을 읽지 못했습니다."
            return
        if self.game.phase == "day":
            self.screen = "room"
        else:
            self.screen = self.game.phase
        self.cursor = 0

    # ------------------------------------------------------------ 낮: 방
    def _room(self, action):
        """좌우 = 옆 방, A = 이 방에서 할 일, B = 하루 마치기 (사건이 남았으면 못 마친다)."""
        if action == "left" or action == "right":
            # % len(ROOMS): 에어록(6) 다음은 함교(0), 함교에서 왼쪽은 에어록. 방 7개가 고리처럼 이어진다.
            self.room_index = (self.room_index + STEP[action]) % len(ROOMS)
            self.message = ""
        elif action == "confirm":
            self._act_in(ROOMS[self.room_index])
        elif action == "cancel":
            if len(self.game.open_events()) > 0:
                self.message = "!"           # 방 화면 아래에 노란 !가 떠서 남은 사건을 알린다
            else:
                self.screen = "confirm"

    def _act_in(self, room):
        """먼저 할 일부터 차례로: 사건 → 동면실 캡슐 → 함교 출발 → 지시할 사람이 있으면 지시 메뉴 → 방 살펴보기."""
        event_id = self.game.event_in(room)
        if event_id is not None:
            self.event_id = event_id
            self.cursor = 0
            self.dialogue(EVENTS[event_id].scene, "choice")    # 장면 대사를 다 읽으면 선택지
        elif room == "동면실":
            self.screen = "pods"
            self.cursor = 0
        elif room == "함교" and self.game.can_launch():
            self.screen = "launch"
        else:
            self.order_rows = self._make_order_rows(room)
            if len(self.order_rows) > 0:
                self.screen = "orders"
                self.cursor = 0
            else:
                self.dialogue(self.game.room_lines(room), "room")

    def _make_order_rows(self, room):
        """지시 메뉴: 그 방 사람들의 지시들, 걸린 지시가 있으면 거두기, 맨 끝은 살펴보기.
        지시할 수 있는 사람이 없으면 빈 목록 (그럼 바로 살펴보기)."""
        rows = []
        for person in self.game.people_in(room):
            for order in self.game.orders_for(person):
                rows.append(("order", person.name, order.id))
            if person.order != "":
                rows.append(("clear", person.name, ""))
        if len(rows) > 0:
            rows.append(("look", "", ""))
        return rows

    def _orders(self, action):
        """지시 메뉴. 위아래로 고르고 A: 지시를 건다 / 거둔다 / 살펴본다. B는 방으로."""
        if action == "up" or action == "down":
            self.move(action, len(self.order_rows))
        elif action == "cancel":
            self.screen = "room"
        elif action == "confirm":
            kind, name, order_id = self.order_rows[self.cursor]
            if kind == "look":
                self.dialogue(self.game.room_lines(ROOMS[self.room_index]), "room")
                return
            say = self.game.set_order(self.game.find(name), order_id)
            if len(say) == 0:
                say = [["", f"{name}의 지시를 거뒀다."]]
            self.dialogue(say, "room")

    def _pods(self, action):
        """캡슐 8개 (위 4개, 아래 4개). 좌우·위아래로 고르고 A = 깨우기/재우기."""
        if action == "left" or action == "right":
            self.cursor = (self.cursor + STEP[action]) % 8
        elif action == "up" or action == "down":
            self.cursor = (self.cursor + PER_ROW) % 8        # 윗줄 ↔ 아랫줄
        elif action == "cancel":
            self.screen = "room"
        elif action == "confirm":
            person = self.game.crew[self.cursor]
            if person.awake:
                message = self.game.hibernate(self.cursor)
            else:
                message = self.game.wake(self.cursor)
            self.dialogue([["노아", message]], "pods")

    def _choice(self, action):
        """사건 선택지. 사건은 꼭 골라야 하므로 B는 잠시 방으로 물러날 뿐이다 (사건은 남아 있다)."""
        choices = self.game.choices(self.event_id)
        if action == "up" or action == "down":
            self.move(action, len(choices))
        elif action == "cancel":
            self.screen = "room"
        elif action == "confirm":
            result = self.game.resolve(self.event_id, self.cursor)
            self.dialogue(result, "room")

    def _dialogue(self, action):
        """A = 다음 쪽 (마지막 쪽 다음엔 after 화면으로), B = 앞 쪽."""
        if action == "confirm":
            self.page_index = self.page_index + 1
            if self.page_index == len(self.pages):
                self.screen = self.after_dialogue
        elif action == "cancel" and self.page_index > 0:
            self.page_index = self.page_index - 1

    def _show_ending(self):
        """엔딩 장면 대사를 보여 주고, 다 읽으면 엔딩 화면으로."""
        ending = self.game.ending_info()
        if ending is not None:
            self.dialogue(ending.scene, "end")
        else:
            self.dialogue([], "end")

    def _launch(self, action):
        """출발할까요? A = 출발 → 엔딩 장면, B = 방으로."""
        if action == "confirm":
            if self.game.launch():
                self.save()
                self._show_ending()
        elif action == "cancel":
            self.screen = "room"

    def _confirm(self, action):
        """하루를 마칠까요? A = 저녁 화면 (처음 값: 먹일 수 있는 만큼 먹이고, 탐사는 안 보냄)."""
        if action == "confirm":
            self.fed = self.game.default_fed()
            self.land = None
            self.who = 0
            self.screen = "evening"
            rows = self.evening_rows()
            self.cursor = [len(rows) - 1, 0]     # 커서는 맨 아래 달(밤으로)에서 시작
        elif action == "cancel":
            self.screen = "room"

    # ------------------------------------------------------------ 저녁
    def evening_rows(self):
        """저녁 화면의 줄: [(종류, 칸 목록), ...]
            얼굴 줄(4명씩)  : A = 통조림 켜기/끄기 (먹인다/굶긴다)
            지형 줄          : 좌우 = 지형 4개 + 안 보냄(None)
            보낼 사람 줄     : 좌우 = 사람 바꾸기 (지형을 골랐을 때만 생긴다)
            달 줄            : A = 밤으로"""
        names = []
        for person in self.game.eaters():
            names.append(person.name)
        rows = []
        for start in range(0, len(names), PER_ROW):       # 0, 4, 8 … 4명씩 끊어서
            rows.append(("crew", names[start:start + PER_ROW]))
        if len(self.game.trips()) > 0:
            lands = []
            for land in TERRAINS:
                lands.append(land)
            lands.append(None)
            rows.append(("land", lands))
        else:
            rows.append(("land", [None]))
        if self.trip_choice() is not None:
            rows.append(("who", ["who"]))
        rows.append(("night", ["night"]))
        return rows

    def explorers(self, land):
        """그 지형에 보낼 수 있는 사람 번호. 전문가가 있으면 맨 앞에 둔다."""
        expert_first = []
        others = []
        for place, index in self.game.trips():
            if place != land:
                continue
            if self.game.crew[index].name == TERRAINS[land].expert:
                expert_first.append(index)
            else:
                others.append(index)
        return expert_first + others

    def trip_choice(self):
        """지금 고른 탐사 (지형, 선원 번호). 안 보내면 None."""
        if self.land is None:
            return None
        people = self.explorers(self.land)
        if len(people) == 0:
            return None
        return (self.land, people[self.who % len(people)])

    def _evening(self, action):
        rows = self.evening_rows()
        row = self.cursor[0]
        column = self.cursor[1]
        kind = rows[row][0]
        cells = rows[row][1]
        if action == "up" or action == "down":
            row = (row + STEP[action]) % len(rows)
            new_kind = rows[row][0]
            cells = rows[row][1]
            if new_kind == "land":
                column = cells.index(self.land)     # 지형 줄로 오면 고른 지형에 커서
            elif column > len(cells) - 1:
                column = len(cells) - 1             # 줄이 짧으면 마지막 칸으로
        elif action == "left" or action == "right":
            if kind == "who":
                self.who = self.who + STEP[action]
            else:
                column = (column + STEP[action]) % len(cells)
                if kind == "land":
                    self.land = cells[column]
                    self.who = 0                    # 지형이 바뀌면 보낼 사람도 처음부터
        elif action == "cancel":
            self.screen = "room"
        elif action == "confirm" and kind == "crew":
            name = cells[column]
            if name in self.fed:
                self.fed.remove(name)
            elif len(self.fed) < self.game.food:    # 식량이 남아 있을 때만 켤 수 있다
                self.fed.append(name)
        elif action == "confirm" and kind == "night":
            lines = self.game.finish_day(self.fed, self.trip_choice())
            self.save()                             # 밤 정산 때 자동 저장
            self.cursor = 0
            self.dialogue(lines, "report")          # 위험이 덮쳤으면 그 대사부터
            return
        self.cursor = [row, column]

    # ------------------------------------------------------------ 밤 정산, 아침 일지, 엔딩
    def _report(self, action):
        """밤 정산에서 A → 다음 날. 끝났으면 엔딩, 아니면 아침 일지."""
        if action != "confirm":
            return
        self.game.next_day()
        if self.game.phase == "end":
            self._show_ending()
            return
        self.diary = self.game.diary_pages()
        self.diary_index = 0
        self.screen = "diary"

    def _diary(self, action):
        """좌우로 넘기고, 마지막 쪽에서 A(언제든 B)를 누르면 덮는다. 탐사 귀환 대사가 있으면 이어서."""
        last = len(self.diary) - 1
        if action == "left":
            if self.diary_index > 0:
                self.diary_index = self.diary_index - 1
        elif (action == "right" or action == "confirm") and self.diary_index < last:
            self.diary_index = self.diary_index + 1
        elif action == "confirm" or action == "cancel":
            self.dialogue(self.game.journal.take_news(), "room")

    def _end(self, action):
        if action == "confirm":
            self.screen = "title"
            self.cursor = 0
