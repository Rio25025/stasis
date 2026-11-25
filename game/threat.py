"""다가오는 위험 하나를 나타내는 클래스.

위험은 날짜에 따라 방에 흔적을 남기다가, 정해진 날 밤에 덮친다.
흔적은 그 일을 아는 사람(읽는 사람)이 배에 있어야 뜻을 알 수 있다.
덮칠 때의 결과는 위에서부터 차례로 조건을 보고, 처음 맞는 하나가 일어난다.

story.json의 "threats" 한 칸 예:
    {
      "id": "creature",
      "clues": [{"day": 2, "room": "창고", "text": "선반 아래 상자가 뜯겨 있다."}],
      "readers": {"잭": {"ready": "놈이 작진 않아…", "recovering": "눈이 아직 덜 돌아왔어…"}},
      "strike": 5,
      "outcomes": [
        {"if": ["해치_용접"], "lines": [...], "remember": ["침입_막음"]},
        {"ready": "잭", "lines": [...]},
        {"on_ship": "잭", "effects": {"food": -1}, "lines": [...]},
        {"effects": {"food": -4}, "lines": [...]}            ← 조건이 없으면 '그 밖의 경우'
      ]
    }
"""


class Threat:
    """다가오는 위험 하나. story.json의 위험 한 칸(사전)으로 만든다."""

    def __init__(self, data):
        self.id = data["id"]
        self.clues = data.get("clues", [])        # [{"day", "room", "text"}, ...]
        self.readers = data.get("readers", {})    # 흔적을 읽는 사람 → {"ready": 대사, "recovering": 대사}
        self.strike = data["strike"]              # 이 날 밤에 덮친다
        self.outcomes = data["outcomes"]          # 덮칠 때의 결과들 (위에서부터 차례로 조건 확인)

    @property
    def done_fact(self):
        """이 위험이 지나갔다는 기억의 이름."""
        return f"{self.id}_끝"

    def active(self, game):
        """아직 지나가지 않은 위험인가."""
        return not game.memory.knows(self.done_fact)

    def clues_in(self, game, room):
        """오늘 그 방에 보이는 흔적 글들. 날짜가 될수록 늘어난다."""
        if not self.active(game):
            return []
        return [clue["text"] for clue in self.clues if clue["room"] == room and game.day >= clue["day"]]

    def readings(self, game):
        """배에 있는 '읽는 사람'의 해석 대사. 후유증이 남았으면 덜 또렷하게 읽는다."""
        lines = []
        for name, words in self.readers.items():
            if game.on_ship(name):
                lines.append([name, words["ready"] if game.find(name).ready else words["recovering"]])
        return lines

    def outcome(self, game):
        """오늘 밤 덮칠 때 일어날 결과. 위에서부터 조건을 보고 처음 맞는 것."""
        for outcome in self.outcomes:
            if (game.memory.allows(outcome)
                    and ("ready" not in outcome or (game.on_ship(outcome["ready"]) and game.find(outcome["ready"]).ready))
                    and ("on_ship" not in outcome or game.on_ship(outcome["on_ship"]))):
                return outcome
        return {}
