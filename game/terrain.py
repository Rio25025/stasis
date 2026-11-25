"""탐사 지형 하나를 나타내는 클래스.

지형의 내용(걸리는 날, 얻는 것, 위험, 전문가)은 story.json의 "terrains"에 적혀 있다.
Terrain은 그 내용을 들고 있으면서, "이 사람이 가면 얼마나 위험한가?", "얼마나 가져오나?",
"돌아와서 무슨 말을 하나?"에 스스로 답한다.

    cave = Terrain({"name": "동굴", "days": 2, "food": 1, "parts": 3, "risk": 25, "expert": "도윤", ...})
    cave.risk_for(person, surveyed=False, gear=["조명탄"])
"""

CONDITION_RISK = 10          # 후유증·배고픔·체력 2 이하가 하나씩 더하는 위험(%)
FLARE_SAFETY = 15            # 조명탄이 줄여 주는 사고 위험(%), 어두운 곳(동굴·산악)에서만
TOOL_PARTS = 2               # 공구가 더 가져오는 부품, 뒤질 거리가 많은 곳(잔해·동굴)에서만


class Terrain:
    """탐사 지형 하나. story.json의 지형 한 칸(사전)으로 만든다."""

    def __init__(self, data):
        self.name = data["name"]
        self.icon = data["icon"]                      # 아이콘 파일 이름 (assets/icons)
        self.days = data["days"]                      # 다녀오는 데 걸리는 날
        self.food = data["food"]                      # 무사히 다녀오면 얻는 식량
        self.parts = data["parts"]                    # 무사히 다녀오면 얻는 부품
        self.risk = data["risk"]                      # 기본 사고 위험(%)
        self.expert = data.get("expert", "")          # 이 지형의 전문가 (가면 위험 절반, 얻는 것 +1)
        self.dark = data.get("dark", False)           # 어두운 곳: 조명탄이 효과 있음
        self.salvage = data.get("salvage", False)     # 뒤질 거리가 많은 곳: 공구가 효과 있음
        self.story = data.get("story", {})            # 돌아와서 하는 말 {"ok": [...], "hurt": [...], "lost": [...]}

    def risk_for(self, person, surveyed, gear=()):
        """이 사람이 이 장비를 들고 가면 사고 확률이 몇 %인가.

        기본 위험 → 상태(후유증·배고픔·체력 2 이하) 하나당 +10
        → 전문가면 절반 → 소피아가 조사한 지형(★)이면 절반 → 조명탄(어두운 곳) −15
        """
        risk = self.risk
        risk += CONDITION_RISK * sum((person.recovery > 0, person.hungry > 0, person.weak))
        if person.name == self.expert:
            risk //= 2
        if surveyed:
            risk //= 2
        if "조명탄" in gear and self.dark:
            risk -= FLARE_SAFETY
        return max(0, risk)

    def loot_for(self, person, surveyed, gear=()):
        """무사히 다녀왔을 때 가져오는 (식량, 부품). 전문가이거나 ★ 지형이면 하나씩 더."""
        bonus = (person.name == self.expert) + surveyed
        food = self.food + (bonus if self.food else 0)
        parts = self.parts + (bonus if self.parts else 0)
        if "공구" in gear and self.salvage:
            parts += TOOL_PARTS
        return food, parts

    def story_lines(self, kind, name):
        """돌아와서 하는 말 ("ok" 무사히 / "hurt" 다쳐서 / "lost" 돌아오지 못함).
        대사 속 "{이름}"은 다녀온 사람 이름으로 바꾼다."""
        return [[speaker.replace("{이름}", name), text.replace("{이름}", name)]
                for speaker, text in self.story.get(kind, [])]
