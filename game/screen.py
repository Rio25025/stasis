"""STASIS/30의 화면을 240×240 이미지로 만드는 Renderer.

핵심 개념:
    1. 화면은 Pillow의 Image 객체 한 장이다.
    2. draw()는 게임 상태(app)를 보고 지금 화면(app.screen)에 맞는 화면 클래스에게 그리게 한다.
    3. PC는 이 이미지를 창에 표시하고, 라즈베리파이는 같은 이미지를 LCD로 보낸다.

Renderer가 하는 일은 세 가지뿐이다.
    - 그림과 글꼴을 시작할 때 한 번 불러 둔다.
    - 여러 화면이 같이 쓰는 도구를 준다 (글자, 아이콘, 얼굴, 줄바꿈, 체력·호감도 줄 …).
    - 화면 종류에 맞는 화면 클래스(views/)를 골라 그리게 한다.
화면 하나하나의 모양은 views/ 폴더의 파일을 고친다.
"""

from PIL import Image, ImageDraw, ImageFont

from crew import AFFINITY_MAX, HOME, HP_MAX
from game import ROOMS, STORY
from style import ACCENT, ASSET_DIR, BAD, BG, EMPTY, GOOD, INK, MUTED, PANEL, SIZE, WARN, find_font
from views.dialogue_view import DialogueView
from views.ending_view import EndingView
from views.evening_view import EveningView
from views.report_view import ReportView
from views.room_view import RoomView
from views.talk_view import TalkView
from views.title_view import TitleView

# 호감도 이모티콘 → 대화 초상화 표정
AFFINITY_FACE = {"찡그림": "화남", "무표정": "기본", "웃음": "기쁨"}
# 높이만 정한 스프라이트 (가로는 원본 비율대로)
SPRITES = (
    ("capsule_closed", "캡슐_닫힘.png", 22),
    ("capsule_open", "캡슐_열림.png", 34),
    ("capsule_broken", "캡슐_파손.png", 22),
    ("box", "상자.png", 24),
    ("parts", "부품.png", 12),
    ("alert", "경보.png", 14),
)


class Renderer:
    """게임 상태를 읽어서 화면 이미지를 만드는 담당자 (게임 상태는 바꾸지 않는다)."""

    def __init__(self):
        path = find_font()
        self.font = ImageFont.truetype(path, 13)
        self.small = ImageFont.truetype(path, 11)
        self.large = ImageFont.truetype(path, 25)
        self._load_art()
        # 화면 하나 = 클래스 하나. 각 화면은 이 Renderer의 그림과 도구를 빌려 쓴다.
        self.title = TitleView(self)
        self.rooms = RoomView(self)
        self.dialogues = DialogueView(self)
        self.evenings = EveningView(self)
        self.reports = ReportView(self)
        self.endings = EndingView(self)
        self.talks = TalkView(self)

    # ------------------------------------------------------------ 그림 불러오기 (시작할 때 한 번)
    def _load_art(self):
        # 방 그림 (높이 240, 가로 약 427의 긴 그림)
        self.art = {}
        for room in ROOMS:
            path = ASSET_DIR / "rooms" / f"{room}.png"
            if path.is_file():
                self.art[room] = Image.open(path).convert("RGB")
        # 타이틀 배경은 함교 그림의 가운데 240×240. 창밖 행성이 보인다.
        bridge = self.art.get("함교")
        self.title_art = None
        if bridge is not None:
            left = (bridge.width - SIZE) // 2
            self.title_art = bridge.crop((left, 0, left + SIZE, SIZE))
        # 캡슐, 상자, 부품, 경고등
        self.sprites = {}
        for key, filename, height in SPRITES:
            path = ASSET_DIR / "sprites" / filename
            if path.is_file():
                image = Image.open(path).convert("RGBA")
                width = round(image.width * height / image.height)
                self.sprites[key] = image.resize((width, height), Image.Resampling.LANCZOS)
        # 선원 전신 그림 (키 약 88px)
        self.crew_art = {}
        for person in STORY["crew"]:
            path = ASSET_DIR / "crew" / f"{person['name']}.png"
            if path.is_file():
                self.crew_art[person["name"]] = Image.open(path).convert("RGBA")
        # 글자 대신 쓰는 아이콘 (24×24). 흐린 버전은 '꺼짐'을 나타낸다.
        self.icons, self.dim_icons = {}, {}
        for path in sorted((ASSET_DIR / "icons").glob("*.png")):
            icon = Image.open(path).convert("RGBA")
            self.icons[path.stem] = icon
            faded = icon.copy()
            faded.putalpha(faded.getchannel("A").point(lambda value: value * 30 // 100))
            self.dim_icons[path.stem] = faded
        # 인물 초상화(64×64)를 두 배로 키워 둔다: (이름, 표정) → 그림. 노아는 NOA_기본.png
        self.portraits = {}
        for name in [person["name"] for person in STORY["crew"]] + ["노아"]:
            stem = "NOA" if name == "노아" else name
            for face in ("기본", "기쁨", "슬픔", "화남"):
                path = ASSET_DIR / "portraits" / f"{stem}_{face}.png"
                if path.is_file():
                    image = Image.open(path).convert("RGBA")
                    self.portraits[(name, face)] = image.resize((128, 128), Image.Resampling.NEAREST)

    # ------------------------------------------------------------ 화면 고르기
    def draw(self, app):
        """현재 화면 종류(app.screen)에 맞는 240x240 이미지를 한 장 반환한다."""
        game = app.game
        screen = app.screen
        if screen == "room":
            return self.rooms.draw(game, app.room_index, app.look, message=app.message)
        if screen == "pods":
            return self.rooms.draw(game, ROOMS.index("동면실"), 0.5, selected=app.cursor)
        if screen == "dialogue":
            return self.dialogues.draw_dialogue(app)
        if screen == "choice":
            return self.dialogues.draw_choice(app)
        if screen == "confirm":
            return self.dialogues.draw_confirm(app)
        if screen == "launch":
            return self.dialogues.draw_confirm(app, icon="엔진")
        if screen in ("talk", "orders"):
            return self.talks.draw(app, screen)
        # 아래 화면들은 빈 바탕 한 장에서 시작한다.
        image = Image.new("RGB", (SIZE, SIZE), BG)
        if screen == "title":
            self.title.draw_title(image, app)
        elif screen == "evening":
            self.evenings.draw(image, app)
        elif screen == "report":
            self.reports.draw(image, app)
        else:   # "end"
            self.endings.draw(image, app)
        return image

    def room(self, game, index, look=0, selected=None, message=""):
        """방 화면 한 장 (RoomView에게 맡긴다). 다른 화면의 배경이나 테스트에서 쓴다."""
        return self.rooms.draw(game, index, look, selected, message)

    # ------------------------------------------------------------ 여러 화면이 같이 쓰는 도구
    def text(self, draw, xy, value, color=INK, font=None):
        """화면 글자는 모두 이 함수로 그린다."""
        draw.text(xy, str(value), font=font or self.font, fill=color)

    def icon(self, image, name, xy, size=24, dim=False):
        """아이콘을 붙인다. size가 24가 아니면 줄이거나 키운다. dim이면 흐리게."""
        icon = (self.dim_icons if dim else self.icons).get(name)
        if icon is None:
            return
        if size != icon.width:
            icon = icon.resize((size, size), Image.Resampling.NEAREST)
        image.paste(icon, xy, icon)

    def stamp(self, image, key, xy):
        """투명한 PNG 스프라이트를 지정한 위치에 붙인다."""
        sprite = self.sprites.get(key)
        if sprite is not None:
            image.paste(sprite, xy, sprite)  # 세 번째 인수는 투명도(마스크)

    def portrait(self, game, speaker):
        """말하는 사람의 초상화. 선원이면 호감도에 맞는 표정을 고른다."""
        face = AFFINITY_FACE[game.find(speaker).face] if speaker in HOME else "기본"
        return self.portraits.get((speaker, face)) or self.portraits.get((speaker, "기본"))

    def face(self, game, name, size):
        """작은 얼굴: 호감도에 맞는 초상화를 size×size로."""
        portrait = self.portrait(game, name)
        return portrait.resize((size, size), Image.Resampling.NEAREST) if portrait else None

    def stats_bar(self, image, person, x, y):
        """체력(하트 5개)과 호감도(이모티콘 + 10칸 게이지)를 한 줄로. 대화와 동면실에서 쓴다."""
        draw = ImageDraw.Draw(image)
        draw.rectangle((x, y, x + 132, y + 20), fill=BG)
        for heart in range(HP_MAX):
            self.icon(image, "하트", (x + 4 + heart * 13, y + 4), 12, dim=person.hp <= heart)
        self.icon(image, person.face, (x + 74, y + 3), 14)
        for step in range(AFFINITY_MAX):
            color = BAD if step < 3 else WARN if step < 6 else GOOD
            draw.rectangle((x + 92 + step * 4, y + 6, x + 94 + step * 4, y + 15),
                           fill=color if step < person.affinity else EMPTY)

    def row(self, draw, y, label, selected):
        """메뉴의 한 줄. 선택 중인 항목에는 어두운 강조 배경을 그린다."""
        if selected:
            draw.rectangle((8, y - 2, 232, y + 20), fill=PANEL)
        self.text(draw, (13, y), ("> " if selected else "  ") + label, ACCENT if selected else INK)

    def footer(self, draw, message):
        """맨 아래 두 줄에 짧은 안내."""
        draw.rectangle((0, 207, 239, 239), fill=BG)
        for index, line in enumerate(self.wrap(message, 220, self.small)[:2]):
            self.text(draw, (10, 209 + index * 13), line, MUTED, self.small)

    def wrap(self, text, width=212, font=None):
        """240px 폭을 넘는 문장을 한 글자씩 줄바꿈한다."""
        font = font or self.font
        lines = []
        for paragraph in text.split("\n"):
            current = ""
            for letter in paragraph:
                if current and font.getlength(current + letter) > width:
                    lines.append(current.rstrip())
                    current = ""
                if not current and letter == " " and lines:
                    continue                    # 줄 맨 앞의 빈칸은 버린다
                current += letter
            lines.append(current.rstrip())
        return lines

    def paginate(self, dialogue):
        """긴 대사를 대화 상자 한 칸(4줄)씩 쪼갠다. 확인 버튼으로 다음 페이지로 간다."""
        pages = []
        for speaker, text in dialogue:
            lines = self.wrap(text, 218)
            for offset in range(0, len(lines), 4):
                pages.append((speaker, lines[offset:offset + 4]))
        return pages

    # ------------------------------------------------------------ 방을 옮길 때의 움직임
    def moving_frames(self, app, old_room, old_look, previous, steps):
        """방 화면에서 움직였을 때 사이 그림들을 만든다. 움직이지 않았으면 빈 목록.
        - 같은 방 안에서 보는 위치만 바뀌면: 옆으로 천천히 둘러보는 그림
        - 옆 방으로 넘어가면: 두 화면을 나란히 붙여 미는 그림"""
        if app.screen != "room":
            return []
        if old_room != app.room_index:
            following = self.draw(app)
            return [self.slide(previous, following, app.step, step / steps) for step in range(1, steps + 1)]
        if old_look != app.look:
            return [self.room(app.game, app.room_index, old_look + (app.look - old_look) * step / steps)
                    for step in range(1, steps + 1)]
        return []

    @staticmethod
    def slide(previous, following, direction, progress):
        """방 전환: 옛 화면과 새 화면을 나란히 붙여 옆으로 미는 간단한 애니메이션."""
        frame = Image.new("RGB", (SIZE, SIZE), BG)
        offset = round(SIZE * progress)
        frame.paste(previous, (-direction * offset, 0))
        frame.paste(following, (direction * (SIZE - offset), 0))
        return frame
