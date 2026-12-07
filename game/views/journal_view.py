"""선장 일지: 종이 한 장. 게임의 거의 모든 이야기가 이 화면에서 나온다.

쪽의 종류 (controller.py가 만든다)
    "diary"  : 아침 일지 한 쪽. 선장의 글 + 아래 아이콘 하나
    "text"   : 대사 한 쪽. 말하는 사람의 작은 얼굴과 이름 + 대사 (이름이 ""이면 서술)
    "choice" : 사건 선택지. 위아래로 고르고 A로 정한다
"""

from PIL import ImageDraw

from game import EVENTS
from style import ACCENT

PAPER = "#efe3c8"      # 종이
EDGE = "#d9c9a6"       # 종이 테두리
INK = "#3a3226"        # 글씨
SOFT = "#9a8c72"       # 쪽 번호, 흐린 글씨
CHOSEN = "#e3d3ad"     # 고른 선택지의 바탕
MAX_LINES = 8          # 일지 글이 이보다 길면 아이콘과 겹친다 (테스트에서 모든 글을 확인한다)


class JournalView:
    def __init__(self, renderer):
        self.renderer = renderer

    def draw(self, image, app):
        # 부르는 곳: screen.py Renderer.draw (app.screen == "journal")
        # 받는 것  : image = 빈 도화지, app = Controller
        # 읽는 것  : app.pages[app.page_index] (controller가 만든 쪽), app.after_journal (제목), app.cursor (선택지)
        # 결과     : image 위에 종이 + 제목 + 쪽 종류에 맞는 내용 + 쪽 번호
        renderer = self.renderer
        page = app.pages[app.page_index]
        draw = ImageDraw.Draw(image)
        # 종이와, 왼쪽 가장자리를 조금씩 어둡게 한 책장 접힌 자국
        draw.rounded_rectangle((6, 4, 234, 236), 6, fill=EDGE)
        draw.rounded_rectangle((10, 6, 232, 233), 5, fill=PAPER)
        for step in range(12):
            shade = 33 - step * 3
            draw.line((10 + step, 6, 10 + step, 233), fill=(239 - shade, 227 - shade, 200 - shade))
        # 제목: 조작 안내 / 마지막 날 / N일 차
        if app.after_journal == "title":
            title = "조작 안내"
        elif app.after_journal == "end":
            title = "마지막 기록"
        else:
            title = f"{app.game.day}일 차"
        title_x = (240 - renderer.large.getlength(title)) / 2 + 6     # 가운데 정렬
        renderer.text(draw, (title_x, 10), title, INK, renderer.large)

        if page["kind"] == "diary":
            self._diary(image, draw, page)
        elif page["kind"] == "text":
            self._text(image, draw, app, page)
        else:
            self._choice(draw, app, page)
        page_number = f"{app.page_index + 1}/{len(app.pages)}"
        renderer.text(draw, (196, 214), page_number, SOFT, renderer.small)

    def _diary(self, image, draw, page):
        """선장의 글과 아래 가운데 아이콘."""
        for number, line in enumerate(self.renderer.wrap(page["text"], 196)):
            self.renderer.text(draw, (28, 48 + number * 18), line, INK)
        self.renderer.icon(image, page["icon"], (109, 197), 26)

    def _text(self, image, draw, app, page):
        """대사: 말하는 사람이 있으면 왼쪽 위에 작은 얼굴과 이름, 그 아래 대사."""
        renderer = self.renderer
        top = 48
        if page["speaker"] != "":
            face = renderer.face(app.game, page["speaker"], 32)
            if face is not None:
                image.paste(face, (26, 46), face)
            renderer.text(draw, (64, 54), page["speaker"], SOFT)
            top = 88
        for number, line in enumerate(page["lines"]):
            renderer.text(draw, (28, top + number * 18), line, INK)

    def _choice(self, draw, app, page):
        """선택지: 사건 제목과 고를 수 있는 것들. 고른 줄은 바탕을 칠한다."""
        # 묻는 곳: game.py choices (controller.py _journal이 고를 때와 같은 목록이라 줄 번호가 맞는다)
        renderer = self.renderer
        renderer.text(draw, (28, 50), EVENTS[page["event"]].title, SOFT)
        for number, choice in enumerate(app.game.choices(page["event"])):
            y = 78 + number * 26
            if number == app.cursor:
                draw.rectangle((22, y - 3, 226, y + 19), fill=CHOSEN)
                renderer.text(draw, (28, y), "> " + choice["text"], INK)
            else:
                renderer.text(draw, (28, y), "  " + choice["text"], SOFT)
        renderer.text(draw, (28, 214), "위아래로 고르고 A", ACCENT, renderer.small)
