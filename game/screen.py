"""게임 상태를 240×240 그림 한 장으로 만드는 Renderer (식당의 플레이팅).

PC 창과 라즈베리파이 LCD가 같은 Pillow 그림을 쓴다.
화면마다의 배치는 views/의 클래스가 맡고, 여기엔 그림 불러오기와 여러 화면이 같이 쓰는 도구가 있다.

    renderer = Renderer()
    image = renderer.draw(app)     # app.screen에 맞는 화면 한 장 (240×240)

Renderer는 게임 상태를 읽기만 하고 바꾸지 않는다.
"""

import sys

from PIL import Image, ImageDraw, ImageFont

from crew import AFFINITY_MAX, HOME, HP_MAX
from game import ROOMS
from story import STORY
from style import ACCENT, ASSET_DIR, BAD, BG, EMPTY, GOOD, INK, PANEL, SIZE, WARN, find_font
from views.dialogue_view import DialogueView
from views.diary_view import DiaryView
from views.ending_view import EndingView
from views.evening_view import EveningView
from views.report_view import ReportView
from views.room_view import RoomView
from views.title_view import TitleView

FACE_PORTRAIT = {"찡그림": "화남", "무표정": "기본", "웃음": "기쁨"}   # 호감도 얼굴 → 초상화 표정
SPRITES = {                    # 이름 → (파일, 높이). 가로는 원래 비율대로 맞춘다
    "capsule_closed": ("캡슐_닫힘.png", 22),
    "capsule_open": ("캡슐_열림.png", 34),
    "capsule_broken": ("캡슐_파손.png", 22),
    "box": ("상자.png", 24),
    "parts": ("부품.png", 12),
    "alert": ("경보.png", 14),
}
LINES_PER_PAGE = 4     # 대화 상자 한 칸에 들어가는 줄 수


def thirty_percent(value):
    """투명도 값을 30%로 줄인다 (흐린 아이콘). Pillow의 point()가 픽셀마다 이 함수를 부른다."""
    return value * 30 // 100


def load(path, mode):
    """그림 파일을 읽는다. mode: "RGB"(불투명) / "RGBA"(투명 배경). with로 열면 다 읽은 뒤 파일을 닫는다."""
    with Image.open(path) as image:
        return image.convert(mode)


class Renderer:
    def __init__(self):
        font = find_font()
        self.font = ImageFont.truetype(font, 13)      # 보통 글자
        self.small = ImageFont.truetype(font, 11)     # 작은 글자 (이름표, 숫자)
        self.large = ImageFont.truetype(font, 25)     # 큰 글자 (제목)
        self.missing_art = []                         # 못 찾은 그림 파일
        self._load_art()
        # 화면 하나 = 클래스 하나. 각 화면은 이 Renderer의 그림과 도구를 빌려 쓴다.
        self.rooms = RoomView(self)
        self.dialogues = DialogueView(self)
        self.evenings = EveningView(self)
        self.reports = ReportView(self)
        self.diaries = DiaryView(self)
        self.endings = EndingView(self)
        self.title = TitleView(self)

    def _read(self, folder, name, mode):
        """assets/folder/name 그림을 읽는다. 없으면 None을 돌려주고 missing_art에 적는다."""
        path = ASSET_DIR / folder / name
        if path.is_file():
            return load(path, mode)
        self.missing_art.append(folder + "/" + name)
        return None

    def _load_art(self):
        """시작할 때 그림을 다 읽어 둔다. 없는 그림은 건너뛰고 터미널에 알린다."""
        self.art = {}                                 # 방 그림 (가로 427)
        for room in ROOMS:
            self.art[room] = self._read("rooms", room + ".png", "RGB")
        self.crew_art = {}                            # 선원 전신 그림
        for data in STORY["crew"]:
            name = data["name"]
            self.crew_art[name] = self._read("crew", name + ".png", "RGBA")
        self.sprites = {}                             # 캡슐, 상자, 부품
        for key in SPRITES:
            filename, height = SPRITES[key]
            image = self._read("sprites", filename, "RGBA")
            if image is not None:
                width = round(image.width * height / image.height)
                self.sprites[key] = image.resize((width, height))
        self.icons = {}                               # 아이콘: 파일 이름(확장자 뺀 것)으로 찾는다. 예) "통조림"
        for path in (ASSET_DIR / "icons").glob("*.png"):
            self.icons[path.stem] = load(path, "RGBA")
        self.portraits = {}                           # (이름, 표정) → 128×128 초상화
        names = []
        for data in STORY["crew"]:
            names.append(data["name"])
        names.append("노아")
        for name in names:
            file_name = name
            if name == "노아":
                file_name = "NOA"
            for face in ["기본", "기쁨", "화남"]:
                path = ASSET_DIR / "portraits" / f"{file_name}_{face}.png"
                if path.is_file():
                    self.portraits[(name, face)] = load(path, "RGBA").resize((128, 128), Image.NEAREST)
        if len(self.missing_art) > 0:
            print(f"경고: 그림 {len(self.missing_art)}개를 못 찾았습니다 (예: assets/{self.missing_art[0]}). "
                  "한글 파일 이름이 압축을 풀며 깨졌을 수 있어요. README의 '압축 풀기'를 보세요.",
                  file=sys.stderr)

    # ------------------------------------------------------------ 화면 고르기
    def draw(self, app):
        """지금 화면(app.screen)에 맞는 그림 한 장. 방 위에 띄우는 화면과 배경을 새로 칠하는 화면이 있다."""
        screen = app.screen
        if screen == "room":
            return self.rooms.draw(app.game, app.room_index, None, app.message)
        if screen == "pods":
            return self.rooms.draw(app.game, ROOMS.index("동면실"), app.cursor, app.message)
        if screen == "dialogue":
            return self.dialogues.draw_dialogue(app)
        if screen == "choice":
            return self.dialogues.draw_choice(app)
        if screen == "orders":
            return self.dialogues.draw_orders(app)
        if screen == "confirm":
            return self.dialogues.draw_confirm(app, "달")
        if screen == "launch":
            return self.dialogues.draw_confirm(app, "엔진")
        # 나머지 화면은 빈 배경 위에 새로 그린다.
        image = Image.new("RGB", (SIZE, SIZE), BG)
        if screen == "title":
            self.title.draw_title(image, app)
        elif screen == "scenes":
            self.title.draw_scenes(image, app)
        elif screen == "evening":
            self.evenings.draw(image, app)
        elif screen == "report":
            self.reports.draw(image, app)
        elif screen == "diary":
            self.diaries.draw(image, app)
        elif screen == "end":
            self.endings.draw(image, app)
        return image

    # ------------------------------------------------------------ 여러 화면이 같이 쓰는 도구
    def text(self, draw, xy, value, color=INK, font=None):
        """화면 글자는 모두 이 함수로 그린다. 숫자도 str()로 바꿔 준다."""
        if font is None:
            font = self.font
        draw.text(xy, str(value), font=font, fill=color)

    def icon(self, image, name, xy, size=24, dim=False):
        """아이콘을 붙인다. dim이면 흐리게 (꺼짐, 고르지 않음)."""
        if name not in self.icons:
            return
        icon = self.icons[name].resize((size, size), Image.NEAREST)   # NEAREST: 픽셀 그림이 뭉개지지 않게
        if dim:
            alpha = icon.getchannel("A").point(thirty_percent)     # 투명도 채널의 모든 값을 30%로
            icon.putalpha(alpha)
        image.paste(icon, xy, icon)      # 세 번째 인수 = 투명한 부분은 붙이지 않는다

    def stamp(self, image, key, xy):
        """캡슐·상자 같은 스프라이트를 붙인다."""
        if key in self.sprites:
            sprite = self.sprites[key]
            image.paste(sprite, xy, sprite)

    def portrait(self, game, speaker):
        """말하는 사람의 초상화. 선원이면 호감도에 맞는 표정 (없으면 기본 표정)."""
        face = "기본"
        if speaker in HOME:
            face = FACE_PORTRAIT[game.find(speaker).face]
        if (speaker, face) in self.portraits:
            return self.portraits[(speaker, face)]
        if (speaker, "기본") in self.portraits:
            return self.portraits[(speaker, "기본")]
        return None

    def face(self, game, name, size):
        """작은 얼굴: 초상화를 size×size로 줄인 것 (저녁 화면, 밤 정산, 엔딩)."""
        portrait = self.portrait(game, name)
        if portrait is None:
            return None
        return portrait.resize((size, size), Image.NEAREST)

    def stats_bar(self, image, person, x, y):
        """체력(하트 5개)과 호감도(얼굴 + 10칸)를 한 줄로."""
        draw = ImageDraw.Draw(image)
        draw.rectangle((x, y, x + 132, y + 20), fill=BG)
        for heart in range(HP_MAX):
            self.icon(image, "하트", (x + 4 + heart * 13, y + 4), 12, dim=person.hp <= heart)
        self.icon(image, person.face, (x + 74, y + 3), 14)
        for step in range(AFFINITY_MAX):
            if step < 3:
                color = BAD
            elif step < 6:
                color = WARN
            else:
                color = GOOD
            if step >= person.affinity:
                color = EMPTY                 # 호감도보다 높은 칸은 꺼진 칸
            draw.rectangle((x + 92 + step * 4, y + 6, x + 94 + step * 4, y + 15), fill=color)

    def row(self, draw, y, label, selected):
        """메뉴 한 줄. 고른 줄은 어두운 바탕 + "> "."""
        if selected:
            draw.rectangle((8, y - 2, 232, y + 20), fill=PANEL)
            self.text(draw, (13, y), "> " + label, ACCENT)
        else:
            self.text(draw, (13, y), "  " + label, INK)

    def wrap(self, text, width, font=None):
        """띄어쓰기 단위로 줄을 바꾼다. 한 낱말이 한 줄보다 길면 글자 단위로 자른다."""
        if font is None:
            font = self.font
        lines = []
        line = ""
        for word in text.split(" "):
            if line == "":
                candidate = word
            else:
                candidate = line + " " + word
            if font.getlength(candidate) <= width:      # 이 낱말까지 한 줄에 들어간다
                line = candidate
                continue
            if line != "":
                lines.append(line)
            line = ""
            for letter in word:                         # 낱말을 새 줄에서 시작 (너무 길면 글자 단위로)
                if font.getlength(line + letter) > width:
                    lines.append(line)
                    line = ""
                line = line + letter
        lines.append(line)
        return lines

    def paginate(self, dialogue):
        """대사를 대화 상자 한 칸(4줄)씩 나눈다. [(말하는 사람, [줄들]), ...]"""
        pages = []
        for speaker, text in dialogue:
            lines = self.wrap(text, 218)
            for start in range(0, len(lines), LINES_PER_PAGE):
                pages.append((speaker, lines[start:start + LINES_PER_PAGE]))
        return pages
