"""저녁 화면: 글자 없이 그림으로. 얼굴+통조림(배급), 지형, 보낼 사람, 장비, 달(밤으로).

줄과 칸의 구조(어떤 줄이 있는지, 커서가 어디 있는지)는 controller.py가 정하고,
이 화면은 그걸 받아서 그리기만 한다.
"""

from PIL import ImageDraw

from crew import HP_LOW
from game import TERRAINS
from style import ACCENT, BAD, BG, GOOD, INK, WARN

ROW_HEIGHT = {"crew": 58, "land": 40, "who": 30, "bottom": 30}   # 줄 종류마다 차지하는 높이


class EveningView:
    def __init__(self, renderer):
        self.r = renderer

    def draw(self, image, app):
        r = self.r
        game = app.game
        draw = ImageDraw.Draw(image)
        rows = app.evening_rows()
        trip = app.trip_choice()

        # 맨 위: 달 + 날짜, 통조림 + 오늘 배급과 비상식량을 빼고 남는 식량
        r.icon(image, "달", (6, 4), 16)
        r.text(draw, (26, 5), game.day, INK, r.small)
        packed = game.gear_cost(trip[0], trip[2])[0] if trip else 0
        left = app.food_left() - packed
        r.icon(image, "통조림", (196, 4), 16)
        r.text(draw, (216, 5), left, WARN if left == 0 else INK, r.small)

        y = 26
        for number, (kind, cells) in enumerate(rows):
            if kind == "crew":
                self._crew_row(image, draw, app, number, cells, y)
            elif kind == "land":
                self._land_row(image, draw, app, number, cells, y)
            elif kind == "who" and trip:
                self._who_row(image, draw, app, number, trip, y)
            elif kind == "bottom":
                self._bottom_row(image, draw, app, number, cells, trip, y)
            y += ROW_HEIGHT[kind]

    def _cursor(self, draw, app, row, col, x, y, w, h):
        """커서가 이 칸에 있으면 밝은 테두리."""
        if app.cursor == [row, col]:
            draw.rectangle((x - 3, y - 3, x + w + 2, y + h + 2), outline=ACCENT, width=2)

    def _crew_row(self, image, draw, app, number, names, y):
        """얼굴(표정=호감도) + 후유증·배고픔·체력 표시 + 통조림(켜짐=먹임)."""
        r = self.r
        for col, name in enumerate(names):
            x = 12 + col * 56
            person = app.game.find(name)
            face = r.face(app.game, name, 36)
            if face:
                image.paste(face, (x + 6, y), face)
            if person.recovery:
                r.icon(image, "어지러움", (x, y - 2), 14)
            if person.hungry:
                r.icon(image, "빈그릇", (x + 36, y - 2), 14)
            r.icon(image, "금간하트" if person.hp <= HP_LOW else "하트", (x + 36, y + 24), 12)
            r.icon(image, "통조림", (x + 14, y + 38), 18, dim=name not in app.fed)
            self._cursor(draw, app, number, col, x + 4, y, 40, 56)

    def _land_row(self, image, draw, app, number, lands, y):
        """지형 아이콘 4개 + 엑스(안 보냄). 아래 점 개수 = 걸리는 날, 모서리 ★ = 소피아가 조사한 지형."""
        r = self.r
        for col, land in enumerate(lands):
            x = 16 + col * 42
            r.icon(image, TERRAINS[land].icon if land else "안보냄", (x, y), 28,
                   dim=land != app.land and app.land is not None)
            if land and land in app.game.surveyed:
                r.icon(image, "별", (x + 20, y - 4), 12)
            if land:
                for day in range(TERRAINS[land].days):
                    draw.rectangle((x + 4 + day * 7, y + 32, x + 8 + day * 7, y + 35), fill=INK)
            self._cursor(draw, app, number, col, x, y, 28, 28)

    def _who_row(self, image, draw, app, number, trip, y):
        """보낼 사람: 작은 얼굴, 전문가면 ★, 위험은 색 점(초록·노랑·빨강)과 해골 개수."""
        r = self.r
        game = app.game
        person = game.crew[trip[1]]
        face = r.face(game, person.name, 24)
        if face:
            image.paste(face, (16, y), face)
        if person.name == TERRAINS[trip[0]].expert:
            r.icon(image, "별", (34, y - 4), 12)
        risk = game.trip_risk(trip[1], trip[0], trip[2])
        color = GOOD if risk <= 15 else WARN if risk <= 30 else BAD
        draw.ellipse((48, y + 7, 58, y + 17), fill=color, outline=BG)
        for skull in range(1 + (risk > 15) + (risk > 30)):
            r.icon(image, "해골", (64 + skull * 14, y + 5), 12, dim=risk <= 15)
        self._cursor(draw, app, number, 0, 16, y, 24, 24)

    def _bottom_row(self, image, draw, app, number, cells, trip, y):
        """장비 아이콘(켜짐=챙김) + 배낭과 칸 수 + 오른쪽 달(밤으로)."""
        r = self.r
        game = app.game
        for col, cell in enumerate(cells):
            if cell == "night":
                r.icon(image, "달", (204, y), 24)
                self._cursor(draw, app, number, col, 204, y, 24, 24)
                continue
            x = 16 + col * 32
            unavailable = cell == "공구" and not game.has_tool
            r.icon(image, cell, (x, y), 24, dim=cell not in app.gear or unavailable)
            self._cursor(draw, app, number, col, x, y, 24, 24)
        if trip:
            r.icon(image, "배낭", (118, y + 4), 16)
            for slot in range(game.gear_slots()):
                fill = ACCENT if slot < len(app.gear) else "#3a4752"
                draw.rectangle((138 + slot * 8, y + 10, 143 + slot * 8, y + 15), fill=fill)
