"""말 걸기 화면: 방을 어둡게 깔고, 왼쪽 위에 그 사람의 큰 초상화(표정=호감도),
그 밑에 체력·호감도, 아래 상자에 이름과 메뉴.

    메뉴(talk)  : 이야기한다 / 지시한다 / 살펴본다
    지시(orders): 그 사람에게 내릴 수 있는 지시들 + 지시 거두기. 지금 걸린 지시는 노란색.
방에 여러 명이 있으면 이름 옆에 < > 가 보이고, 좌우로 사람을 바꾼다.
"""

from PIL import ImageDraw

from game import ORDERS
from style import ACCENT, BG, INK, LINE, MUTED, PANEL, WARN

LABELS = {"chat": "이야기한다", "order": "지시한다", "look": "살펴본다"}


class TalkView:
    def __init__(self, renderer):
        self.r = renderer

    def draw(self, app, listing):
        """listing: "talk"(메뉴) 또는 "orders"(지시 목록)."""
        r = self.r
        game = app.game
        person = app.talking_to()
        image = r.dialogues.dim_room(app)
        portrait = r.portrait(game, person.name)
        if portrait is not None:
            image.paste(portrait, (8, 12), portrait)
        r.stats_bar(image, person, 6, 118)              # CG 밑에 체력과 호감도

        draw = ImageDraw.Draw(image)
        draw.rectangle((0, 140, 239, 239), fill=BG)
        draw.line((0, 140, 239, 140), fill=LINE)
        name = f"< {person.name} >" if len(app.talk_with) > 1 else person.name
        r.text(draw, (10, 146), name, ACCENT, r.small)

        if listing == "talk":
            rows = [(LABELS[item], MUTED if item == "chat" and person.talked == game.day else INK)
                    for item in app.talk_items()]       # 오늘 이미 이야기했으면 흐리게
        else:
            rows = []
            for order_id in app.order_items():
                if order_id is None:
                    rows.append(("지시 거두기", MUTED))
                else:
                    rows.append((ORDERS[order_id].text, WARN if person.order == order_id else INK))
        for number, (label, color) in enumerate(rows):
            y = 166 + number * 22
            if number == app.cursor:
                draw.rectangle((6, y - 3, 233, y + 17), fill=PANEL)
            selected_color = WARN if color == WARN else ACCENT      # 걸려 있는 지시는 골라도 노란색
            r.text(draw, (14, y), ("> " if number == app.cursor else "  ") + label,
                   selected_color if number == app.cursor else color)
        return image
