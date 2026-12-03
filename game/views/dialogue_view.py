"""방 그림을 어둡게 깔고 띄우는 화면: 대화, 사건 선택지, 지시 메뉴, 예/아니요 확인창."""

from PIL import Image, ImageDraw

from crew import HOME
from game import EVENTS, ORDERS, ROOMS
from style import ACCENT, BG, LINE, MUTED, SIZE, WARN


class DialogueView:
    def __init__(self, renderer):
        self.renderer = renderer

    def dim_room(self, app, amount=0.55):
        """뒤에 깔 방 그림을 어둡게 눌러 둔다 (초상화와 글자가 잘 보이게). 캡슐 화면에서 왔으면 동면실."""
        if app.after_dialogue == "pods":
            index = ROOMS.index("동면실")
        else:
            index = app.room_index
        image = self.renderer.rooms.draw(app.game, index)
        dark = Image.new("RGB", (SIZE, SIZE), BG)
        return Image.blend(image, dark, amount)       # 두 그림을 섞는다 (amount만큼 어둡게)

    def panel(self, image, top):
        """아래쪽을 단색 상자로 덮는다. 방 그림 위에 글자를 바로 쓰면 읽기 어렵다."""
        draw = ImageDraw.Draw(image)
        draw.rectangle((0, top, 239, 239), fill=BG)
        draw.line((0, top, 239, top), fill=LINE)
        return draw

    def draw_dialogue(self, app):
        """왼쪽 위에 초상화(표정 = 호감도)와 체력·호감도, 아래에 대사 상자. 이름이 없으면 서술."""
        renderer = self.renderer
        speaker, lines = app.pages[app.page_index]
        # 방에서 이어지는 대화면 방을 배경으로, 프롤로그·엔딩 장면 등은 빈 배경으로.
        if app.after_dialogue in ["room", "choice", "pods"]:
            image = self.dim_room(app)
        else:
            image = Image.new("RGB", (SIZE, SIZE), BG)
        portrait = None
        if speaker != "":
            portrait = renderer.portrait(app.game, speaker)
        if portrait is not None:
            image.paste(portrait, (8, 12), portrait)
        if speaker in HOME:
            renderer.stats_bar(image, app.game.find(speaker), 6, 118)
        draw = self.panel(image, 140)
        if portrait is not None:
            renderer.text(draw, (10, 146), speaker, ACCENT, renderer.small)
        else:
            renderer.text(draw, (10, 146), speaker, MUTED, renderer.small)
        for number, line in enumerate(lines):
            renderer.text(draw, (10, 164 + number * 17), line)
        page = f"{app.page_index + 1}/{len(app.pages)}"
        renderer.text(draw, (196, 146), page, MUTED, renderer.small)
        return image

    def draw_choice(self, app):
        """사건 선택지: 아래 상자에 사건 제목과 선택지. 선택지 수에 맞춰 상자 높이가 바뀐다."""
        image = self.dim_room(app)
        choices = app.game.choices(app.event_id)
        top = 214 - len(choices) * 22
        draw = self.panel(image, top)
        self.renderer.text(draw, (10, top + 5), EVENTS[app.event_id].title, WARN, self.renderer.small)
        for number, choice in enumerate(choices):
            self.renderer.row(draw, top + 24 + number * 22, choice["text"], number == app.cursor)
        return image

    def draw_orders(self, app):
        """지시 메뉴: "이름 · 지시". 지금 걸려 있는 지시는 노란색."""
        image = self.dim_room(app)
        top = 214 - len(app.order_rows) * 22
        draw = self.panel(image, top)
        self.renderer.text(draw, (10, top + 5), "지시", WARN, self.renderer.small)
        for number, row in enumerate(app.order_rows):
            kind, name, order_id = row
            if kind == "order":
                label = name + " · " + ORDERS[order_id].text
            elif kind == "clear":
                label = name + " · 지시 거두기"
            else:
                label = "살펴본다"
            y = top + 24 + number * 22
            selected = number == app.cursor
            self.renderer.row(draw, y, label, selected)
            if kind == "order" and app.game.find(name).order == order_id:
                # 걸려 있는 지시는 같은 자리에 노란 글씨로 덧쓴다.
                if selected:
                    self.renderer.text(draw, (13, y), "> " + label, WARN)
                else:
                    self.renderer.text(draw, (13, y), "  " + label, WARN)
        return image

    def draw_confirm(self, app, icon):
        """예/아니요: 큰 아이콘(A) + 엑스(B). 하루 마치기는 달, 출발은 엔진."""
        image = self.dim_room(app, 0.6)
        draw = ImageDraw.Draw(image)
        draw.rectangle((50, 80, 190, 160), fill=BG, outline=LINE)
        self.renderer.icon(image, icon, (70, 96), 40)
        self.renderer.icon(image, "안보냄", (138, 104), 28)
        self.renderer.text(draw, (86, 140), "A", ACCENT, self.renderer.small)
        self.renderer.text(draw, (149, 140), "B", MUTED, self.renderer.small)
        return image
