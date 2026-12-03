"""사건(!) 하나. 내용(방, 사람, 장면, 선택지, 조건)은 story.json의 "events"에 적혀 있고,
Event는 "오늘 일어날 수 있나?", "지금 고를 수 있는 선택지는?"에 스스로 답한다.

    event = EVENTS["signal"]     # game.py가 story.json을 읽어 만들어 둔 사건
    event.can_happen(game)       # 오늘 일어날 수 있나
    event.choices(game)          # 지금 고를 수 있는 선택지
"""


class Event:
    def __init__(self, data):
        self.id = data["id"]
        self.title = data["title"]                      # 선택지 화면 위에 뜨는 제목
        self.room = data["room"]                        # 사건이 일어나는 방
        self.who = data["who"]                          # 엮인 사람 (모두 배에 있어야 일어난다)
        self.gather = data.get("gather", False)         # True면 엮인 사람들이 그날 그 방에 모인다
        self.day = data.get("day", 1)                   # 이 날부터 일어날 수 있다
        self.affinity_min = data.get("affinity_min", {})  # {"도윤": 7}: 호감도가 이만큼 돼야 (개인 사건)
        self.engine_min = data.get("engine_min", 0)     # 엔진이 이만큼 고쳐진 뒤에 (출발 직전 사건)
        self.requires = data                            # "if" / "unless" 기억 조건 (memory.py)
        self.scene = data["scene"]                      # 선택지 전에 나오는 대사
        self.options = data["choices"]                  # 선택지 전부 (조건 따지기 전)
        self.omen = data.get("omen", "")                # 그날 아침 일지 마지막 쪽의 전조

    def involves(self, name):
        return name in self.who

    def can_happen(self, game):
        """오늘 일어날 수 있나. 조건을 하나씩 확인하고, 하나라도 안 맞으면 바로 False."""
        if self.id in game.done_events:          # 같은 사건은 한 번만
            return False
        if game.day < self.day:
            return False
        if game.engine < self.engine_min:
            return False
        for name in self.who:                    # 엮인 사람이 모두 배에 있어야
            if not game.on_ship(name):
                return False
        for name in self.affinity_min:           # 개인 사건: 그 사람의 호감도
            if game.find(name).affinity < self.affinity_min[name]:
                return False
        return game.memory.allows(self.requires)

    def choices(self, game):
        """지금 고를 수 있는 선택지. "needs"에 적힌 사람이 배에 없거나 기억 조건이 안 맞으면 숨긴다.
        (예: "레아에게 맡긴다"는 레아가 깨어 있어야 보인다)"""
        available = []
        for choice in self.options:
            everyone_here = True
            for name in choice.get("needs", []):
                if not game.on_ship(name):
                    everyone_here = False
            if everyone_here and game.memory.allows(choice):
                available.append(choice)
        return available
