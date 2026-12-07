"""게임 상태를 240×240 그림 한 장으로 만드는 Renderer (식당의 플레이팅).

PC 창과 라즈베리파이 LCD가 같은 Pillow 그림을 쓴다. 화면마다의 배치는 views/의 클래스가 맡고,
여기엔 그림 불러오기와 여러 화면이 같이 쓰는 도구가 있다. 게임 상태는 읽기만 한다.

    renderer = Renderer()
    image = renderer.draw(app)     # app.screen에 맞는 화면 한 장 (240×240)
"""

import sys

from PIL import Image, ImageDraw, ImageFont

from crew import HP_MAX
from story import STORY
from style import ACCENT, ASSET_DIR, BG, INK, PANEL, SIZE, find_font
from views.ending_view import EndingView
from views.journal_view import JournalView
from views.ration_view import RationView
from views.title_view import TitleView

FACE_PORTRAIT = {"찡그림": "화남", "무표정": "기본", "웃음": "기쁨"}   # 호감도 얼굴 → 초상화 표정
LINES_PER_PAGE = 6     # 일지 한 쪽에 들어가는 대사 줄 수
TEXT_WIDTH = 196       # 일지 글 한 줄의 폭 (픽셀)


def thirty_percent(value):
    """투명도 값을 30%로 줄인다 (흐린 아이콘). Pillow의 point()가 픽셀마다 이 함수를 부른다."""
    return value * 30 // 100


def load(path, mode):
    """그림 파일을 읽는다. mode: "RGB"(불투명) / "RGBA"(투명 배경). with로 열면 다 읽은 뒤 파일을 닫는다."""
    with Image.open(path) as image:
        return image.convert(mode)


class Renderer:
    # 만드는 곳: main.py  renderer = Renderer()
    # 부르는 곳: bonnet.py 반복문 renderer.draw(app) (PC는 main.py show)
    #            controller.py text_pages가 빌려 간 paginate (main.py에서 Controller에 넘겨줌)
    # 규칙     : 게임 상태(app, app.game)는 읽기만 한다. 바꾸는 건 Controller와 Game뿐
    def __init__(self):
        # 결과: 폰트 3가지, 그림 전부, 화면 담당 4개(views/)가 준비된다
        font = find_font()                            # → style.py find_font (한글 글꼴 경로)
        self.font = ImageFont.truetype(font, 13)      # 보통 글자
        self.small = ImageFont.truetype(font, 11)     # 작은 글자 (이름, 숫자)
        self.large = ImageFont.truetype(font, 25)     # 큰 글자 (제목)
        self._load_art()
        # 화면 하나 = 클래스 하나. 각 화면은 이 Renderer의 그림과 도구를 빌려 쓴다.
        self.title = TitleView(self)
        self.journal = JournalView(self)
        self.ration = RationView(self)
        self.ending = EndingView(self)

    def _load_art(self):
        """시작할 때 그림을 다 읽어 둔다: 함교 그림(타이틀, 저녁 방), 아이콘, 초상화, 전신 그림."""
        self.missing_art = []
        bridge = ASSET_DIR / "rooms" / "함교.png"
        self.bridge = None
        if bridge.is_file():
            self.bridge = load(bridge, "RGB")
        else:
            self.missing_art.append("rooms/함교.png")
        self.icons = {}                               # 아이콘: 파일 이름(확장자 뺀 것)으로 찾는다. 예) "통조림"
        for path in (ASSET_DIR / "icons").glob("*.png"):
            self.icons[path.stem] = load(path, "RGBA")
        if len(self.icons) == 0:
            self.missing_art.append("icons/*.png")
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
                elif face == "기본":
                    self.missing_art.append(f"portraits/{file_name}_{face}.png")
        self.crate = None                             # 저녁 방의 보급 상자 (원본이 커서 44×41로 줄여 둔다)
        crate = ASSET_DIR / "sprites" / "상자.png"
        if crate.is_file():
            self.crate = load(crate, "RGBA").resize((44, 41), Image.LANCZOS)
        else:
            self.missing_art.append("sprites/상자.png")
        self.bodies = {}                              # 이름 → 전신 그림 (저녁 방 화면에 서 있는 모습)
        for data in STORY["crew"]:
            path = ASSET_DIR / "crew" / f"{data['name']}.png"
            if path.is_file():
                self.bodies[data["name"]] = load(path, "RGBA")
            else:
                self.missing_art.append(f"crew/{data['name']}.png")
        if len(self.missing_art) > 0:
            print(f"경고: 그림 {len(self.missing_art)}개를 못 찾았습니다 (예: assets/{self.missing_art[0]}). "
                  "한글 파일 이름이 압축을 풀며 깨졌을 수 있어요. README의 '압축 풀기'를 보세요.",
                  file=sys.stderr)

    def draw(self, app):
        """지금 화면(app.screen)에 맞는 그림 한 장."""
        # 부르는 곳: bonnet.py 반복문 ④ (버튼을 눌렀을 때), main.py show (PC)
        # 받는 것  : app = Controller (screen, cursor, pages ... 와 app.game을 읽는다)
        # 보내는 곳: app.screen에 맞는 views/ 화면 담당 (controller.py handle과 같은 생각)
        # 돌려줌   : 240×240 Pillow 그림 → bonnet.py가 display.image()로 LCD에 보낸다
        image = Image.new("RGB", (SIZE, SIZE), BG)    # 빈 도화지. 아래 화면 담당이 여기에 그린다
        if app.screen == "title":
            self.title.draw_title(image, app)
        elif app.screen == "scenes":
            self.title.draw_scenes(image, app)
        elif app.screen == "journal":
            self.journal.draw(image, app)
        elif app.screen == "ration":
            self.ration.draw(image, app)
        elif app.screen == "end":
            self.ending.draw(image, app)
        return image

    # ------------------------------------------------------------ 여러 화면이 같이 쓰는 도구
    # 아래 함수들은 views/ 화면 담당들이 self.renderer.text(...)처럼 빌려 쓴다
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

    def small_icon(self, image, name, xy, dim=False):
        """24×24 아이콘을 정확히 절반(12×12)으로 붙인다. BOX는 2×2 칸을 평균 내서 줄인다 (덜 뭉개진다)."""
        if name not in self.icons:
            return
        icon = self.icons[name].resize((12, 12), Image.BOX)
        if dim:
            alpha = icon.getchannel("A").point(thirty_percent)
            icon.putalpha(alpha)
        image.paste(icon, xy, icon)

    def face(self, game, name, size):
        """초상화를 size×size로. 선원이면 호감도에 맞는 표정 (없으면 기본 표정)."""
        # 부르는 곳: views/ (일지 대사의 작은 얼굴, 배급 화면 위 띠와 배낭 칸, 엔딩 화면)
        # 묻는 곳  : crew.py Crew.face (웃음/무표정/찡그림) → FACE_PORTRAIT로 그림 파일 표정 이름
        expression = "기본"
        person = game.find(name)
        if person is not None:
            expression = FACE_PORTRAIT[person.face]
        portrait = None
        if (name, expression) in self.portraits:
            portrait = self.portraits[(name, expression)]
        elif (name, "기본") in self.portraits:
            portrait = self.portraits[(name, "기본")]
        if portrait is None:
            return None
        return portrait.resize((size, size), Image.NEAREST)

    def hearts(self, image, person, x, y, size=10):
        """체력: 하트 5개 (남은 만큼 진하게)."""
        for heart in range(HP_MAX):
            self.icon(image, "하트", (x + heart * (size + 2), y), size, dim=person.hp <= heart)

    def row(self, draw, y, label, selected, x=13):
        """메뉴 한 줄. 고른 줄은 어두운 바탕 + "> "."""
        if selected:
            draw.rectangle((x - 5, y - 2, 232, y + 20), fill=PANEL)
            self.text(draw, (x, y), "> " + label, ACCENT)
        else:
            self.text(draw, (x, y), "  " + label, INK)

    def wrap(self, text, width, font=None):
        """띄어쓰기 단위로 줄을 바꾼다. 한 낱말이 한 줄보다 길면 글자 단위로 자른다."""
        # 부르는 곳: paginate (대사), views/journal_view.py _diary (일지 글)
        # 돌려줌   : 줄 목록. font.getlength()로 실제 픽셀 폭을 재서 width를 넘지 않게 자른다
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
        """대사를 일지 한 쪽(6줄)씩 나눈다. [(말하는 사람, [줄들]), ...]"""
        # 부르는 곳: controller.py text_pages (Controller가 self.paginate로 빌려 가지고 있다)
        #            줄 바꿈은 폰트를 아는 Renderer만 할 수 있어서 이 함수를 빌려준다
        # 받는 것  : dialogue = [["말하는 사람", "대사"], ...]
        # 돌려줌   : [(말하는 사람, [6줄 이하]), ...]. 대사 하나가 길면 여러 쪽, 다른 사람 대사는 항상 새 쪽
        pages = []
        for speaker, text in dialogue:
            lines = self.wrap(text, TEXT_WIDTH)
            for start in range(0, len(lines), LINES_PER_PAGE):
                pages.append((speaker, lines[start:start + LINES_PER_PAGE]))
        return pages
