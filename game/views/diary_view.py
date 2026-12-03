"""아침 선장 일지: 종이 한 장에 "N일 차", 선장의 글, 아래에 관련 아이콘 하나."""

from PIL import ImageDraw

from diary import DIARY, OMEN_ICON
from style import BG, WARN

PAPER = "#efe3c8"      # 종이
EDGE = "#d9c9a6"       # 종이 테두리
INK = "#3a3226"        # 글씨
SOFT = "#9a8c72"       # 쪽 번호
MAX_LINES = 8          # 이보다 길면 아이콘과 겹친다 (테스트에서 모든 글을 확인한다)


class DiaryView:
    def __init__(self, renderer):
        self.renderer = renderer

    def draw(self, image, app):
        renderer = self.renderer
        page = app.diary[app.diary_index]
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((6, 4, 234, 236), 6, fill=EDGE)
        draw.rounded_rectangle((10, 6, 232, 233), 5, fill=PAPER)
        for step in range(12):                       # 왼쪽 가장자리를 조금씩 어둡게: 책장이 접힌 느낌
            shade = 33 - step * 3
            draw.line((10 + step, 6, 10 + step, 233), fill=(239 - shade, 227 - shade, 200 - shade))
        title = DIARY["title"].replace("{날}", str(app.game.day))
        title_x = (240 - renderer.large.getlength(title)) / 2 + 6     # 가운데 정렬
        renderer.text(draw, (title_x, 10), title, INK, renderer.large)
        for number, line in enumerate(renderer.wrap(page["text"], 196)):
            renderer.text(draw, (28, 48 + number * 18), line, INK)
        if page["icon"] == OMEN_ICON:                # 전조: 방에 뜨는 노란 '!'와 같은 모양
            draw.ellipse((110, 198, 134, 222), fill=WARN, outline=INK)
            renderer.text(draw, (119, 201), "!", BG)
        else:
            renderer.icon(image, page["icon"], (109, 197), 26)
        page_number = f"{app.diary_index + 1}/{len(app.diary)}"
        renderer.text(draw, (196, 212), page_number, SOFT, renderer.small)
