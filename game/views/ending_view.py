"""엔딩: 제목, 끝난 날, 여덟 명의 결말 (얼굴 / 흐린 얼굴 + 해골 / 흐린 얼굴 + 배낭)."""

from PIL import Image, ImageDraw

from style import ACCENT, INK


class EndingView:
    def __init__(self, renderer):
        self.renderer = renderer

    def draw(self, image, app):
        renderer = self.renderer
        game = app.game
        ending = game.ending_info()
        draw = ImageDraw.Draw(image)
        if ending is not None:
            renderer.text(draw, (14, 30), ending.title, ACCENT, renderer.large)
        else:
            renderer.text(draw, (14, 30), "끝", ACCENT, renderer.large)
        renderer.icon(image, "달", (14, 70), 16)
        renderer.text(draw, (34, 71), game.day, INK, renderer.small)
        for number, person in enumerate(game.crew):     # 캡슐과 같은 순서로 4명씩 두 줄
            x = 16 + (number % 4) * 54
            y = 104 + (number // 4) * 54
            left_behind = not person.dead and game.is_away(person)   # 탐사 중이라 두고 떠났다
            face = renderer.face(game, person.name, 40)
            if face is not None:
                if person.dead or left_behind:
                    see_through = Image.new("RGBA", face.size, (16, 25, 35, 0))
                    face = Image.blend(see_through, face, 0.4)       # 흐리게
                image.paste(face, (x, y), face)
            if person.dead:
                renderer.icon(image, "해골", (x + 24, y + 24), 18)
            elif left_behind:
                renderer.icon(image, "배낭", (x + 24, y + 24), 18)
        renderer.icon(image, "달", (212, 214), 20)     # A = 타이틀로
