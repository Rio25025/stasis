"""엔딩 하나. '어떻게 끝났나'(when)와 조건으로 골라진다.

    when: "launch" 엔진을 고쳐 출발 / "storm" 30일 폭풍 / "dead" 전원 사망
    조건: "lost_max": 2      잃은 사람(죽음 + 탐사 중이라 남겨짐)이 2명 이하
          "if" / "unless"    기억 조건 (memory.py)

story.json의 "endings"에 위에서부터 적힌 순서로 보고, 처음으로 맞는 엔딩이 골라진다.
그래서 조건이 까다로운 엔딩(전원 탈출)을 위에, 조건 없는 엔딩을 맨 아래에 둔다.
"""


class Ending:
    def __init__(self, data):
        self.id = data["id"]
        self.title = data["title"]              # 엔딩 화면의 큰 제목
        self.when = data["when"]
        self.lost_max = data.get("lost_max")    # 없으면 None = 조건 없음
        self.memory = data                      # "if" / "unless"
        self.scene = data.get("scene", [])      # 엔딩 장면 대사

    def matches(self, game, when):
        if self.when != when:
            return False
        if self.lost_max is not None and len(game.lost_crew()) > self.lost_max:
            return False
        return game.memory.allows(self.memory)
