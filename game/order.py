"""선장이 선원에게 걸어 두는 지시 하나. 한 번 걸면 거둘 때까지 매일 밤 효과가 있다.
보통 얻는 것과 잃는 것이 함께 있다. 내용은 story.json의 "orders"에 적는다.

    {"id": "doyun_overtime", "who": "도윤", "text": "밤새 수리해",
     "daily": {"engine": 2},          ← 매일 밤 자원 변화 (식량·전력·부품·엔진)
     "self_hp": -1,                   ← 매일 밤 지시받은 사람의 체력 변화
     "remember": ["경계_강화"],        ← 걸려 있는 동안 배가 기억하는 일 (위험의 결과 조건에 쓰인다)
     "say": [["도윤", "…알겠어요."]]}   ← 지시를 받을 때 하는 말
"""

ICONS = {"food": "통조림", "power": "배터리", "parts": "부품", "engine": "엔진"}   # 밤 정산에 그릴 아이콘


class Order:
    def __init__(self, data):
        self.id = data["id"]
        self.who = data["who"]                    # 이 지시를 받을 수 있는 사람
        self.text = data["text"]                  # 메뉴에 보이는 말
        self.daily = data.get("daily", {})
        self.self_hp = data.get("self_hp", 0)
        self.facts = data.get("remember", [])
        self.say = data.get("say", [])

    def apply(self, game, person):
        """하룻밤의 효과. 일할 수 있는 사람만 (game.py가 확인하고 부른다)."""
        for resource in self.daily:
            amount = self.daily[resource]
            game.add_resource(resource, amount)
            game.journal.mark(person.name, ICONS[resource], amount)
        if self.self_hp != 0:
            game.change_hp(person, self.self_hp)
