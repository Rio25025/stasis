"""배가 '기억하는 일'을 나타내는 클래스.

사건에서 무엇을 골랐는지, 위험이 지나갔는지 같은 일을 짧은 이름(사실)으로 적어 둔다.
나중의 사건이나 위험이 그 기억을 보고 달라진다. ("앞의 선택이 뒤에 돌아온다")

    memory = Memory()
    memory.remember("해치_용접", day=3)     # 3일째에 해치를 용접했다
    memory.knows("해치_용접")               # True
    memory.knows_all(["해치_용접", "신호_응답"])   # 둘 다 기억하나

story.json에서는 이렇게 쓴다.
    선택지: "remember": ["해치_용접"]        → 고르면 기억한다
            "forget": ["해치_용접"]          → 고르면 잊는다
    사건·선택지·위험 결과: "if": ["해치_용접"]      → 기억하고 있어야 나온다
                           "unless": ["해치_용접"]  → 기억하지 않아야 나온다
"""

from dataclasses import dataclass, field


@dataclass
class Memory:
    """기억 목록: 사실 이름 → 기억한 날."""
    facts: dict = field(default_factory=dict)

    def remember(self, fact, day):
        """기억한다. 이미 기억하고 있으면 처음 기억한 날을 그대로 둔다."""
        self.facts.setdefault(fact, day)

    def forget(self, fact):
        """잊는다. 기억하지 않던 것이면 아무 일도 없다."""
        self.facts.pop(fact, None)

    def knows(self, fact):
        return fact in self.facts

    def knows_all(self, facts):
        """전부 기억하나. 빈 목록이면 True (조건 없음)."""
        return all(self.knows(fact) for fact in facts)

    def knows_none(self, facts):
        """하나도 기억하지 않나. 빈 목록이면 True."""
        return not any(self.knows(fact) for fact in facts)

    def allows(self, data):
        """story.json의 한 칸(사건·선택지·결과)에 적힌 "if"/"unless" 조건을 지금 기억이 만족하나."""
        return self.knows_all(data.get("if", [])) and self.knows_none(data.get("unless", []))

    def days_since(self, fact, today):
        """그 일을 기억한 지 며칠 지났나. 기억하지 않으면 None."""
        return today - self.facts[fact] if self.knows(fact) else None
