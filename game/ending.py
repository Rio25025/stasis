"""엔딩 하나. '어떻게 끝났나'(when)와 조건으로 골라진다.

    when: "last_day" 마지막 날(14일)까지 버텼다 / "dead" 전원 사망
    조건: "lost_max": 0        잃은 사람이 0명 이하
          "affinity_max": 3    살아남은 사람들의 평균 호감도가 3 이하 (선장을 못 믿는다)
          "if" / "unless"      기억 조건 (예: 2일 차에 신호에 응답했나)

story.json의 "endings"에 위에서부터 적힌 순서로 보고, 처음으로 맞는 엔딩이 골라진다.
"""


class Ending:
    # 만드는 곳: game.py 맨 위  ENDINGS.append(Ending(data))  (story.json 순서 그대로)
    # 묻는 곳  : game.py choose_ending → matches
    def __init__(self, data):
        self.id = data["id"]
        self.title = data["title"]                  # 엔딩 화면의 큰 제목
        self.when = data["when"]
        self.lost_max = data.get("lost_max")        # 없으면 None = 조건 없음
        self.affinity_max = data.get("affinity_max")
        self.memory = data                          # "if" / "unless"
        self.scene = data.get("scene", [])          # 엔딩 장면 대사

    def matches(self, game, when):
        # 부르는 곳: game.py choose_ending (엔딩 목록을 위에서부터 하나씩)
        # 받는 것  : game = 지금 게임, when = "last_day"(14일 버팀) 또는 "dead"(전멸)
        # 돌려줌   : 조건이 다 맞으면 True → 그 엔딩으로 결정
        if self.when != when:
            return False
        if self.lost_max is not None and len(game.dead_crew()) > self.lost_max:
            return False
        if self.affinity_max is not None and game.average_affinity() > self.affinity_max:
            return False
        return game.memory.allows(self.memory)
