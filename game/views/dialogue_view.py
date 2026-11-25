"""방 그림을 어둡게 깔고 그 위에 띄우는 화면들: 대화, 사건 선택지, 하루 마치기 확인창."""

from PIL import Image, ImageDraw

from crew import HOME
from game import EVENTS, ROOMS
from style import ACCENT, BG, LINE, MUTED, SIZE, WARN


class DialogueView:
    def __init__(self, renderer):
        self.r = renderer

    def dim_room(self, app, amount=0.55, room_index=None, look=None):
        """뒤에 깔 방 그림을 어둡게 눌러 둔다. 인물과 글자가 잘 보이게."""
        index = app.room_index if room_index is None else room_index
        image = self.r.rooms.draw(app.game, index, app.look if look is None else look)
        return Image.blend(image, Image.new("RGB", (SIZE, SIZE), BG), amount)

    def draw_dialogue(self, app):
        """대화: 왼쪽 위에 큰 초상화(표정=호감도), 그 밑에 체력·호감도, 아래에 대사 상자."""
        r = self.r
        game = app.game
        speaker, lines = app.pages[app.page_index]
        if app.after_dialogue in ("room", "choice", "talk"):
            image = self.dim_room(app)
        elif app.after_dialogue == "pods":
            image = self.dim_room(app, room_index=ROOMS.index("동면실"), look=0.5)
        else:
            image = Image.new("RGB", (SIZE, SIZE), BG)
        portrait = r.portrait(game, speaker)
        if portrait is not None:
            image.paste(portrait, (8, 140 - 128), portrait)
        if speaker in HOME:
            r.stats_bar(image, game.find(speaker), 6, 118)   # CG 밑에 체력과 호감도
        draw = ImageDraw.Draw(image)
        draw.rectangle((0, 140, 239, 239), fill=BG)
        draw.line((0, 140, 239, 140), fill=LINE)
        # 사람이면 이름을 밝게, '조작 안내'나 '관찰' 같은 설명이면 흐리게 쓴다.
        r.text(draw, (10, 146), speaker, ACCENT if portrait is not None else MUTED, r.small)
        for index, line in enumerate(lines):
            r.text(draw, (10, 164 + index * 17), line)
        r.text(draw, (196, 146), f"{app.page_index + 1}/{len(app.pages)}", MUTED, r.small)
        return image

    def draw_choice(self, app):
        """사건 선택지: 아래 상자에 사건 제목과 선택지를 나열한다."""
        r = self.r
        image = self.dim_room(app)
        draw = ImageDraw.Draw(image)
        choices = app.game.choices(app.event_id)
        top = 232 - 18 - len(choices) * 22
        draw.rectangle((0, top, 239, 239), fill=BG)
        draw.line((0, top, 239, top), fill=LINE)
        r.text(draw, (10, top + 5), EVENTS[app.event_id].title, WARN, r.small)
        for number, choice in enumerate(choices):
            r.row(draw, top + 24 + number * 22, choice["text"], number == app.cursor)
        return image

    def draw_confirm(self, app, icon="달"):
        """예/아니요를 묻는 작은 창. 글 대신 그림: 큰 아이콘 + A(예), 엑스 + B(아니요).
        하루를 마칠까요? → 달 / 출발할까요? → 엔진"""
        r = self.r
        image = self.dim_room(app, amount=0.6)
        draw = ImageDraw.Draw(image)
        draw.rectangle((50, 80, 190, 160), fill=BG, outline=LINE)
        r.icon(image, icon, (70, 96), 40)
        r.icon(image, "안보냄", (138, 104), 28)
        r.text(draw, (86, 140), "A", ACCENT, r.small)
        r.text(draw, (149, 140), "B", MUTED, r.small)
        return image
