"""밤 정산: 맨 위에 자원과 하루 변화, 아래엔 무슨 일이 있었던 사람마다 얼굴 + 아이콘."""

from PIL import ImageDraw

from story import STORY
from style import BAD, GOOD, INK

RESOURCES = [("food", "통조림"), ("power", "배터리"), ("parts", "부품"), ("engine", "엔진")]


class ReportView:
    def __init__(self, renderer):
        self.renderer = renderer

    def draw(self, image, app):
        renderer = self.renderer
        game = app.game
        draw = ImageDraw.Draw(image)
        renderer.icon(image, "달", (6, 4), 16)
        renderer.text(draw, (26, 5), game.day, INK, renderer.small)
        # 아침 자원과 비교해 하루 동안 늘거나 줄어든 양을 초록(+)/빨강(−)으로.
        now = game.resources()
        morning = game.journal.morning
        for number, (key, icon) in enumerate(RESOURCES):
            x = 8 + number * 58
            change = now[key] - morning.get(key, now[key])
            renderer.icon(image, icon, (x, 26), 18)
            renderer.text(draw, (x + 21, 25), now[key], INK, renderer.small)
            if change > 0:
                renderer.text(draw, (x + 21, 37), f"+{change}", GOOD, renderer.small)
            elif change < 0:
                renderer.text(draw, (x + 21, 37), f"{change}", BAD, renderer.small)
        # 그림 기록이 있는 사람만, 캡슐 순서대로 (7명까지).
        names = []
        for data in STORY["crew"]:
            if data["name"] in game.journal.marks:
                names.append(data["name"])
        for row, name in enumerate(names[:7]):
            self._person(image, draw, game, name, game.journal.marks[name], 58 + row * 22)
        renderer.icon(image, "달", (212, 214), 20)     # A = 다음 날 아침

    def _person(self, image, draw, game, name, marks, y):
        """얼굴 + 아이콘들. 숫자가 있으면 옆에(+6), "x"면 빨간 빗금(못 함)."""
        renderer = self.renderer
        face = renderer.face(game, name, 20)
        if face is not None:
            image.paste(face, (8, y), face)
        x = 34
        for icon, amount in marks:
            renderer.icon(image, icon, (x, y + 2), 16)
            if amount == "x":
                draw.line((x, y + 2, x + 15, y + 17), fill=BAD, width=2)
            elif amount is not None:
                if amount >= 0:
                    label = f"+{amount}"
                else:
                    label = f"{amount}"
                renderer.text(draw, (x + 18, y + 4), label, INK, renderer.small)
                x = x + 4 + round(renderer.small.getlength(label))
            x = x + 20
