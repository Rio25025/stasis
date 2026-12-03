"""탐사 지형 하나. 내용(걸리는 날, 얻는 것, 위험, 전문가, 귀환 대사)은 story.json의 "terrains"에 있다.

    cave = TERRAINS["동굴"]
    cave.risk_for(person, surveyed=True)   # 이 사람이 가면 사고 확률 몇 %?
    cave.loot_for(person, packed=False)    # 무사히 오면 (식량, 부품)
"""

CONDITION_RISK = 10    # 후유증·배고픔·체력 2 이하가 하나씩 더하는 위험(%)
SURVEY_SAFETY = 10     # 소피아(지질 조사)가 배에 있으면 줄어드는 위험(%)


class Terrain:
    def __init__(self, data):
        self.name = data["name"]
        self.icon = data["icon"]                # 아이콘 파일 이름 (assets/icons)
        self.days = data["days"]                # 다녀오는 데 걸리는 날
        self.food = data["food"]                # 무사히 다녀오면 얻는 식량
        self.parts = data["parts"]              # 무사히 다녀오면 얻는 부품
        self.risk = data["risk"]                # 기본 사고 위험(%)
        self.expert = data.get("expert", "")    # 전문가가 가면 위험 절반, 얻는 것 +1
        self.story = data.get("story", {})      # 돌아와서 하는 말 {"ok": [...], "hurt": [...], "lost": [...]}

    def risk_for(self, person, surveyed):
        """사고 확률(%): 기본 + 상태마다 +10 → 전문가면 절반 → 소피아가 조사했으면 −10."""
        risk = self.risk
        if person.recovery > 0:
            risk = risk + CONDITION_RISK
        if person.hungry > 0:
            risk = risk + CONDITION_RISK
        if person.weak:
            risk = risk + CONDITION_RISK
        if person.name == self.expert:
            risk = risk // 2
        if surveyed:
            risk = risk - SURVEY_SAFETY
        if risk < 0:
            risk = 0
        return risk

    def loot_for(self, person, packed):
        """무사히 다녀오면 가져오는 (식량, 부품). 전문가면 +1, 마르코가 짐을 꾸려 줬으면(packed) +1.
        원래 안 나오는 자원(평원의 부품 등)에는 보너스를 붙이지 않는다."""
        bonus = 0
        if person.name == self.expert:
            bonus = bonus + 1
        if packed:
            bonus = bonus + 1
        food = self.food
        parts = self.parts
        if food > 0:
            food = food + bonus
        if parts > 0:
            parts = parts + bonus
        return food, parts

    def story_lines(self, kind, name):
        """돌아와서 하는 말. 대사 속 "{이름}"은 다녀온 사람 이름으로 바꾼다."""
        lines = []
        for speaker, text in self.story.get(kind, []):
            lines.append([speaker.replace("{이름}", name), text.replace("{이름}", name)])
        return lines
