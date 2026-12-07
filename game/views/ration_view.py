"""저녁 화면: 함교 방 하나가 곧 화면이다. 네 사람이 방에 서 있고, 가진 물건이 방 안에 놓여 있다.

    ┌──────────────────────────────────────┐
    │ [고른 사람: 얼굴 · 이름 · 체력 · 상태] │  ← 위 띠: 고른 것만 자세히 (사람, 배낭, 장비, 달)
    │                               선반   │  ← 오른쪽 선반: 가진 장비만 놓여 있다
    │ 표정깡통 표정깡통 표정깡통 표정깡통 선반 │  ← 머리 위: 표정(호감도), 깡통(켜짐 = 오늘 밤 먹는다)
    │   카이    도윤     잭    소피아  상자 │  ← 상자 위아래 깡통 더미: 식량이 줄면 줄어든다
    ├──────────────────────────────────────┤
    │ [배낭]        [장비]          [달]    │  ← 아래 띠: 탐험 갈 사람, 들고 갈 장비, 밤으로
    └──────────────────────────────────────┘

물건 그림은 24×24 원래 크기 그대로 쓴다 (어중간하게 줄이면 픽셀 그림이 뭉개진다).
깡통 더미와 머리 위 표시만 정확히 절반(12×12, renderer.small_icon).
"""

from PIL import Image, ImageDraw

from crew import HP_LOW
from story import STORY
from style import ACCENT, BAD, BG, INK, LINE, MUTED, PANEL, SHADE, WARN

# 함교 그림(427×240)에서 잘라 쓰는 부분: 가운데 240칸, 위에서 23칸 아래부터 200줄
ROOM_LEFT = 93
ROOM_TOP_IN_ART = 23
ROOM_H = 200
FLOOR_Y = 203 - ROOM_TOP_IN_ART       # 화면에서 바닥선 (함교 그림의 바닥은 y=203) = 180

# 네 사람이 서는 자리: (가운데 x, 발 y). 앞줄(발이 더 아래)과 뒷줄을 번갈아 세워 줄 선 느낌을 없앤다.
SPOTS = [(26, 180), (68, 187), (110, 180), (152, 187)]

# 오른쪽 구석의 선반과 보급 상자
RACK_LEFT = 184
RACK_RIGHT = 238
SHELF_TOP = 80          # 위 선반 판자 높이 (조명탄, 공구)
SHELF_LOW = 108         # 아래 선반 판자 높이 (붕대)
CRATE_X = 189           # 보급 상자 왼쪽 위
CRATE_W = 44
CRATE_H = 41
FOOD_PER_CAN = 2        # 식량 2개마다 깡통 하나
# 깡통 더미에서 깡통이 놓이는 자리 (먼저 채우는 곳부터): 상자 앞 바닥 4개 → 상자 위 3개 → 그 위 2개
CAN_SPOTS = [(186, 182), (198, 184), (210, 182), (222, 184),
             (192, 127), (204, 127), (216, 127),
             (198, 115), (210, 115)]

PANEL_H = 38            # 위 띠 높이
BAR_Y = 200             # 아래 띠가 시작하는 높이
SLOTS = [(4, 84), (88, 168), (172, 236)]      # 아래 띠의 칸: 배낭, 장비, 달 (왼쪽 x, 오른쪽 x)
STEEL = "#3a4757"       # 선반 기둥
PLANK = "#6d7e90"       # 선반 판자
PLANK_DARK = "#2a3542"

SLOT_HELP = {           # 아래 띠 칸을 골랐을 때 위 띠에 나오는 설명
    4: ["배낭", "밤사이 탐험 보낼 사람. A로 바꾼다"],
    5: ["장비", "조명탄 덜 다침 · 공구 더 많이 · 붕대 덜 깎임"],
    6: ["밤으로", "A를 누르면 오늘 밤이 지나간다"],
}


class RationView:
    def __init__(self, renderer):
        self.renderer = renderer

    def draw(self, image, app):
        # 부르는 곳: screen.py Renderer.draw (app.screen == "ration")
        # 읽는 것  : app.cursor (고른 칸), app.fed (켜진 깡통), app.explorer·app.item (배낭·장비 칸),
        #            app.game (식량, 장비, 선원 체력·호감도)
        # 결과     : 방 → 선반 → 상자 → 네 사람 → 위 띠 → 아래 띠 순서로 덧그린다
        game = app.game
        self._room(image)
        self._rack(image, game)
        self._crate(image, game)
        # 뒷줄(발이 위)부터 그려야 앞줄 사람이 뒷사람을 가린다
        order = [0, 2, 1, 3]
        for number in order:
            self._person(image, app, game.crew[number], SPOTS[number], number == app.cursor)
        self._panel(image, app)
        self._bar(image, app)

    # ------------------------------------------------------------ 방
    def _room(self, image):
        """함교 그림을 잘라 화면 위쪽 200줄에 붙인다."""
        bridge = self.renderer.bridge
        if bridge is None:
            return
        room = bridge.crop((ROOM_LEFT, ROOM_TOP_IN_ART, ROOM_LEFT + 240, ROOM_TOP_IN_ART + ROOM_H))
        image.paste(room, (0, 0))

    def _rack(self, image, game):
        """오른쪽 벽 선반: 기둥 두 개, 판자 두 장. 가진 장비만 제자리에 놓인다."""
        renderer = self.renderer
        draw = ImageDraw.Draw(image)
        draw.rectangle((RACK_LEFT, SHELF_TOP - 26, RACK_LEFT + 2, FLOOR_Y), fill=STEEL)
        draw.rectangle((RACK_RIGHT - 2, SHELF_TOP - 26, RACK_RIGHT, FLOOR_Y), fill=STEEL)
        for y in [SHELF_TOP, SHELF_LOW]:
            draw.rectangle((RACK_LEFT, y, RACK_RIGHT, y + 3), fill=PLANK)
            draw.line((RACK_LEFT, y + 3, RACK_RIGHT, y + 3), fill=PLANK_DARK)
        if game.items["조명탄"] > 0:
            renderer.icon(image, "조명탄", (RACK_LEFT + 3, SHELF_TOP - 24))
        if game.items["공구"] > 0:
            renderer.icon(image, "공구", (RACK_LEFT + 27, SHELF_TOP - 24))
        if game.items["붕대"] > 0:
            renderer.icon(image, "붕대", (RACK_LEFT + 15, SHELF_LOW - 24))

    def _crate(self, image, game):
        """보급 상자와 깡통 더미. 식량이 줄면 더미가 줄고, 다 떨어지면 빈 상자만 남는다."""
        crate = self.renderer.crate
        if crate is not None:
            image.paste(crate, (CRATE_X, FLOOR_Y - CRATE_H), crate)
        cans = (game.food + FOOD_PER_CAN - 1) // FOOD_PER_CAN      # 올림: 1개만 남아도 깡통 하나는 보인다
        if cans > len(CAN_SPOTS):
            cans = len(CAN_SPOTS)
        for number in range(cans):
            self.renderer.small_icon(image, "통조림", CAN_SPOTS[number])

    # ------------------------------------------------------------ 사람
    def _person(self, image, app, person, spot, selected):
        """전신 그림 + 머리 위 표정(호감도)과 깡통(켜짐 = 먹임). 고른 사람은 발밑에 밝은 고리. 탐험 가는 사람은 배낭을 멘다."""
        renderer = self.renderer
        center, feet = spot
        draw = ImageDraw.Draw(image)
        if selected:
            draw.ellipse((center - 20, feet - 5, center + 20, feet + 5), outline=ACCENT, width=2)
        body = renderer.bodies.get(person.name)
        height = 88
        if body is not None:
            height = body.height
            if person.dead:                                   # 죽은 사람은 흐리게
                see_through = Image.new("RGBA", body.size, (0, 0, 0, 0))
                body = Image.blend(see_through, body, 0.25)
            image.paste(body, (center - body.width // 2, feet - body.height), body)
        mark_y = feet - height - 16                           # 머리 위 표시 자리
        if person.dead:
            renderer.icon(image, "해골", (center - 12, mark_y - 8))
            return
        renderer.small_icon(image, person.face, (center - 20, mark_y))           # 표정 = 호감도 (웃음 / 무표정 / 찡그림)
        fed = person.name in app.fed
        renderer.small_icon(image, "통조림", (center - 6, mark_y), dim=not fed)   # 안 먹이면 흐린 깡통
        if person.hp <= HP_LOW:                               # 위험하면 깡통 옆에 금 간 하트
            renderer.small_icon(image, "금간하트", (center + 8, mark_y))
        if app.explorer == person.name:
            renderer.icon(image, "배낭", (center + 2, feet - 30))
        if selected:                                          # 고른 사람 머리 위 작은 화살표
            draw.polygon([(center - 4, mark_y - 8), (center + 4, mark_y - 8), (center, mark_y - 3)], fill=ACCENT)

    # ------------------------------------------------------------ 위 띠: 고른 것 자세히
    def _panel(self, image, app):
        renderer = self.renderer
        game = app.game
        shade = ImageDraw.Draw(image, "RGBA")
        shade.rectangle((0, 0, 239, PANEL_H), fill=SHADE)
        draw = ImageDraw.Draw(image)
        # 오른쪽 끝: 날짜와 남은 식량(오늘 밤 배급하고 남을 수)
        renderer.text(draw, (196, 4), f"{game.day}일 차", MUTED, renderer.small)
        food_left = game.food - len(app.fed)
        renderer.small_icon(image, "통조림", (196, 22))
        color = INK
        if food_left == 0:
            color = WARN
        renderer.text(draw, (211, 20), food_left, color, renderer.small)
        if app.cursor < 4:
            self._person_panel(image, draw, app, game.crew[app.cursor])
        else:
            title, help_text = SLOT_HELP[app.cursor]
            renderer.text(draw, (8, 3), title, ACCENT)
            renderer.text(draw, (8, 21), help_text, MUTED, renderer.small)

    def _person_panel(self, image, draw, app, person):
        """고른 사람: 얼굴(표정 = 호감도), 이름과 하는 일, 체력, 지금 상태."""
        renderer = self.renderer
        face = renderer.face(app.game, person.name, 32)
        if face is not None:
            if person.dead:
                see_through = Image.new("RGBA", face.size, (0, 0, 0, 0))
                face = Image.blend(see_through, face, 0.35)
            image.paste(face, (4, 3), face)
        role = ""
        for data in STORY["crew"]:
            if data["name"] == person.name:
                role = data["role"]
        renderer.text(draw, (42, 3), person.name, INK)
        renderer.text(draw, (42 + renderer.font.getlength(person.name) + 6, 5), role, MUTED, renderer.small)
        if person.dead:
            renderer.text(draw, (42, 21), "더는 함께하지 못한다", MUTED, renderer.small)
            return
        renderer.hearts(image, person, 42, 22, 10)
        words = []                                            # 상태 낱말
        if person.hp <= HP_LOW:
            words.append(("위험", BAD))
        if person.hungry > 0:
            words.append(("배고픔", WARN))
        if app.explorer == person.name:
            words.append(("탐험", ACCENT))
        x = 106
        for word, color in words:
            renderer.text(draw, (x, 21), word, color, renderer.small)
            x = x + renderer.small.getlength(word) + 6

    # ------------------------------------------------------------ 아래 띠: 배낭, 장비, 달
    def _bar(self, image, app):
        renderer = self.renderer
        draw = ImageDraw.Draw(image)
        draw.rectangle((0, BAR_Y, 239, 239), fill=BG)
        for number in range(3):
            left, right = SLOTS[number]
            if app.cursor == 4 + number:
                draw.rectangle((left, BAR_Y + 3, right, 236), fill=PANEL, outline=ACCENT, width=2)
            else:
                draw.rectangle((left, BAR_Y + 3, right, 236), outline=LINE)
        # 배낭: 갈 사람 얼굴과 다칠 확률
        left = SLOTS[0][0]
        if app.explorer is None:
            renderer.icon(image, "안보냄", (left + 6, BAR_Y + 9))
            renderer.text(draw, (left + 34, BAR_Y + 13), "안 보냄", MUTED, renderer.small)
        else:
            person = app.game.find(app.explorer)
            face = renderer.face(app.game, person.name, 28)
            if face is not None:
                image.paste(face, (left + 4, BAR_Y + 6), face)
            hungry = person.name not in app.fed               # 안 먹이고 보내면 더 위험하다
            risk = app.game.trip_risk(person, app.item, hungry)   # → game.py trip_risk (밤에 실제 탐험과 같은 계산)
            color = MUTED
            if risk >= 40:
                color = BAD
            renderer.text(draw, (left + 36, BAR_Y + 13), f"위험 {risk}%", color, renderer.small)
        # 장비
        left = SLOTS[1][0]
        if app.item is None:
            renderer.text(draw, (left + 14, BAR_Y + 13), "장비 없음", MUTED, renderer.small)
        else:
            renderer.icon(image, app.item, (left + 6, BAR_Y + 9))
            renderer.text(draw, (left + 34, BAR_Y + 13), app.item, INK, renderer.small)
        # 달
        left = SLOTS[2][0]
        renderer.icon(image, "달", (left + 3, BAR_Y + 9))
        renderer.text(draw, (left + 28, BAR_Y + 13), "밤으로", INK, renderer.small)
