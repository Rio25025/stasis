"""엔딩 하나를 나타내는 클래스.

엔딩은 '어떻게 끝났나'(when)와 조건으로 골라진다. story.json의 "endings"에 위에서부터
차례로 적어 두면, 그 끝나는 방식에 맞는 것 중 처음으로 조건이 맞는 엔딩이 골라진다.

    when: "launch" 엔진을 고쳐 출발 / "storm" 30일 폭풍 / "vote" 불신임 투표 / "dead" 전원 사망
    조건: "lost_max": 2        잃은 사람(죽음 + 탐사 중이라 남겨짐)이 2명 이하
          "lost_min": 3        잃은 사람이 3명 이상
          "affinity_min": 6    살아 있는 사람들의 평균 호감도가 6 이상
          "if" / "unless"      기억 조건 (memory.py)
"""


class Ending:
    """엔딩 하나. story.json의 엔딩 한 칸(사전)으로 만든다."""

    def __init__(self, data):
        self.id = data["id"]
        self.title = data["title"]                  # 엔딩 화면의 큰 제목
        self.when = data["when"]                    # 어떻게 끝났을 때의 엔딩인가
        self.lost_max = data.get("lost_max")        # 잃은 사람이 이 이하여야
        self.lost_min = data.get("lost_min")        # 잃은 사람이 이 이상이어야
        self.affinity_min = data.get("affinity_min")
        self.memory = {"if": data.get("if", []), "unless": data.get("unless", [])}
        self.scene = data.get("scene", [])          # 엔딩 장면 대사

    def matches(self, game, when):
        """이 끝나는 방식(when)과 지금 게임 상태에 맞는 엔딩인가."""
        lost = len(game.lost_crew())
        alive = [person for person in game.crew if not person.dead]
        average = sum(person.affinity for person in alive) / len(alive) if alive else 0
        return (self.when == when
                and (self.lost_max is None or lost <= self.lost_max)
                and (self.lost_min is None or lost >= self.lost_min)
                and (self.affinity_min is None or average >= self.affinity_min)
                and game.memory.allows(self.memory))
