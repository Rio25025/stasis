"""PC 키보드와 Raspberry Pi 물리 버튼이 공통으로 쓰는 입력 처리기.

버튼은 물리적으로 누르는 순간 신호가 짧게 흔들릴 수 있다.
그 신호를 그대로 사용하면 한 번 눌렀는데 여러 번 선택될 수 있다.
"""


class Buttons:
    """입력 한 번을 확정하는 데 25ms 기다리고, 방향키만 길게 누르면 반복한다."""

    def __init__(self):
        # raw: 방금 읽은 버튼, stable: 떨림이 사라졌다고 인정한 버튼
        self.raw = set()
        self.stable = set()
        # changed_at: 마지막 신호 변화 시각 / repeat_at: 다음 반복 입력 시각
        self.changed_at = {}
        self.repeat_at = {}

    def update(self, pressed, now):
        """현재 눌린 버튼 집합과 시각을 받아 확정된 행동 목록을 반환한다."""
        events = []
        for key in ("up", "down", "left", "right", "confirm", "cancel"):
            down = key in pressed
            # 1. 실제 입력의 ON/OFF가 바뀐 시각을 기록한다.
            if down != (key in self.raw):
                if down:
                    self.raw.add(key)
                else:
                    self.raw.discard(key)
                self.changed_at[key] = now
            # 2. 25ms간 같은 신호가 유지되면 버튼이 눌린 것으로 인정한다.
            if down != (key in self.stable) and now - self.changed_at.get(key, now) >= 0.025:
                if down:
                    self.stable.add(key)
                    events.append(key)
                    self.repeat_at[key] = now + 0.35
                else:
                    self.stable.discard(key)
            # 3. 방향키만 0.35초 후부터 0.15초마다 반복한다. A/B는 반복되지 않는다.
            elif down and key in self.stable and key in ("up", "down", "left", "right") and now >= self.repeat_at[key]:
                events.append(key)
                self.repeat_at[key] = now + 0.15
        return events
