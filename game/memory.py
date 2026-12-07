"""배가 기억하는 일. 이전 선택을 기억해 두었다가 뒤의 사건·위험·엔딩의 조건으로 쓴다.

    memory.remember("굴_발견", 16)      # 16일 차에 잭이 생물의 굴을 찾았다
    memory.knows("굴_발견")              # True
    memory.allows({"if": ["굴_발견"]})   # story.json 한 칸의 조건이 맞나 → True

이게 "선택이 쌓이는" 구조의 핵심이다. 16일의 선택이 21일 습격의 결과를 바꾸는 식.
"""

from dataclasses import dataclass, field


@dataclass
class Memory:
    # 만드는 곳: game.py Game.__init__ (빈 기억), Game.load (저장된 기억)
    # 쓰는 곳  : game.py resolve → remember (선택지의 "remember")
    # 묻는 곳  : event.py can_happen·choices, ending.py matches → allows (if/unless 조건)
    facts: dict = field(default_factory=dict)   # 기억 이름 → 기억한 날

    def remember(self, fact, day):
        """기억한다. 이미 기억하고 있으면 처음 기억한 날을 그대로 둔다."""
        if fact not in self.facts:
            self.facts[fact] = day

    def forget(self, fact):
        if fact in self.facts:
            del self.facts[fact]

    def knows(self, fact):
        return fact in self.facts

    def allows(self, data):
        """story.json 한 칸의 조건: "if"는 전부 기억해야, "unless"는 하나도 기억하면 안 된다.
        조건이 안 적혀 있으면 빈 목록이라 그냥 통과한다."""
        for fact in data.get("if", []):
            if not self.knows(fact):
                return False
        for fact in data.get("unless", []):
            if self.knows(fact):
                return False
        return True
