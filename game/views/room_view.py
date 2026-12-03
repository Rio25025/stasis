"""방 화면 (동면실 캡슐 고르기 포함).

방 그림은 화면보다 넓다(가로 427). 그 위에 캡슐·선원을 그린 뒤 통째로 줄여서(약 0.56배)
화면 가운데에 놓는다. 그래서 방 하나가 한눈에 다 보인다.
이름표·아이콘·'!'·식량 상자·부품·배터리처럼 작은 것은 줄이면 안 보이므로, 줄인 다음 제 크기로 덧그린다.
동면실은 캡슐 8개가 가운데 240칸에 다 들어가서 줄이지 않고 잘라 쓴다 (캡슐이 크게 보인다).

화면 구성: 위 띠(자원) / 방 그림 / 아래 띠(방 점 7개). 캡슐을 고를 땐 아래 띠 대신 그 사람 정보.
"""

from PIL import Image, ImageDraw

from crew import HP_LOW
from game import ENGINE_GOAL, EVENTS, ROOMS, TERRAINS
from style import ACCENT, BG, EMPTY, INK, LINE, SHADE, SIZE, WARN

# 방마다 선원들이 모여 서는 자리 (방 그림에서 무리의 가운데 x). 가구와 안 겹치는 곳으로 골랐다.
CREW_SPOT = {"함교": 305, "회의실": 330, "선실": 100, "동면실": 213, "창고": 305, "수리실": 270, "에어록": 110}
FLOOR = 203            # 방 그림의 바닥선
CREW_GAP = 34          # 선원 사이 간격 (방 그림 기준)
CREW_SIZE = (30, 88)   # 전신 그림이 없을 때 쓰는 크기
ROOM_TOP = 40          # 줄인 방 그림을 놓는 높이
STRIP_WIDTH = 427      # 방 그림의 가로
CROP_LEFT = 93         # 동면실: 줄이지 않고 이 x부터 240칸만 잘라 보여 준다
LIGHTS = 12            # 엔진 진행 불빛 칸 수


class RoomView:
    def __init__(self, renderer):
        self.renderer = renderer

    def draw(self, game, index, selected=None, message=""):
        """방 화면 한 장. selected: 동면실에서 고르고 있는 캡슐 번호 (없으면 None)."""
        renderer = self.renderer
        room = ROOMS[index]
        # 원본 그림을 직접 고치면 다음에도 남으므로 반드시 copy()로 복사해서 그린다.
        if renderer.art.get(room) is not None:
            strip = renderer.art[room].copy()
        else:
            strip = Image.new("RGB", (STRIP_WIDTH, SIZE), BG)
        if room == "동면실":
            self._capsules(strip, game)
        spots = self._crew(strip, game, room)

        # 방 그림 → 화면. 동면실은 잘라 내고, 나머지는 화면 폭에 맞게 줄인다.
        if room == "동면실":
            image = strip.crop((CROP_LEFT, 0, CROP_LEFT + SIZE, SIZE))
        else:
            scale = SIZE / strip.width
            small = strip.resize((SIZE, round(strip.height * scale)), Image.LANCZOS)
            image = Image.new("RGB", (SIZE, SIZE), BG)
            image.paste(small, (0, ROOM_TOP))

        floor = self.to_screen(room, 0, FLOOR)[1]    # 화면에서 바닥선 높이 (상자·부품이 이 위에 놓인다)
        if room == "창고":
            boxes = (game.food + 1) // 2              # 식량 2마다 상자 1개 (10개까지)
            if boxes > 10:
                boxes = 10
            for number in range(boxes):
                row = number // 5
                column = number % 5
                renderer.stamp(image, "box", (6 + column * 28, floor - 24 - row * 24))
        if room == "수리실":
            self._workshop(image, game, floor)
        draw = ImageDraw.Draw(image, "RGBA")
        for person in game.people_in(room):
            center, height = spots[person.name]
            self._label(image, draw, person, self.to_screen(room, center, FLOOR - height))
        self._alert(draw, game, room, spots)
        self._top_band(image, draw, game)
        if selected is None:
            self._bottom_band(image, draw, game, index, message)
        else:
            self._capsule_info(image, draw, game, selected)
        return image

    @staticmethod
    def to_screen(room, x, y):
        """방 그림 좌표 → 화면 좌표. 줄인 방은 0.56배 + 위로 40칸, 동면실은 왼쪽 93칸만 빼면 된다."""
        if room == "동면실":
            return x - CROP_LEFT, y
        scale = SIZE / STRIP_WIDTH
        return round(x * scale), ROOM_TOP + round(y * scale)

    def _capsules(self, strip, game):
        """캡슐 8개 (위 4, 아래 4): 깨어 있으면 열린 캡슐, 죽었으면 깨진 캡슐, 아니면 닫힌 캡슐."""
        for number, person in enumerate(game.crew):
            x = 98 + (number % 4) * 58
            bottom = 95 + (number // 4) * 60
            if person.dead:
                key = "capsule_broken"
            elif person.awake:
                key = "capsule_open"
            else:
                key = "capsule_closed"
            height = 0
            if key in self.renderer.sprites:
                height = self.renderer.sprites[key].height
            self.renderer.stamp(strip, key, (x, bottom - height))

    def _crew(self, strip, game, room):
        """방에 정해 둔 자리를 가운데로 모여 선다. {이름: (가운데 x, 키)}를 돌려준다 (이름표·'!' 그릴 때 쓴다)."""
        people = game.people_in(room)
        sizes = []
        for person in people:
            art = self.renderer.crew_art.get(person.name)
            if art is not None:
                sizes.append(art.size)
            else:
                sizes.append(CREW_SIZE)
        width = CREW_GAP * (len(people) - 1)          # 무리 전체의 폭
        if width < 0:
            width = 0
        for w, h in sizes:
            width = width + w
        x = CREW_SPOT[room] - width // 2
        if x > strip.width - 8 - width:               # 무리가 방 밖으로 안 나가게
            x = strip.width - 8 - width
        if x < 8:
            x = 8
        spots = {}
        for number, person in enumerate(people):
            w, h = sizes[number]
            art = self.renderer.crew_art.get(person.name)
            if art is not None:
                strip.paste(art, (x, FLOOR - h), art)
            spots[person.name] = (x + w // 2, h)
            x = x + w + CREW_GAP
        return spots

    def _workshop(self, image, game, floor):
        """수리실: 배터리 칸(전력), 부품 더미, 엔진 아래 불빛(수리 진행)."""
        draw = ImageDraw.Draw(image)
        draw.rectangle((4, 52, 30, 144), fill="#1a2430", outline="#5d6c78", width=2)
        cells = (game.power + 3) // 4                 # 전력 4마다 배터리 1칸
        for cell in range(8):
            if cell < cells:
                color = ACCENT
            else:
                color = EMPTY
            draw.rectangle((9, 132 - cell * 11, 25, 139 - cell * 11), fill=color)
        parts = game.parts
        if parts > 9:
            parts = 9
        for number in range(parts):
            row = number // 3
            column = number % 3
            self.renderer.stamp(image, "parts", (36 + column * 24, floor - 12 - row * 9))
        lit = game.engine * LIGHTS // ENGINE_GOAL     # 엔진 목표를 12칸에 나눠 고친 만큼 노랗게
        for cell in range(LIGHTS):
            row = cell // (LIGHTS // 2)
            column = cell % (LIGHTS // 2)
            x = 181 + column * 8
            y = 136 + row * 8
            if cell < lit:
                color = WARN
            else:
                color = EMPTY
            draw.rectangle((x, y, x + 5, y + 5), fill=color)

    def _label(self, image, draw, person, head):
        """머리 위: 얼굴(호감도)·하트(체력) 아이콘과 이름표. 후유증 중이면 이름이 노랗다."""
        renderer = self.renderer
        x = head[0]
        y = head[1] - 16
        width = renderer.small.getlength(person.name)
        renderer.icon(image, person.face, (x - 11, y - 12), 10)
        if person.hp <= HP_LOW:
            renderer.icon(image, "금간하트", (x + 1, y - 12), 10)
        else:
            renderer.icon(image, "하트", (x + 1, y - 12), 10)
        draw.rectangle((x - width / 2 - 3, y, x + width / 2 + 3, y + 14), fill=SHADE)
        if person.recovery > 0:
            renderer.text(draw, (x - width / 2, y + 1), person.name, WARN, renderer.small)
        else:
            renderer.text(draw, (x - width / 2, y + 1), person.name, INK, renderer.small)

    def _alert(self, draw, game, room, spots):
        """사건이 있거나 출발할 수 있으면 노란 '!'. 사건에 엮인 사람들 머리 위에."""
        event_id = game.event_in(room)
        can_launch_here = room == "함교" and game.can_launch()
        if event_id is None and not can_launch_here:
            return
        centers = []
        tallest = 0
        for name in spots:
            if event_id is not None and EVENTS[event_id].involves(name):
                centers.append(spots[name][0])
                if spots[name][1] > tallest:
                    tallest = spots[name][1]
        if len(centers) > 0:
            center = sum(centers) // len(centers)      # 엮인 사람들의 가운데
        else:
            center = CREW_SPOT[room]
            tallest = CREW_SIZE[1]
        x, head = self.to_screen(room, center, FLOOR - tallest)    # (화면 x, 화면 y) 두 값을 나눠 받는다
        top = head - 54
        if top < 2:
            top = 2
        draw.ellipse((x - 11, top, x + 11, top + 22), fill=WARN, outline=BG, width=2)
        self.renderer.text(draw, (x - 3, top + 3), "!", BG)

    def _top_band(self, image, draw, game):
        """위 띠: 식량·전력·부품, 엔진 불빛, 탐사 중이면 배낭 + 지형 + 남은 날."""
        renderer = self.renderer
        draw.rectangle((0, 0, 239, 23), fill=SHADE)
        x = 4
        for icon, amount in [("통조림", game.food), ("배터리", game.power), ("부품", game.parts)]:
            renderer.icon(image, icon, (x, 4), 16)
            renderer.text(draw, (x + 18, 5), amount, INK, renderer.small)
            x = x + 28 + round(renderer.small.getlength(str(amount)))
        renderer.icon(image, "엔진", (x, 4), 16)
        lit = game.engine * LIGHTS // ENGINE_GOAL
        for cell in range(LIGHTS):
            if cell < lit:
                color = WARN
            else:
                color = EMPTY
            draw.rectangle((x + 19 + cell * 4, 8, x + 21 + cell * 4, 15), fill=color)
        if game.trip is not None:
            days = str(game.trip.days_left)
            right = 235 - round(renderer.small.getlength(days))
            renderer.text(draw, (right, 5), days, INK, renderer.small)
            renderer.icon(image, TERRAINS[game.trip.land].icon, (right - 18, 4), 16)
            renderer.icon(image, "배낭", (right - 36, 4), 16)

    def _bottom_band(self, image, draw, game, index, message):
        """아래 띠: 방 점 7개(사건이 남은 방은 노랑). 다 풀었으면 달, B를 눌렀는데 남았으면 '!'."""
        draw.rectangle((0, 222, 239, 239), fill=SHADE)
        if len(game.open_events()) == 0:
            self.renderer.icon(image, "달", (216, 223), 16)
        elif message != "":
            draw.ellipse((6, 223, 21, 238), fill=WARN)
            self.renderer.text(draw, (11, 223), "!", BG, self.renderer.small)
        for number, name in enumerate(ROOMS):
            x = 78 + number * 12
            waiting = game.event_in(name) is not None or (name == "함교" and game.can_launch())
            if waiting:
                color = WARN
            elif number == index:
                color = INK
            else:
                color = LINE
            if number == index:
                draw.ellipse((x, 228, x + 7, 235), fill=color)      # 지금 방: 꽉 찬 점
            else:
                draw.ellipse((x + 1, 229, x + 6, 234), outline=color)

    def _capsule_info(self, image, draw, game, selected):
        """고르는 캡슐에 테두리, 아래 띠에 얼굴·체력·호감도와 A로 할 일 (깨우기 −4 / 재우기)."""
        renderer = self.renderer
        person = game.crew[selected]
        x = 98 + (selected % 4) * 58
        bottom = 95 + (selected // 4) * 60
        left, top = self.to_screen("동면실", x - 4, bottom - 40)
        right, low = self.to_screen("동면실", x + 59, bottom + 4)
        draw.rectangle((left, top, right, low), outline=ACCENT, width=2)
        draw.rectangle((0, 192, 239, 239), fill=(10, 16, 24, 220))
        face = renderer.face(game, person.name, 40)
        if face is not None:
            if not person.awake:                     # 잠든 사람·죽은 사람은 흐린 얼굴
                see_through = Image.new("RGBA", face.size, (16, 25, 35, 0))
                face = Image.blend(see_through, face, 0.45)
            image.paste(face, (6, 196), face)
        if person.dead:
            renderer.icon(image, "해골", (56, 206), 24)
            return
        renderer.stats_bar(image, person, 50, 200)
        if person.awake:
            renderer.icon(image, "달", (196, 204), 24)
        else:
            renderer.icon(image, "배터리", (190, 204), 20)
            renderer.text(draw, (212, 208), "-4", WARN, renderer.small)
