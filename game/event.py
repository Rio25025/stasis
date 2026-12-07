"""사건 하나. 내용(사람, 장면, 선택지, 조건)은 story.json의 "events"에 적혀 있고,
Event는 "오늘 일어날 수 있나?", "지금 고를 수 있는 선택지는?"에 스스로 답한다.

    {"id": "lair", "title": "놈의 굴", "who": ["잭"], "day": 16,
     "if": ["…"], "unless": ["…"],          ← 기억 조건 (이전 선택에 따라 열리거나 막힌다)
     "affinity_min": {"도윤": 7},            ← 호감도 조건 (그 사람을 많이 믿게 했을 때만)
     "scene": [["잭", "대사"], ...],
     "choices": [{"text": "…", "needs": ["소피아"], "effects": {"food": -1},
                  "hp": {"잭": -1}, "affinity": {"잭": 1}, "remember": ["굴_발견"], "result": [...]}]}

    선택지와 장비: "needs_item": ["공구"]    ← 그 장비를 가지고 있어야 보인다
                   "uses_item": ["조명탄"]   ← 고르면 그 장비를 쓴다 (없어진다)
                   "gives_item": ["붕대"]    ← 고르면 그 장비를 얻는다

    호감도에 따라 달라지는 사건: 그 사람의 표정(웃음 7~ / 무표정 / 찡그림 ~3)이 갈림길이다.
        "mood": "카이"                       ← 이 사람의 표정을 본다
        "scene_smile": [...], "scene_frown": [...]     ← 표정에 따라 다른 장면 (없으면 "scene")
        선택지 안 "result_smile", "result_frown"        ← 표정에 따라 다른 결과 대사 (없으면 "result")
        선택지 안 "affinity_min": {"도윤": 7}           ← 그만큼 믿어야 보이는 선택지
        선택지 안 "affinity_max": {"잭": 3}             ← 그만큼 미움받을 때만 보이는 선택지
"""


class Event:
    # 만드는 곳: game.py 맨 위  EVENTS[id] = Event(data)  (story.json 사건 38개, 시작할 때 한 번)
    # 묻는 곳  : game.py pick_events(can_happen), choices, resolve(result_for) / controller.py event_pages(scene_for)
    def __init__(self, data):
        self.id = data["id"]
        self.title = data["title"]                      # 선택지 위에 뜨는 제목
        self.who = data["who"]                          # 엮인 사람 (모두 살아 있어야 일어난다)
        self.day = data.get("day", 1)                   # 이 날부터 일어날 수 있다
        self.affinity_min = data.get("affinity_min", {})
        self.requires = data                            # "if" / "unless" 기억 조건 (memory.py)
        self.scene = data["scene"]                      # 선택지 전에 나오는 대사
        self.options = data["choices"]                  # 선택지 전부 (조건 따지기 전)
        self.mood = data.get("mood")                    # 이 사람의 표정에 따라 장면·결과가 달라진다 (없으면 None)
        self.data = data                                # 표정별 장면을 찾을 때 쓴다

    def can_happen(self, game):
        """오늘 일어날 수 있나. 조건을 하나씩 확인하고, 하나라도 안 맞으면 바로 False."""
        # 부르는 곳: game.py pick_events (매일, 사건마다)
        # 받는 것  : game = 지금 게임 상태
        # 돌려줌   : True면 오늘 후보에 들어간다
        if self.id in game.done_events:          # 같은 사건은 한 번만
            return False
        if game.day < self.day:
            return False
        for name in self.who:                    # 엮인 사람이 모두 살아 있어야
            if game.find(name).dead:
                return False
        for name in self.affinity_min:           # 그 사람의 호감도가 충분해야
            if game.find(name).affinity < self.affinity_min[name]:
                return False
        return game.memory.allows(self.requires)

    def choices(self, game):
        """지금 고를 수 있는 선택지. "needs"에 적힌 사람이 죽었거나, "needs_item"의 장비가 없거나,
        기억 조건이 안 맞으면 숨긴다."""
        # 부르는 곳: game.py choices ← controller.py _journal(고를 때), views/journal_view.py _choice(그릴 때)
        # 돌려줌   : 보여 줄 선택지 사전 목록. 고른 줄 번호는 이 목록 기준이다
        available = []
        for choice in self.options:
            possible = True
            for name in choice.get("needs", []):
                if game.find(name).dead:
                    possible = False
            for item in choice.get("needs_item", []):
                if game.items[item] == 0:
                    possible = False
            for name in choice.get("affinity_min", {}):         # 그만큼 믿어야 보인다
                if game.find(name).affinity < choice["affinity_min"][name]:
                    possible = False
            for name in choice.get("affinity_max", {}):         # 그만큼 미움받을 때만 보인다
                if game.find(name).affinity > choice["affinity_max"][name]:
                    possible = False
            if possible and game.memory.allows(choice):
                available.append(choice)
        return available

    def face(self, game):
        """이 사건이 보는 사람의 표정. "mood"가 없거나 그 사람이 죽었으면 "무표정"."""
        # 부르는 곳: scene_for, result_for
        # 묻는 곳  : crew.py Crew.face (호감도 7 이상 웃음 / 4~6 무표정 / 3 이하 찡그림)
        if self.mood is None:
            return "무표정"
        person = game.find(self.mood)
        if person.dead:
            return "무표정"
        return person.face

    def scene_for(self, game):
        """오늘 보여 줄 장면. 웃음이면 "scene_smile", 찡그림이면 "scene_frown" (적혀 있을 때만)."""
        # 부르는 곳: controller.py event_pages
        # 돌려줌   : 장면 대사 목록 → controller가 text_pages로 쪽을 만든다
        face = self.face(game)
        if face == "웃음" and "scene_smile" in self.data:
            return self.data["scene_smile"]
        if face == "찡그림" and "scene_frown" in self.data:
            return self.data["scene_frown"]
        return self.scene

    def result_for(self, game, choice):
        """고른 선택지의 결과 대사. 장면과 같은 규칙으로 표정에 따라 고른다."""
        # 부르는 곳: game.py resolve (효과를 적용하기 전에)
        # 돌려줌   : 결과 대사 목록 → resolve가 controller.py _journal로 돌려준다
        face = self.face(game)
        if face == "웃음" and "result_smile" in choice:
            return choice["result_smile"]
        if face == "찡그림" and "result_frown" in choice:
            return choice["result_frown"]
        return choice.get("result", [])
