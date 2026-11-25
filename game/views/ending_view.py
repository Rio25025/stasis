"""엔딩 결과 화면: 엔딩 제목, 며칠째에 끝났나, 그리고 여덟 명의 결말을 얼굴로.

    살아남음      : 얼굴
    죽음          : 흐린 얼굴 + 해골
    남겨짐(탐사 중): 흐린 얼굴 + 배낭
"""

from PIL import Image, ImageDraw

from style import ACCENT, INK


class EndingView:
    def __init__(self, renderer):
        self.r = renderer

    def draw(self, image, app):
        r = self.r
        game = app.game
        ending = game.ending_info()
        draw = ImageDraw.Draw(image)
        r.text(draw, (14, 30), ending.title if ending else "끝", ACCENT, r.large)
        r.icon(image, "달", (14, 70), 16)
        r.text(draw, (34, 71), game.day, INK, r.small)

        # 여덟 명의 결말: 4명씩 두 줄
        for number, person in enumerate(game.crew):
            x = 16 + (number % 4) * 54
            y = 104 + (number // 4) * 54
            face = r.face(game, person.name, 40)
            lost = person.dead or game.is_away(person)
            if face:
                if lost:
                    face = Image.blend(Image.new("RGBA", face.size, (16, 25, 35, 0)), face, 0.4)
                image.paste(face, (x, y), face)
            if person.dead:
                r.icon(image, "해골", (x + 24, y + 24), 18)
            elif game.is_away(person):
                r.icon(image, "배낭", (x + 24, y + 24), 18)
        r.icon(image, "달", (212, 214), 20)                 # A = 타이틀로
