"""입력(위/아래/좌/우/A/B)을 게임의 메뉴와 상태 변화에 연결한다.

비유하면 Controller는 리모컨을 받은 진행자다.
자원 계산은 Game, 글씨/그림 그리기는 Renderer가 담당한다.
"""

from pathlib import Path

from expedition import GEAR
from game import EVENTS, ROOMS, STORY, TERRAINS, Game

LOOKS = 2   # 방 하나를 몇 번에 나눠 둘러보는가 (0=왼쪽, 1=오른쪽). 방 그림이 화면보다 넓다.


class Controller:
    """현재 보고 있는 화면과 커서 위치를 기억한다."""

    def __init__(self, paginate, save_path):
        # 실제 자원, 선원 정보는 Game 객체 안에 보관한다.
        self.game = Game()
        self.paginate = paginate
        self.save_path = Path(save_path)
        # screen은 title/room/pods/talk/orders/dialogue/choice/confirm/launch/evening/report/end 중 하나다.
        self.screen = "title"
        # cursor = 현재 선택한 메뉴 번호(0부터 시작).
        self.cursor = 0
        self.room_index = ROOMS.index("동면실")
        self.look = 0
        self.step = 1             # 마지막으로 움직인 방향 (+1 오른쪽, -1 왼쪽). 화면 밀기 방향에 쓴다.
        self.message = ""
        self.pages = []
        self.page_index = 0
        self.after_dialogue = "room"
        self.event_id = None      # 지금 선택지를 고르는 사건
        self.talk_with = []       # 말 걸기: 이 방에 있는 사람 이름들
        self.talk_index = 0       # 말 걸기: 지금 말 거는 사람 번호
        self.fed = []             # 저녁 화면: 먹일 사람 이름
        self.land = None          # 저녁 화면: 탐사 보낼 지형 (None = 안 보냄)
        self.who = 0              # 저녁 화면: 보낼 사람 선택 번호
        self.gear = []            # 저녁 화면: 들려 보낼 장비

    def dialogue(self, lines, after):
        """대사를 페이지로 나누고, 끝난 뒤 돌아갈 화면을 저장한다."""
        self.pages = self.paginate(lines)
        self.page_index = 0
        self.after_dialogue = after
        self.screen = "dialogue" if self.pages else after

    def start(self):
        """새 게임을 만들고 프롤로그를 보여 준다. 첫 화면은 동면실. (조작 안내는 타이틀 메뉴에서)"""
        self.game = Game()
        self.room_index, self.look = ROOMS.index("동면실"), 0
        self.cursor = 0
        self.message = ""
        self.dialogue(STORY["prologue"], "room")

    def save(self):
        """Game.save에 저장을 맡기고 결과 메시지만 바꾼다."""
        try:
            self.game.save(self.save_path)
            self.message = "밤 정산을 저장했습니다."
        except OSError:
            self.message = "저장 실패. 폴더의 쓰기 권한을 확인하세요."

    def handle(self, action):
        """하나의 입력만 처리한다. 조이스틱과 키보드는 같은 이름을 사용한다."""
        # 화면마다 같은 A 버튼도 의미가 다르다 (타이틀=시작, 방=살펴보기 등).
        if self.screen == "title":
            self._title(action)
        elif self.screen == "dialogue":
            # 대화 화면에서는 A=다음 페이지, B=이전 페이지.
            if action == "confirm":
                self.page_index += 1
                if self.page_index == len(self.pages):
                    self.screen = self.after_dialogue
            elif action == "cancel" and self.page_index:
                self.page_index -= 1
        elif self.screen == "room":
            self._room(action)
        elif self.screen == "pods":
            self._pods(action)
        elif self.screen == "choice":
            self._choice(action)
        elif self.screen == "talk":
            self._talk(action)
        elif self.screen == "orders":
            self._orders(action)
        elif self.screen == "launch":
            # 출발할까요? A=예(탈출 엔딩), B=아니요(방으로)
            if action == "confirm" and self.game.launch():
                self.save()
                self._show_ending()
            elif action == "cancel":
                self.screen = "room"
        elif self.screen == "confirm":
            # 하루를 마칠까요? A=예(저녁 화면), B=아니요(방으로)
            if action == "confirm":
                self._open_evening()
            elif action == "cancel":
                self.screen = "room"
        elif self.screen == "evening":
            self._evening(action)
        elif self.screen == "report":
            if action in ("up", "down"):
                self.cursor = max(0, min(len(self.game.report),
                                        self.cursor + (1 if action == "down" else -1)))
            elif action == "confirm":
                self.game.next_day()
                if self.game.phase == "end":
                    self._show_ending()               # 30일 폭풍, 투표, 전원 사망
                    return
                self.screen = "room"
                self.cursor = 0
                count = len(self.game.today)
                self.message = f"오늘 일어난 일 {count}건" if count else ""
                news = self.game.take_news()          # 탐사에서 돌아온 사람의 이야기
                if news and self.screen == "room":
                    self.dialogue(news, "room")
        elif self.screen == "end" and action == "confirm":
            self.screen = "title"
            self.cursor = 0

    def _show_ending(self):
        """엔딩 장면 대사를 보여 주고, 다 읽으면 엔딩 결과 화면으로."""
        ending = self.game.ending_info()
        self.cursor = 0
        self.dialogue(ending.scene if ending else [], "end")

    # ------------------------------------------------------------ 화면별 입력
    def title_items(self):
        """타이틀 메뉴: 새로 시작, (저장이 있으면) 이어서 하기, 조작 안내."""
        items = ["new"]
        if self.save_path.exists():
            items.append("continue")
        return items + ["help"]

    def _title(self, action):
        items = self.title_items()
        if action in ("up", "down"):
            self.cursor = (self.cursor + (1 if action == "down" else -1)) % len(items)
        elif action == "confirm":
            choice = items[self.cursor]
            if choice == "new":
                self.start()
                return
            if choice == "help":
                # 조작 안내는 게임 시작과 따로, 타이틀 메뉴에서 원할 때 본다.
                self.dialogue(STORY["tutorial"], "title")
                return
            try:
                self.game = Game.load(self.save_path)
                self.screen = "room" if self.game.phase == "day" else self.game.phase
                self.cursor = 0
                self.message = "저장한 진행을 불러왔습니다."
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                self.message = "저장을 읽지 못했습니다. 새로 시작할 수 있어요."

    def _room(self, action):
        """방: 좌우=둘러보기, A=사건/캡슐/살펴보기, B=함선 메뉴."""
        room = ROOMS[self.room_index]
        if action in ("left", "right"):
            self.message = ""
            self._look_around(1 if action == "right" else -1)
        elif action == "confirm":
            event_id = self.game.event_in(room)
            if event_id:
                # 사건(!)이 있으면 장면을 보여 주고, 다 읽으면 선택지 화면으로 간다.
                self.event_id = event_id
                self.cursor = 0
                self.dialogue(EVENTS[event_id].scene, "choice")
            elif room == "동면실":
                self.screen = "pods"
                self.cursor = 0
            elif room == "함교" and self.game.can_launch():
                self.screen = "launch"                # 엔진이 다 고쳐졌다: 출발할까요?
            elif self.game.people_in(room):
                # 방에 사람이 있으면 말 걸기. 여러 명이면 좌우로 바꾼다.
                self.talk_with = [person.name for person in self.game.people_in(room)]
                self.talk_index = 0
                self.cursor = 0
                self.screen = "talk"
            else:
                self.dialogue(self.game.inspect(room), "room")
        elif action == "cancel":
            # B = 하루 마치기. 사건이 남아 있으면 넘어가지 않고 어디 남았는지 알려 준다.
            waiting = self.game.open_events()
            if waiting:
                rooms = ", ".join(EVENTS[event_id].room for event_id in waiting)
                self.message = f"남은 일: {rooms}"
            else:
                self.screen = "confirm"

    def _look_around(self, step):
        """방 안을 옆으로 둘러본다. 방 끝을 넘으면 옆 방으로, 마지막 방 다음은 첫 방이다."""
        self.step = step
        self.look += step
        if self.look >= LOOKS:                         # 오른쪽 끝을 넘었다
            self.room_index = (self.room_index + 1) % len(ROOMS)
            self.look = 0                              # 다음 방의 왼쪽부터 보인다
        elif self.look < 0:                            # 왼쪽 끝을 넘었다
            self.room_index = (self.room_index - 1) % len(ROOMS)
            self.look = LOOKS - 1                      # 이전 방의 오른쪽부터 보인다

    # ------------------------------------------------------------ 말 걸기
    def talking_to(self):
        """지금 말 거는 사람 (Crew)."""
        return self.game.find(self.talk_with[self.talk_index % len(self.talk_with)])

    def talk_items(self):
        """말 걸기 메뉴: 이야기하기, (지시가 있는 사람이면) 지시하기, 살펴보기."""
        items = ["chat"]
        if self.game.orders_for(self.talking_to()):
            items.append("order")
        return items + ["look"]

    def _talk(self, action):
        """말 걸기 메뉴. 위아래=고르기, 좌우=사람 바꾸기, A=결정, B=방으로."""
        items = self.talk_items()
        if action in ("up", "down"):
            self.cursor = (self.cursor + (1 if action == "down" else -1)) % len(items)
        elif action in ("left", "right") and len(self.talk_with) > 1:
            self.talk_index = (self.talk_index + (1 if action == "right" else -1)) % len(self.talk_with)
            self.cursor = 0
        elif action == "cancel":
            self.screen = "room"
        elif action == "confirm":
            item = items[min(self.cursor, len(items) - 1)]
            if item == "chat":
                self.dialogue(self.game.chat(self.talking_to()), "talk")
            elif item == "order":
                self.screen = "orders"
                self.cursor = 0
            else:
                self.dialogue(self.game.inspect(ROOMS[self.room_index]), "talk")

    def order_items(self):
        """지시 목록: 그 사람에게 내릴 수 있는 지시들 + 맨 끝 '지시 거두기'(None)."""
        return [order.id for order in self.game.orders_for(self.talking_to())] + [None]

    def _orders(self, action):
        """지시 고르기. A=그 지시를 건다(이미 걸린 것을 고르면 그대로), 맨 끝은 거두기. B=메뉴로."""
        items = self.order_items()
        if action in ("up", "down"):
            self.cursor = (self.cursor + (1 if action == "down" else -1)) % len(items)
        elif action == "cancel":
            self.screen = "talk"
            self.cursor = 0
        elif action == "confirm":
            person = self.talking_to()
            say = self.game.set_order(person, items[self.cursor] or "")
            self.cursor = 0
            self.dialogue(say, "talk")

    def _pods(self, action):
        """동면실 캡슐 고르기. 좌우=옆 캡슐, 위아래=윗줄/아랫줄, A=깨우기/재우기, B=돌아가기."""
        if action in ("left", "right"):
            self.cursor = (self.cursor + (1 if action == "right" else -1)) % 8
        elif action in ("up", "down"):
            self.cursor = (self.cursor + 4) % 8
        elif action == "cancel":
            self.screen = "room"
        elif action == "confirm":
            person = self.game.crew[self.cursor]
            message = self.game.hibernate(self.cursor) if person.awake else self.game.wake(self.cursor)
            self.dialogue([["노아", message]], "pods")

    def _choice(self, action):
        """사건 선택지. 위아래=고르기, A=결정. 사건은 꼭 골라야 하므로 B는 방으로 잠시 물러날 뿐이다."""
        choices = self.game.choices(self.event_id)
        if action in ("up", "down"):
            self.cursor = (self.cursor + (1 if action == "down" else -1)) % len(choices)
        elif action == "cancel":
            self.screen = "room"                       # 사건은 그대로 남아 있다
        elif action == "confirm":
            result = self.game.resolve(self.event_id, self.cursor)
            self.event_id = None
            self.dialogue(result, "room")

    # ------------------------------------------------------------ 저녁 화면
    # 저녁 화면은 그림만으로 고른다. 줄(row)과 칸(col)으로 커서를 움직인다.
    #   얼굴 줄(4명씩)  : A = 통조림 켜기/끄기 (먹인다/굶긴다)
    #   지형 줄          : 좌우 = 지형 4개 + 안 보냄
    #   보낼 사람 줄     : 좌우 = 사람 바꾸기 (지형을 골랐을 때만)
    #   맨 아래 줄       : 장비 아이콘들(A = 넣기/빼기) + 달(A = 밤으로)
    def evening_rows(self):
        """저녁 화면의 줄 목록: [(종류, 칸 목록), ...]."""
        names = [person.name for person in self.game.eaters()]
        rows = [("crew", names[start:start + 4]) for start in range(0, len(names), 4)]
        rows.append(("land", self.lands()))
        bottom = ["night"]
        if self.trip_choice():
            rows.append(("who", ["who"]))
            bottom = list(GEAR) + ["night"]
        rows.append(("bottom", bottom))
        return rows

    def lands(self):
        """지형 줄의 칸: 지형 4개 + 맨 끝 '안 보냄'(None). 아무도 못 나가면 '안 보냄'뿐."""
        if not self.game.trips():
            return [None]
        return list(TERRAINS) + [None]

    def explorers(self, land):
        """그 지형에 보낼 수 있는 사람 번호들. 전문가가 있으면 맨 앞에."""
        people = [index for place, index in self.game.trips() if place == land]
        people.sort(key=lambda index: self.game.crew[index].name != TERRAINS[land].expert)
        return people

    def trip_choice(self):
        """지금 고른 탐사 (지형, 선원 번호, 장비 목록). 안 보내면 None."""
        if self.land is None:
            return None
        people = self.explorers(self.land)
        if not people:
            return None
        return self.land, people[self.who % len(people)], list(self.gear)

    def food_left(self):
        """배급하고 남는 식량 (비상식량을 챙기기 전)."""
        return self.game.food - len(self.fed)

    def _open_evening(self):
        """저녁 화면을 연다. 기본값: 식량이 되는 만큼 먹이고, 탐사는 안 보내고, 커서는 달(밤으로)."""
        self.fed = self.game.default_fed()
        self.land, self.who, self.gear = None, 0, []
        self.screen = "evening"
        rows = self.evening_rows()
        self.cursor = [len(rows) - 1, len(rows[-1][1]) - 1]
        self.message = ""

    def _evening(self, action):
        """저녁 화면 입력."""
        rows = self.evening_rows()
        row, col = self.cursor
        kind, cells = rows[row]
        if action in ("up", "down"):
            row = (row + (1 if action == "down" else -1)) % len(rows)
            if rows[row][0] == "land":
                col = rows[row][1].index(self.land)       # 지형 줄에선 지금 고른 지형에 커서
            else:
                col = min(col, len(rows[row][1]) - 1)
            self.cursor = [row, col]
        elif action in ("left", "right"):
            step = 1 if action == "right" else -1
            if kind == "who":
                self.who += step
            else:
                col = (col + step) % len(cells)
                self.cursor = [row, col]
                if kind == "land":
                    # 지형은 커서가 가리키는 것이 바로 선택된다.
                    self.land, self.who, self.gear = cells[col], 0, []
        elif action == "cancel":
            self.screen = "room"
        elif action == "confirm":
            cell = cells[col]
            if kind == "crew":
                if cell in self.fed:
                    self.fed.remove(cell)
                elif self.food_left() > 0:
                    self.fed.append(cell)
                self._drop_unaffordable_gear()
            elif kind == "bottom" and cell != "night":
                trial = [item for item in self.gear if item != cell] if cell in self.gear else self.gear + [cell]
                if self.game.gear_ok(self.land, trial, self.food_left()):
                    self.gear = trial
            elif kind == "bottom":
                event = self.game.finish_day(self.fed, self.trip_choice())
                self.cursor = 0
                self.save()
                self.dialogue(event, "report")

    def _drop_unaffordable_gear(self):
        """먹일 사람이 늘어 비상식량을 챙길 식량이 모자라면 비상식량을 뺀다."""
        if self.land and not self.game.gear_ok(self.land, self.gear, self.food_left()):
            self.gear = [item for item in self.gear if item != "비상식량"]
