"""밤 결과 화면: 글 대신 그림. 맨 위엔 자원과 하루 변화, 아래엔 사람마다 얼굴 + 아이콘.

무엇을 그릴지는 일지(game.journal)의 그림 기록(marks)을 그대로 따른다.
"""

from PIL import ImageDraw

from story import STORY
from style import BAD, GOOD, INK

RESOURCES = (("food", "통조림"), ("power", "배터리"), ("parts", "부품"), ("engine", "엔진"))
ROWS = 7             # 한 화면에 보이는 사람 줄 수 (넘치면 위아래로 넘긴다)


class ReportView:
    def __init__(self, renderer):
        self.r = renderer

    def draw(self, image, app):
        r = self.r
        game = app.game
        journal = game.journal
        draw = ImageDraw.Draw(image)
        r.icon(image, "달", (6, 4), 16)
        r.text(draw, (26, 5), game.day, INK, r.small)

        # 자원 네 개: 아이콘, 지금 양, 하루 동안의 변화(초록 +, 빨강 −)
        now = game.resources()
        for number, (key, icon) in enumerate(RESOURCES):
            x = 8 + number * 58
            r.icon(image, icon, (x, 26), 18)
            r.text(draw, (x + 21, 25), now[key], INK, r.small)
            change = now[key] - journal.morning.get(key, now[key])
            if change:
                r.text(draw, (x + 21, 37), f"{change:+d}", GOOD if change > 0 else BAD, r.small)

        # 사람마다 한 줄: 얼굴, 그리고 오늘 그 사람에게 있었던 일을 아이콘으로 (선원 순서대로)
        names = [person["name"] for person in STORY["crew"] if person["name"] in journal.marks]
        top = min(app.cursor, max(0, len(names) - ROWS))
        for row, name in enumerate(names[top:top + ROWS]):
            self._person_row(image, draw, game, name, journal.marks[name], 58 + row * 22)

        if game.vote_left:                                  # 불신임 경고: 꺼진 하트 + 해골 + 남은 날
            r.icon(image, "하트", (8, 214), 18, dim=True)
            r.icon(image, "해골", (30, 214), 18)
            r.text(draw, (52, 216), game.vote_left, BAD, r.small)
        r.icon(image, "달", (212, 214), 20)                 # A = 다음 아침

    def _person_row(self, image, draw, game, name, marks, y):
        """얼굴 + 아이콘들. 숫자가 있으면 옆에 (+6, -1), "x"면 빨간 빗금(못 함)."""
        r = self.r
        face = r.face(game, name, 20)
        if face:
            image.paste(face, (8, y), face)
        x = 34
        for icon, amount in marks:
            r.icon(image, icon, (x, y + 2), 16)
            if amount == "x":
                draw.line((x, y + 2, x + 15, y + 17), fill=BAD, width=2)
                x += 20
            elif amount is not None:
                label = f"+{amount}" if isinstance(amount, int) and amount > 0 else str(amount)
                r.text(draw, (x + 18, y + 4), label, INK, r.small)
                x += 24 + round(r.small.getlength(label))
            else:
                x += 20
