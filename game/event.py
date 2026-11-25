"""사건(!) 하나를 나타내는 클래스.

사건의 내용(장소, 사람, 장면, 선택지)은 story.json에 적혀 있다.
Event는 그 내용을 들고 있으면서, "지금 일어날 수 있나?", "고를 수 있는 선택지는?" 같은
사건에 대한 질문에 스스로 답한다.

    event = Event({"id": "signal", "title": "잡음 속의 신호", "room": "함교", "who": ["카이"], ...})
    event.can_happen(game)      # 오늘 일어날 수 있나
    event.choices(game)         # 지금 고를 수 있는 선택지
"""


class Event:
    """사건 하나. story.json의 사건 한 칸(사전)으로 만든다."""

    def __init__(self, data):
        self.id = data["id"]
        self.title = data["title"]                    # 선택지 화면 위에 뜨는 제목
        self.room = data["room"]                      # 사건이 일어나는 방
        self.who = data["who"]                        # 엮인 사람들 (모두 배에 있어야 일어난다)
        self.gather = data.get("gather", False)       # True면 엮인 사람들이 그 방에 모인다
        self.day = data.get("day", 1)                 # 이 날부터 일어날 수 있다
        self.affinity_min = data.get("affinity_min", {})   # {"도윤": 8}: 호감도가 이만큼 돼야 (개인 사건)
        self.requires = {"if": data.get("if", []), "unless": data.get("unless", [])}   # 기억 조건
        self.scene = data["scene"]                    # 선택지 전에 나오는 대사
        self.options = data["choices"]                # 선택지 전부 (조건 따지기 전)

    def involves(self, name):
        """그 사람이 이 사건에 엮였는가."""
        return name in self.who

    def can_happen(self, game):
        """오늘 일어날 수 있나: 아직 안 일어났고, 날짜가 됐고, 필요한 사람이 모두 배에 있고,
        개인 사건이면 호감도가 충분하고, 기억 조건("if"/"unless")이 맞아야 한다."""
        return (self.id not in game.done_events
                and game.day >= self.day
                and all(game.on_ship(name) for name in self.who)
                and all(game.find(name).affinity >= value for name, value in self.affinity_min.items())
                and game.memory.allows(self.requires))

    def choices(self, game):
        """지금 고를 수 있는 선택지. "needs"에 적힌 사람이 배에 없거나, 기억 조건이 안 맞으면 숨긴다.
        (예: "레아에게 맡긴다"는 레아가 깨어 있어야 나온다)"""
        return [choice for choice in self.options
                if all(game.on_ship(name) for name in choice.get("needs", []))
                and game.memory.allows(choice)]
