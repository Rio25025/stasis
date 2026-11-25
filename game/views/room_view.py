"""방 화면: 방 7개를 둘러보는 화면과, 동면실에서 캡슐을 고르는 화면.

방 그림은 화면보다 넓다(가로 약 427). 긴 그림 위에 물건·캡슐·선원·이름표를 다 그린 뒤,
지금 보는 위치(look)만큼 240×240을 잘라 낸다.
"""

from functools import lru_cache

from PIL import Image, ImageDraw

from crew import HP_LOW
from game import ENGINE_GOAL, EVENTS, ROOMS
from style import ACCENT, BG, EMPTY, INK, LINE, PANEL, SHADE, SIZE, WARN

# 방마다 선원들이 모여 서는 자리(긴 그림에서 무리의 가운데 x). 가구와 겹치지 않고,
# 왼쪽 화면(x 0~240)이나 오른쪽 화면(x 187~427) 한쪽에 다 들어오는 곳으로 골랐다.
CREW_SPOT = {"함교": 305, "회의실": 330, "선실": 100, "동면실": 213,
             "창고": 305, "수리실": 330, "에어록": 110}
FLOOR = 203          # 방 그림에서 바닥선의 높이 (선원과 상자가 이 선 위에 선다)


class RoomView:
    def __init__(self, renderer):
        self.r = renderer

    @lru_cache(maxsize=48)
    def background(self, room, boxes, cells, parts, engine, clue):
        """긴 방 그림 위에 물자를 그린다. 같은 상태면 다시 만들지 않는다 (lru_cache).

        60 Seconds처럼 자원을 숫자 대신 방 안의 물건으로 보여 준다.
        boxes=식량 상자 수, cells=배터리 칸 수, parts=부품 더미 수, engine=엔진 진행.
        """
        r = self.r
        image = r.art[room].copy() if room in r.art else Image.new("RGB", (427, SIZE), PANEL)
        draw = ImageDraw.Draw(image)
        if room == "창고":
            # 식량 상자: 바닥에 5개까지 쌓고, 넘치면 선반 위에 올린다.
            for i in range(boxes):
                if i < 5:
                    r.stamp(image, "box", (14 + i * 28, FLOOR - 24))
                else:
                    r.stamp(image, "box", (110 + (i - 5) * 33, 52 - 24))
            if clue:
                r.stamp(image, "alert", (362, FLOOR - 14))   # 흔적이 있으면 화물 해치 옆 경고등
        elif room == "수리실":
            # 배터리: 8칸 중 몇 칸에 불이 들어왔는지로 전력을 보여 준다.
            draw.rectangle((14, 62, 44, 152), fill="#1a2430", outline="#5d6c78", width=2)
            for k in range(8):
                y = 142 - k * 11
                draw.rectangle((20, y, 38, y + 7), fill=ACCENT if k < cells else EMPTY)
            # 부품: 바닥에 쌓인 더미. 3개씩 한 층.
            for i in range(parts):
                r.stamp(image, "parts", (52 + (i % 3) * 20, FLOOR - 12 - (i // 3) * 9))
            # 엔진 패널 아래 12칸 불빛: 수리가 진행될수록 하나씩 켜진다.
            for k in range(ENGINE_GOAL):
                x = 319 + k * 7
                draw.rectangle((x, 141, x + 5, 146), fill=WARN if k < engine else EMPTY)
        return image

    def draw(self, game, index, look=0, selected=None, message=""):
        """방 화면 한 장. look은 방 안에서 보는 위치(0=왼쪽 끝, 1=오른쪽 끝, 0.5=가운데).
        selected가 있으면 동면실에서 그 번호의 캡슐을 고르는 중이다."""
        room = ROOMS[index]
        boxes = min(10, (game.food + 1) // 2)        # 식량 2마다 상자 1개
        cells = min(8, (game.power + 3) // 4)        # 전력 4마다 배터리 1칸
        parts = min(9, game.parts)
        # 캐시된 그림을 직접 고치면 다음에도 남으므로 반드시 copy()로 복사한다.
        strip = self.background(room, boxes, cells, parts, game.engine, bool(game.clues(room))).copy()
        if room == "동면실":
            self._capsules(strip, game, selected)
        self._crew(strip, game, room)

        # 긴 그림에서 지금 보는 부분만 잘라 낸다.
        left = round((strip.width - SIZE) * look)
        image = strip.crop((left, 0, left + SIZE, SIZE))
        if selected is not None:
            self._capsule_info(image, game, selected)
        else:
            self._bottom_band(image, game, index, look, message)
        return image

    # ------------------------------------------------------------ 긴 그림에 그리는 것
    def _capsules(self, strip, game, selected):
        """캡슐 8개: 위 4개, 아래 4개. 깨어 있으면 열린 캡슐, 죽었으면 깨진 캡슐."""
        r = self.r
        for number, person in enumerate(game.crew):
            x = 98 + (number % 4) * 58
            bottom = 95 + (number // 4) * 60
            sprite = "capsule_broken" if person.dead else "capsule_open" if person.awake else "capsule_closed"
            height = r.sprites[sprite].height if sprite in r.sprites else 0
            r.stamp(strip, sprite, (x, bottom - height))
            if number == selected:
                ImageDraw.Draw(strip).rectangle((x - 4, bottom - 40, x + 59, bottom + 4), outline=ACCENT, width=2)

    def _crew(self, strip, game, room):
        """이 방에 있는 선원을 세운다: 전신 그림 + 이름표 + 그 위에 이모티콘(호감도)과 하트(체력).
        사건이 있으면 엮인 사람 머리 위에 큰 '!'."""
        r = self.r
        occupants = game.people_in(room)
        width_sum = sum(r.crew_art[p.name].width if p.name in r.crew_art else 30 for p in occupants)
        group = width_sum + 12 * max(0, len(occupants) - 1)
        x = CREW_SPOT.get(room, strip.width // 2) - group // 2   # 방마다 정해 둔 자리에 모아 세운다
        draw = ImageDraw.Draw(strip, "RGBA")
        standing = {}                 # 이름 → 서 있는 가운데 x ('!' 위치에 쓴다)
        for person in occupants:
            art = r.crew_art.get(person.name)
            width, height = (art.width, art.height) if art else (30, 88)
            if art:
                strip.paste(art, (x, FLOOR - height), art)     # 발이 바닥선에 닿게
            label = r.small.getlength(person.name)
            center = x + width // 2
            standing[person.name] = center
            top = FLOOR - height - 17
            r.icon(strip, person.face, (center - 11, top - 12), 10)
            r.icon(strip, "금간하트" if person.hp <= HP_LOW else "하트", (center + 1, top - 12), 10)
            draw.rectangle((center - label / 2 - 3, top, center + label / 2 + 3, top + 14), fill=SHADE)
            r.text(draw, (center - label / 2, top + 1), person.name, WARN if person.recovery else INK, r.small)
            x += width + 12                                    # 다음 사람은 옆으로
        event_id = game.event_in(room)
        launch = room == "함교" and game.can_launch()      # 엔진을 다 고쳤다: 함교에 출발 '!'
        if event_id or launch:
            involved = [p for p in occupants if event_id and EVENTS[event_id].involves(p.name)]
            tallest = max([r.crew_art[p.name].height if p.name in r.crew_art else 88 for p in involved] or [88])
            xs = [standing[p.name] for p in involved] or [CREW_SPOT.get(room, strip.width // 2)]
            center = sum(xs) // len(xs)
            top = FLOOR - tallest - 56
            draw.ellipse((center - 11, top, center + 11, top + 22), fill=WARN, outline=BG, width=2)
            r.text(draw, (center - 3, top + 3), "!", BG, r.font)

    # ------------------------------------------------------------ 잘라 낸 화면 위에 그리는 것
    def _capsule_info(self, image, game, selected):
        """캡슐을 고르는 중: 아래 띠에 얼굴, 체력·호감도, A로 할 일(배터리 −4 깨우기 / 달 재우기 / 해골)."""
        r = self.r
        person = game.crew[selected]
        draw = ImageDraw.Draw(image, "RGBA")
        draw.rectangle((0, 192, 239, 239), fill=(10, 16, 24, 220))
        face = r.face(game, person.name, 40)
        if face:
            if not person.awake:                    # 잠든 사람·죽은 사람은 흐린 얼굴
                face = Image.blend(Image.new("RGBA", face.size, (16, 25, 35, 0)), face, 0.45)
            image.paste(face, (6, 196), face)
        if person.dead:
            r.icon(image, "해골", (56, 206), 24)
            return
        r.stats_bar(image, person, 50, 200)
        if person.awake:
            r.icon(image, "달", (196, 204), 24)
        else:
            r.icon(image, "배터리", (190, 204), 20)
            r.text(draw, (212, 208), "-4", WARN, r.small)

    def _bottom_band(self, image, game, index, look, message):
        """아래 띠: 방 점 7개(사건 남은 방은 노랑) + 사건을 다 풀었으면 달 + 보는 위치 막대."""
        r = self.r
        draw = ImageDraw.Draw(image, "RGBA")
        draw.rectangle((0, 222, 239, 239), fill=SHADE)
        if not game.open_events():
            r.icon(image, "달", (216, 223), 16)
        elif message:
            # 사건이 남았는데 B를 눌렀다: 노란 '!'를 띄워 노란 점(사건 방)을 보게 한다.
            draw.ellipse((6, 223, 21, 238), fill=WARN)
            r.text(draw, (11, 223), "!", BG, r.small)
        for number, name in enumerate(ROOMS):
            x = 78 + number * 12
            waiting = game.event_in(name) or (name == "함교" and game.can_launch())
            color = WARN if waiting else (INK if number == index else LINE)
            if number == index:
                draw.ellipse((x, 228, x + 7, 235), fill=color)
            else:
                draw.ellipse((x + 1, 229, x + 6, 234), outline=color, width=1)
        draw.rectangle((100, 217, 140, 218), fill=(255, 255, 255, 50))
        x = 100 + round(look * 24)
        draw.rectangle((x, 217, x + 16, 218), fill=(232, 239, 236, 200))
