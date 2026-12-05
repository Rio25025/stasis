"""밸런스 확인 도구: 성향이 다른 플레이어 세 명이 여러 판 자동으로 해 보고 결과를 표로 보여 준다.

    python tools/balance.py          # 세 명이 각각 100판
    python tools/balance.py 300      # 판 수를 바꾼다

    아무나        : 선택지, 배급, 탐험을 무작위로
    처음 하는 사람 : 선택지는 늘 첫 번째, 식량이 있는 한 모두 먹인다, 탐험은 사흘에 한 번 맨 앞 사람을 맨손으로
    잘하는 사람    : 손해가 적은 선택지를 고르고, 남은 날에 맞춰 식량을 나눠 먹인다 (약한 사람부터)
                    탐험은 매일 밤 가장 튼튼한 사람을, 가진 장비 중 알맞은 것과 함께

플레이어는 모두 같은 세 함수를 가진다.
    choose(game, event_id)  → 몇 번째 선택지를 고를지
    feed(game)              → 먹일 사람 이름 목록
    explore(game, fed)      → (탐험 갈 사람 이름, 장비)   아무도 안 보내면 (None, None)
"""

import random
import sys
from pathlib import Path

# 이 파일은 tools/ 안에 있다. 한 칸 위 폴더(game.py가 있는 곳)를 import 경로에 넣는다.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import game as game_module      # noqa: E402
from game import Game           # noqa: E402

# 잘하는 사람은 이 기억이 나중에 도움 된다는 걸 안다
GOOD_FACTS = ["신호_응답", "해치_용접", "굴_발견", "경계", "자물쇠", "화석", "카이_비축", "카이_각오"]


def hp_of(person):
    """정렬 기준: 체력. sorted(사람들, key=hp_of)는 체력이 낮은 사람부터 줄 세운다."""
    return person.hp


def owned_items(game):
    """지금 하나 이상 가진 장비 이름 목록."""
    items = []
    for item in game.items:
        if game.items[item] > 0:
            items.append(item)
    return items


class RandomPlayer:
    name = "아무나"

    def __init__(self, luck):
        self.luck = luck            # 이 플레이어만 쓰는 주사위 (random.Random)

    def choose(self, game, event_id):
        count = len(game.choices(event_id))
        return self.luck.randrange(count)         # 0 ~ count-1 중 하나

    def feed(self, game):
        names = []
        for person in game.alive_crew():
            if self.luck.random() < 0.6:          # 60% 확률로 먹인다
                names.append(person.name)
        return names

    def explore(self, game, fed):
        """반쯤은 아무도 안 보내고, 나머지는 아무나 아무 장비로."""
        people = game.alive_crew()
        if self.luck.random() < 0.5 or len(people) == 0:
            return None, None
        person = self.luck.choice(people)
        items = [None] + owned_items(game)        # None = 장비 없이
        item = self.luck.choice(items)
        return person.name, item


class NovicePlayer:
    name = "처음 하는 사람"

    def __init__(self, luck):
        self.luck = luck

    def choose(self, game, event_id):
        return 0                                  # 늘 첫 번째

    def feed(self, game):
        return game.default_fed()                 # 식량이 있는 한 모두

    def explore(self, game, fed):
        if game.day % 3 != 0:                     # 3, 6, 9 … 일에만
            return None, None
        first = game.alive_crew()[0]
        return first.name, None


class CarefulPlayer:
    name = "잘하는 사람"

    def __init__(self, luck):
        self.luck = luck

    def score(self, choice):
        """선택지 점수: 식량, 호감도, 체력, 도움 되는 기억을 더한다. 클수록 좋다."""
        score = 0
        effects = choice.get("effects", {})
        score = score + effects.get("food", 0) * 1.5
        affinity = choice.get("affinity", {})
        for name in affinity:
            if name == "모두":
                score = score + affinity[name] * 3
            else:
                score = score + affinity[name] * 0.8
        hp = choice.get("hp", {})
        for name in hp:
            if name == "모두":
                score = score + hp[name] * 6
            else:
                score = score + hp[name] * 1.5
        for fact in choice.get("remember", []):
            if fact in GOOD_FACTS:
                score = score + 3
        return score

    def choose(self, game, event_id):
        """점수가 가장 큰 선택지의 번호. 같으면 앞의 것."""
        best = 0
        best_score = None
        number = 0
        for choice in game.choices(event_id):
            score = self.score(choice)
            if best_score is None or score > best_score:
                best = number
                best_score = score
            number = number + 1
        return best

    def feed(self, game):
        """남은 식량을 남은 날로 나눠 하루 몇 끼인지 정하고, 약한 사람부터 먹인다.
        체력 2 이하인 사람은 끼니 수를 넘어도 먹인다."""
        people = sorted(game.alive_crew(), key=hp_of)
        days = game.days_left()
        if days < 1:
            days = 1
        meals = game.food // days                 # 나눗셈의 몫
        if game.food % days > 0:                  # 나머지가 있으면 한 끼 더 (올림)
            meals = meals + 1
        names = []
        for person in people:
            if len(names) < meals or person.hp <= 2:
                if len(names) < game.food:
                    names.append(person.name)
        return names

    def explore(self, game, fed):
        """가장 튼튼한 사람을 보낸다. 체력 3 이하면 쉬게 한다.
        장비는 공구, 없으면 붕대. 조명탄은 7일 굴 사건에 쓰려고 아낀다."""
        people = sorted(game.alive_crew(), key=hp_of, reverse=True)   # 체력이 높은 사람부터
        if len(people) == 0 or people[0].hp <= 3:
            return None, None
        person = people[0]
        item = None
        if game.items["공구"] > 0:
            item = "공구"
        elif game.items["붕대"] > 0:
            item = "붕대"
        return person.name, item


PLAYERS = [RandomPlayer, NovicePlayer, CarefulPlayer]


class SeededRandom:
    """game.py 안의 random 대신 끼워 넣는 것.
    game.py는 random.Random(날짜)로 그날의 운을 정한다. 그대로 두면 판마다 운이 똑같으니,
    여기서 판 번호(seed)를 섞어 random.Random("판번호:날짜")를 돌려준다."""

    def __init__(self, seed):
        self.seed = seed

    def Random(self, key=None):      # noqa: N802 (random.Random과 이름을 맞춘다)
        return random.Random(f"{self.seed}:{key}")


def play(player_class, seed):
    """한 판을 끝까지. 판마다 사건 순서의 운을 다르게 한다."""
    player = player_class(random.Random(f"player-{seed}"))
    original = game_module.random
    game_module.random = SeededRandom(seed)       # 이 판 동안만 바꿔 끼운다
    try:
        game = Game()
        game.pick_events()
        while game.ending == "":
            for event_id in list(game.today):
                number = player.choose(game, event_id)
                game.resolve(event_id, number)
            fed = player.feed(game)
            explorer, item = player.explore(game, fed)
            game.end_day(fed, explorer, item)
        record = {}
        record["ending"] = game.ending
        record["day"] = game.day
        record["dead"] = len(game.dead_crew())
        record["affinity"] = game.average_affinity()
        return record
    finally:
        game_module.random = original             # 판이 끝나면(오류가 나도) 원래대로 돌려놓는다


def count_of(pair):
    """정렬 기준: (엔딩 이름, 판 수)에서 판 수."""
    return pair[1]


def summary(player, runs):
    """한 플레이어가 runs판 해 본 결과를 표 한 줄로."""
    endings = {}           # 엔딩 이름 → 판 수
    survived = 0           # 전원 사망이 아닌 판 수
    dead_total = 0
    affinity_total = 0
    for seed in range(runs):
        record = play(player, seed)
        ending = record["ending"]
        if ending not in endings:
            endings[ending] = 0
        endings[ending] = endings[ending] + 1
        if ending != "dead":
            survived = survived + 1
        dead_total = dead_total + record["dead"]
        affinity_total = affinity_total + record["affinity"]
    pairs = sorted(endings.items(), key=count_of, reverse=True)   # 많이 나온 엔딩부터
    parts = []
    for pair in pairs:
        parts.append(f"{pair[0]} {pair[1]}")
    text = ", ".join(parts)
    dead = dead_total / runs
    affinity = affinity_total / runs
    return f"{player.name} | {100 * survived // runs}% | {dead:.1f} | {affinity:.1f} | {text}"


def main():
    runs = 100
    if len(sys.argv) > 1:
        runs = int(sys.argv[1])
    print(f"처음 식량 {game_module.START_FOOD} · 각 {runs}판\n")
    print("플레이어 | 끝까지 버팀 | 평균 사망 | 평균 호감도 | 엔딩 (판 수)")
    for player in PLAYERS:
        print(summary(player, runs))


if __name__ == "__main__":
    main()
