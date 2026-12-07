"""타이틀과 발표 장면 고르기."""

from PIL import ImageDraw

from game import Game
from style import ACCENT, BG, INK, MUTED

LABELS = {"new": "새로 시작", "continue": "이어서 하기", "scenes": "발표 장면", "help": "조작 안내"}


class TitleView:
    def __init__(self, renderer):
        self.renderer = renderer

    def draw_title(self, image, app):
        """함교 그림 가운데를 배경으로 제목과 메뉴. 메뉴 순서는 controller.title_items()와 같다."""
        # 부르는 곳: screen.py Renderer.draw (app.screen == "title")
        # 읽는 것  : app.title_items() (메뉴), app.cursor (고른 줄), app.message (알림)
        renderer = self.renderer
        if renderer.bridge is not None:
            left = (renderer.bridge.width - 240) // 2
            image.paste(renderer.bridge.crop((left, 0, left + 240, 240)), (0, 0))
        draw = ImageDraw.Draw(image)
        draw.rectangle((12, 40, 228, 87), fill=BG)
        renderer.text(draw, (20, 48), "DORMANT", ACCENT, renderer.large)
        draw.rectangle((14, 92, 228, 139), fill=BG)
        renderer.text(draw, (19, 97), "네 사람, 통조림, 14일", INK, renderer.small)
        renderer.text(draw, (19, 117), "선택은 쌓인다", MUTED, renderer.small)
        draw.rectangle((0, 145, 239, 239), fill=BG)
        for number, item in enumerate(app.title_items()):
            renderer.row(draw, 150 + number * 22, LABELS[item], number == app.cursor)
        if app.message != "":
            renderer.text(draw, (10, 222), app.message, MUTED, renderer.small)

    def draw_scenes(self, image, app):
        """발표 장면 목록: scenes/ 폴더의 저장 파일마다 장면 이름 한 줄 (8개까지)."""
        # 부르는 곳: screen.py Renderer.draw (app.screen == "scenes")
        # 읽는 것  : app.scene_files() (파일 목록), game.py Game.read_label (장면 이름)
        draw = ImageDraw.Draw(image)
        self.renderer.text(draw, (14, 12), "발표 장면", ACCENT)
        files = app.scene_files()
        for number, path in enumerate(files[:8]):
            self.renderer.row(draw, 40 + number * 24, Game.read_label(path), number == app.cursor)
