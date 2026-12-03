"""다가오는 위험 하나 (예: 정체불명의 생물).

날짜에 따라 방에 흔적(clues)을 남기다가, 정해진 날(strike) 밤에 덮친다.
흔적은 그 일을 아는 사람(readers: 잭, 소피아)이 배에 있어야 뜻을 알 수 있다.
덮칠 때의 결과(outcomes)는 위에서부터 조건을 보고, 처음 맞는 하나가 일어난다.

    {"if": ["해치_용접"], ...}   3일 차에 해치를 용접해 뒀으면
    {"if": ["경계_강화"], ...}   잭에게 경계 지시가 걸려 있으면
    {"ready": "잭", ...}         잭이 배에 있고 후유증도 없으면
    {"on_ship": "잭", ...}       잭이 배에 있기만 하면
    {...}                        (조건 없음) 그 밖의 경우
"""


class Threat:
    def __init__(self, data):
        self.id = data["id"]
        self.clues = data.get("clues", [])      # [{"day", "room", "text"}]
        self.readers = data.get("readers", {})  # 흔적을 읽는 사람 → {"ready": 말, "recovering": 말}
        self.strike = data["strike"]            # 이 날 밤에 덮친다
        self.outcomes = data["outcomes"]
        self.omens = data.get("omens", [])      # [{"day", "text"}]: 아침 일지의 전조

    def active(self, game):
        """아직 지나가지 않았나. 덮치고 나면 "{id}_끝"을 기억해서 흔적도 사라진다."""
        return not game.memory.knows(self.id + "_끝")

    def clues_in(self, game, room):
        """오늘 그 방에 보이는 흔적들. 날짜가 지날수록 늘어난다."""
        texts = []
        if not self.active(game):
            return texts
        for clue in self.clues:
            if clue["room"] == room and game.day >= clue["day"]:
                texts.append(clue["text"])
        return texts

    def readings(self, game):
        """배에 있는 '읽는 사람'의 해석. 후유증 중이면 흐릿하게 읽는다."""
        lines = []
        for name in self.readers:
            if game.on_ship(name):
                words = self.readers[name]
                if game.find(name).ready:
                    lines.append([name, words["ready"]])
                else:
                    lines.append([name, words["recovering"]])
        return lines

    def omen_for(self, game):
        """오늘 아침 일지에 쓸 전조 (없으면 "")."""
        if not self.active(game):
            return ""
        for omen in self.omens:
            if omen["day"] == game.day:
                return omen["text"]
        return ""

    def outcome(self, game):
        """오늘 밤의 결과: 위에서부터 보고 조건이 다 맞는 첫 번째."""
        for outcome in self.outcomes:
            if self._fits(game, outcome):
                return outcome
        return {}

    def _fits(self, game, outcome):
        if not game.memory.allows(outcome):
            return False
        if "ready" in outcome:
            name = outcome["ready"]
            if not game.on_ship(name) or not game.find(name).ready:
                return False
        if "on_ship" in outcome:
            if not game.on_ship(outcome["on_ship"]):
                return False
        return True
