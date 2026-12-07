"""엔딩: 제목, 끝난 날, 네 명의 결말 (얼굴 / 흐린 얼굴 + 해골)."""

from PIL import Image, ImageDraw

from style import ACCENT, INK


class EndingView:
    def __init__(self, renderer):
        self.renderer = renderer

    def draw(self, image, app):
        # 부르는 곳: screen.py Renderer.draw (app.screen == "end")
        # 읽는 것  : game.ending_info() (엔딩 제목), game.day, game.crew (살았나 죽었나)
        renderer = self.renderer
        game = app.game
        ending = game.ending_info()
        draw = ImageDraw.Draw(image)
        if ending is not None:
            renderer.text(draw, (14, 30), ending.title, ACCENT, renderer.large)
        else:
            renderer.text(draw, (14, 30), "끝", ACCENT, renderer.large)
        renderer.text(draw, (14, 70), f"{game.day}일 차", INK, renderer.small)
        for number, person in enumerate(game.crew):
            x = 16 + number * 54
            y = 110
            face = renderer.face(game, person.name, 44)
            if face is not None:
                if person.dead:
                    see_through = Image.new("RGBA", face.size, (16, 25, 35, 0))
                    face = Image.blend(see_through, face, 0.35)      # 흐리게
                image.paste(face, (x, y), face)
            renderer.text(draw, (x, y + 50), person.name, INK, renderer.small)
            if person.dead:
                renderer.icon(image, "해골", (x + 24, y + 24), 20)
        renderer.icon(image, "달", (212, 214), 20)     # A = 타이틀로
