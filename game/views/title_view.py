"""타이틀 화면."""

from PIL import ImageDraw

from style import ACCENT, BG, INK, MUTED


class TitleView:
    def __init__(self, renderer):
        self.r = renderer      # 그림·글꼴과 공통 도구(text, row, footer …)는 Renderer가 들고 있다

    def draw_title(self, image, app):
        """함교 그림을 배경으로 제목과 메뉴(새로 시작, 이어서 하기, 조작 안내)."""
        r = self.r
        if r.title_art is not None:
            image.paste(r.title_art, (0, 0))
        draw = ImageDraw.Draw(image)
        draw.rectangle((12, 40, 228, 87), fill=BG)
        r.text(draw, (20, 48), "STASIS / 30", ACCENT, r.large)
        draw.rectangle((14, 92, 228, 139), fill=BG)
        r.text(draw, (19, 97), "선장 인격 복원 완료", INK, r.small)
        r.text(draw, (19, 117), "항성 폭풍까지 30일", MUTED, r.small)
        labels = {"new": "새로 시작", "continue": "이어서 하기", "help": "조작 안내"}
        draw.rectangle((0, 145, 239, 222), fill=BG)
        for index, item in enumerate(app.title_items()):
            r.row(draw, 150 + index * 24, labels[item], index == app.cursor)
        if app.message:
            r.footer(draw, app.message)
