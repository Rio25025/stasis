"""밸런스 확인 도구: 성향이 다른 플레이어 세 명이 게임을 여러 판 자동으로 해 보고 결과를 표로 보여 준다.

    python tools/balance.py            # 세 명이 각각 60판
    python tools/balance.py 200        # 판 수를 바꾼다

플레이어는 사람이 버튼으로 할 수 있는 것만 한다 (깨우기·재우기, 사건 선택, 배급, 탐사, 이야기, 지시, 출발).
게임 숫자를 몰래 보거나 바꾸지 않는다. 판마다 운(사건 순서, 탐사 사고 굴림)을 다르게 해서 여러 판을 비교한다.

    아무나        : 모든 선택을 무작위로
    처음 하는 사람 : 많이 깨우고, 다 먹이고, 사건은 첫 선택지, 탐사는 아무 데나 매일, 엔진이 되면 바로 출발
    잘하는 사람    : 필요한 사람부터 깨우고, 약한 사람부터 먹이고, 사건은 손해가 적은 쪽,
                    탐사는 전문가와 장비를 챙겨 위험이 낮을 때만, 호감도 낮은 사람과 먼저 이야기
"""

import random
import sys
from pathlib import Path
from statistics import mean, median
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import game as game_module                                   # noqa: E402
from crew import HP_LOW                                      # noqa: E402
from game import TERRAINS, WAKE_COST, Game                    # noqa: E402

PRODUCERS = ("도윤", "카이", "미라")                         # 자원을 만드는 사람: 탐사에 잘 안 보낸다
WAKE_ORDER = ("도윤", "카이", "미라", "에밀", "마르코", "소피아", "잭", "레아")


def index_of(game, name):
    return next(number for number, person in enumerate(game.crew) if person.name == name)


# ------------------------------------------------------------ 플레이어 세 명
class RandomPlayer:
    name = "아무나"

    def __init__(self, luck):
        self.luck = luck

    def morning(self, game):
        for number, person in enumerate(game.crew):
            if not person.dead and not person.awake and game.power >= WAKE_COST and self.luck.random() < 0.15:
                game.wake(number)
            elif person.awake and not game.is_away(person) and self.luck.random() < 0.05:
                game.hibernate(number)
        for person in game.eaters():                # 가끔 아무 지시나 걸거나 거둔다
            orders = game.orders_for(person)
            if orders and self.luck.random() < 0.2:
                game.set_order(person, self.luck.choice(orders + [None]) and self.luck.choice(orders).id or "")

    def choose(self, game, event_id):
        return self.luck.randrange(len(game.choices(event_id)))

    def evening(self, game):
        fed = [person.name for person in game.eaters() if self.luck.random() < 0.6]
        trips = game.trips()
        trip = None
        if trips and self.luck.random() < 0.5:
            land, number = self.luck.choice(trips)
            trip = (land, number)
        return fed, trip

    def launch(self, game):
        return self.luck.random() < 0.5


class NovicePlayer:
    name = "처음 하는 사람"

    def __init__(self, luck):
        self.luck = luck

    def morning(self, game):
        # 전력이 되는 대로 앞사람부터 깨운다 (다음 날 밤 전력은 생각하지 않는다).
        for number, person in enumerate(game.crew):
            if not person.dead and not person.awake and game.power >= WAKE_COST + 4:
                game.wake(number)

    def choose(self, game, event_id):
        return 0

    def evening(self, game):
        fed = game.default_fed()
        trips = game.trips()
        trip = None
        if trips:
            land, number = self.luck.choice(trips)
            trip = (land, number)
        return fed, trip

    def launch(self, game):
        return True


class ExpertPlayer:
    name = "잘하는 사람"

    def __init__(self, luck):
        self.luck = luck

    def morning(self, game):
        for name in WAKE_ORDER:
            person = game.crew[index_of(game, name)]
            if person.dead or person.awake:
                continue
            essential = name in PRODUCERS
            # 필요한 사람은 바로, 나머지는 전력과 식량이 넉넉할 때만 깨운다.
            spare_power = game.power - WAKE_COST >= (game.power_need() + 1) * 2
            spare_food = game.food >= (len(game.eaters()) + 1) * 2
            if game.power >= WAKE_COST and (essential or (spare_power and spare_food)):
                game.wake(index_of(game, name))
        # 생물이 오기 전날에는 잭에게 경계를 맡기고, 지나가면 거둔다.
        if game.on_ship("잭"):
            game.set_order(game.find("잭"), "jack_guard" if game.day in (4, 5) else "")

    def choose(self, game, event_id):
        def score(choice):
            effects = choice.get("effects", {})
            value = (effects.get("food", 0) + effects.get("power", 0) * 0.5
                     + effects.get("parts", 0) * 1.5 + effects.get("engine", 0) * 2)
            for table, weight in ((choice.get("affinity", {}), 0.7), (choice.get("hp", {}), 1.5)):
                for name, amount in table.items():
                    count = len(game.eaters()) if name == "모두" else 1
                    value += amount * weight * count
            return value
        choices = game.choices(event_id)
        return max(range(len(choices)), key=lambda number: score(choices[number]))

    def evening(self, game):
        people = sorted(game.eaters(), key=lambda person: (person.hp, -person.hungry))
        fed = [person.name for person in people][:game.food]
        food_left = game.food - len(fed)
        goal, repair = game_module.ENGINE_GOAL, game_module.REPAIR_PER_DAY
        need_parts = game.engine < goal and game.parts * repair < goal - game.engine + repair
        best = None
        for land, number in game.trips():
            person = game.crew[number]
            # 엔진을 고칠 사람은 도윤뿐이라 절대 내보내지 않는다. 다른 생산자는 그 지형 전문가일 때만.
            if person.name == "도윤" or (person.name in PRODUCERS and person.name != TERRAINS[land].expert):
                continue
            if person.hp <= HP_LOW:
                continue
            risk = game.trip_risk(number, land)
            food, parts = TERRAINS[land].loot_for(person, game.on_ship("마르코"))
            gain = (parts * 2 if need_parts else parts * 0.5) + food * (2 if food_left < 3 else 1)
            value = gain * (100 - risk) / 100 - risk * 0.08
            if risk <= 30 and (best is None or value > best[0]):
                best = (value, (land, number))
        return fed, (best[1] if best and best[0] > 0 else None)

    def launch(self, game):
        # 탐사 나간 사람이 돌아올 때까지 기다린다. 폭풍이 코앞이면 그냥 떠난다.
        return game.trip is None or game.days_left() <= 2


PLAYERS = (RandomPlayer, NovicePlayer, ExpertPlayer)


# ------------------------------------------------------------ 한 판
def play(player_class, seed):
    """한 판을 끝까지 해 보고 기록을 돌려준다."""
    luck = random.Random(f"player-{seed}")
    player = player_class(luck)
    original = game_module.random
    # 게임의 운(사건 순서, 사고 굴림)에 판 번호를 섞어 판마다 다르게 한다.
    game_module.random = SimpleNamespace(Random=lambda key=None: random.Random(f"{seed}:{key}"))
    try:
        game = Game()
        record = {"engine_day": None, "food_out": 0, "hungry_nights": 0}
        while True:
            player.morning(game)
            for event_id in list(game.open_events()):
                game.resolve(event_id, player.choose(game, event_id))
            if game.engine >= game_module.ENGINE_GOAL and record["engine_day"] is None:
                record["engine_day"] = game.day
            if game.can_launch() and player.launch(game):
                game.launch()
                break
            fed, trip = player.evening(game)
            record["hungry_nights"] += len(game.eaters()) - len(fed)
            game.finish_day(fed=fed, trip=trip)
            record["food_out"] += game.food == 0
            game.next_day()
            if game.phase == "end":
                break
        record.update(day=game.day, ending=game.ending,
                      dead=sum(person.dead for person in game.crew), lost=len(game.lost_crew()))
        return record
    finally:
        game_module.random = original


# ------------------------------------------------------------ 표
def summary(player_class, runs):
    records = [play(player_class, seed) for seed in range(runs)]
    endings = {}
    for record in records:
        endings[record["ending"]] = endings.get(record["ending"], 0) + 1
    escaped = [record for record in records if record["ending"].startswith("escape")]
    engine_days = [record["engine_day"] for record in records if record["engine_day"]]
    return {
        "player": player_class.name,
        "escape": f"{100 * len(escaped) // runs}%",
        "end_day": f"{median(record['day'] for record in records):.0f}",
        "engine_day": f"{median(engine_days):.0f}" if engine_days else "-",
        "dead": f"{mean(record['dead'] for record in records):.1f}",
        "lost": f"{mean(record['lost'] for record in records):.1f}",
        "food_out": f"{mean(record['food_out'] for record in records):.1f}",
        "hungry": f"{mean(record['hungry_nights'] for record in records):.1f}",
        "endings": ", ".join(f"{name} {count}" for name, count in sorted(endings.items(), key=lambda item: -item[1])),
    }


HEADERS = (("player", "플레이어"), ("escape", "탈출"), ("end_day", "끝난 날"), ("engine_day", "엔진 완성"),
           ("dead", "사망"), ("lost", "잃음"), ("food_out", "식량 0인 밤"), ("hungry", "굶은 끼니"),
           ("endings", "엔딩 (판 수)"))


def main():
    runs = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    rows = [summary(player, runs) for player in PLAYERS]
    print(f"각 {runs}판 · 끝난 날·엔진 완성은 가운데 값, 나머지는 평균\n")
    print(" | ".join(label for _, label in HEADERS))
    for row in rows:
        print(" | ".join(row[key] for key, _ in HEADERS))


if __name__ == "__main__":
    main()
