"""키보드와 파이 버튼이 같이 쓰는 입력 처리.

물리 버튼은 누르는 순간 신호가 짧게 떨린다(채터링). 그대로 쓰면 한 번 눌렀는데 여러 번 눌린 걸로 읽힌다.
그래서 신호가 25ms 동안 그대로일 때만 진짜 입력으로 인정한다. 방향키는 길게 누르면 반복한다.

    buttons = Buttons()
    buttons.update({"right"}, now)   # → ["right"] (확정됐을 때만), 계속 누르고 있으면 0.35초 뒤부터 반복
"""

BUTTONS = ["up", "down", "left", "right", "confirm", "cancel"]   # 동시에 눌러도 이 순서로 전달
DIRECTIONS = ["up", "down", "left", "right"]                     # 길게 누르면 반복하는 버튼
DEBOUNCE = 0.025       # 신호가 이만큼(초) 그대로여야 진짜 입력
FIRST_REPEAT = 0.35    # 길게 누를 때 첫 반복까지
REPEAT = 0.15          # 그다음 반복 간격


class Buttons:
    def __init__(self):
        self.raw = []          # 방금 읽은 버튼 (떨리는 중일 수도 있다)
        self.stable = []       # 떨림이 끝났다고 인정한 버튼
        self.changed_at = {}   # 버튼마다 신호가 마지막으로 바뀐 시각
        self.repeat_at = {}    # 버튼마다 다음 반복 입력 시각

    def update(self, pressed, now):
        """지금 눌린 버튼(pressed)과 시각(now, 초)을 받아 확정된 입력 목록을 돌려준다."""
        events = []
        for key in BUTTONS:
            down = key in pressed
            # 1. 신호가 바뀌었으면 바뀐 시각을 적는다.
            if down and key not in self.raw:
                self.raw.append(key)
                self.changed_at[key] = now
            elif not down and key in self.raw:
                self.raw.remove(key)
                self.changed_at[key] = now
            # 2. 바뀐 뒤 25ms가 지났고 아직 인정 안 한 변화면, 이제 인정한다.
            settled = now - self.changed_at.get(key, now) >= DEBOUNCE
            if down and key not in self.stable and settled:
                self.stable.append(key)
                events.append(key)                       # 눌렸다!
                self.repeat_at[key] = now + FIRST_REPEAT
            elif not down and key in self.stable and settled:
                self.stable.remove(key)                  # 뗐다
            # 3. 방향키만 길게 누르면 반복한다. A/B는 한 번 누르면 한 번만 (실수로 두 번 고르지 않게).
            elif down and key in self.stable and key in DIRECTIONS and now >= self.repeat_at[key]:
                events.append(key)
                self.repeat_at[key] = now + REPEAT
        return events
