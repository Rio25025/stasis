"""저녁: 글자 없이 그림으로. 얼굴 + 통조림(먹인다/굶긴다), 지형, 보낼 사람, 달(밤으로).
줄과 칸의 구조는 controller.evening_rows()가 정하고, 여기선 그리기만 한다."""

from PIL import ImageDraw

from crew import HP_LOW
from game import TERRAINS
from style import ACCENT, BAD, BG, GOOD, INK, WARN

ROW_HEIGHT = {"crew": 58, "land": 40, "who": 30, "night": 30}   # 줄 종류마다 차지하는 높이


class EveningView:
    def __init__(self, renderer):
        self.renderer = renderer

    def draw(self, image, app):
        renderer = self.renderer
        game = app.game
        draw = ImageDraw.Draw(image)
        food_left = game.food - len(app.fed)          # 배급하고 남을 식량
        renderer.icon(image, "통조림", (196, 4), 16)
        if food_left == 0:
            renderer.text(draw, (216, 5), food_left, WARN, renderer.small)
        else:
            renderer.text(draw, (216, 5), food_left, INK, renderer.small)
        y = 26
        for row, (kind, cells) in enumerate(app.evening_rows()):
            for column, cell in enumerate(cells):
                # 칸 하나를 그리고, 그 칸의 상자(x, 위, 폭, 높이)를 돌려받는다 (커서 테두리용).
                if kind == "crew":
                    box = self._crew(image, app, cell, column, y)
                elif kind == "land":
                    box = self._land(image, draw, app, cell, column, y)
                elif kind == "who":
                    box = self._who(image, draw, app, y)
                else:
                    box = self._night(image, y)
                if app.cursor == [row, column]:      # 커서가 있는 칸에 밝은 테두리
                    x, top, w, h = box
                    draw.rectangle((x - 3, top - 3, x + w + 2, top + h + 2), outline=ACCENT, width=2)
            y = y + ROW_HEIGHT[kind]

    def _crew(self, image, app, name, column, y):
        """얼굴(표정 = 호감도) + 후유증·배고픔·체력 + 통조림(켜짐 = 먹임)."""
        renderer = self.renderer
        person = app.game.find(name)
        x = 12 + column * 56
        face = renderer.face(app.game, name, 36)
        if face is not None:
            image.paste(face, (x + 6, y), face)
        if person.recovery > 0:
            renderer.icon(image, "어지러움", (x, y - 2), 14)
        if person.hungry > 0:
            renderer.icon(image, "빈그릇", (x + 36, y - 2), 14)
        if person.hp <= HP_LOW:
            renderer.icon(image, "금간하트", (x + 36, y + 24), 12)
        else:
            renderer.icon(image, "하트", (x + 36, y + 24), 12)
        not_fed = name not in app.fed
        renderer.icon(image, "통조림", (x + 14, y + 38), 18, dim=not_fed)
        return x + 4, y, 40, 56

    def _land(self, image, draw, app, land, column, y):
        """지형 4개 + 엑스(안 보냄). 아래 점 개수 = 걸리는 날."""
        x = 16 + column * 42
        dim = app.land is not None and land != app.land     # 다른 지형을 골랐으면 흐리게
        if land is None:
            self.renderer.icon(image, "안보냄", (x, y), 28, dim=dim)
        else:
            self.renderer.icon(image, TERRAINS[land].icon, (x, y), 28, dim=dim)
            for day in range(TERRAINS[land].days):
                draw.rectangle((x + 4 + day * 7, y + 32, x + 8 + day * 7, y + 35), fill=INK)
        return x, y, 28, 28

    def _who(self, image, draw, app, y):
        """보낼 사람: 얼굴, 전문가면 ★, 위험은 색 점과 해골 수 (초록 ≤15%, 노랑 ≤30%, 빨강)."""
        renderer = self.renderer
        game = app.game
        land, index = app.trip_choice()
        person = game.crew[index]
        face = renderer.face(game, person.name, 24)
        if face is not None:
            image.paste(face, (16, y), face)
        if person.name == TERRAINS[land].expert:
            renderer.icon(image, "별", (34, y - 4), 12)
        risk = game.trip_risk(index, land)
        if risk <= 15:
            color = GOOD
            skulls = 1
        elif risk <= 30:
            color = WARN
            skulls = 2
        else:
            color = BAD
            skulls = 3
        draw.ellipse((48, y + 7, 58, y + 17), fill=color, outline=BG)
        for skull in range(skulls):
            renderer.icon(image, "해골", (64 + skull * 14, y + 5), 12, dim=skulls == 1)
        return 16, y, 24, 24

    def _night(self, image, y):
        self.renderer.icon(image, "달", (204, y), 24)
        return 204, y, 24, 24
