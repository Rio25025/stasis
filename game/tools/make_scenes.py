"""발표용 장면 만들기: 이전 선택이 쌓여 중대한 결정을 해야 하는 순간들을 저장 파일로 만든다.

    python tools/make_scenes.py

scenes/ 폴더에 저장 파일이 생기고, 게임 타이틀의 "발표 장면"에서 고를 수 있다.
사건·숫자를 바꿔 저장 형식이 달라지면 예전 장면은 읽히지 않으니, 그때 이 도구를 다시 돌린다.

장면마다 하는 일
    1. 잘하는 사람 플레이어(tools/balance.py)가 그 날 아침까지 게임을 진행한다.
    2. 장면에 필요한 사람을 깨우고, 그날 일어날 사건이나 상황을 정해 둔다.
    3. 장면 이름을 붙여 저장한다.
"""

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from balance import ExpertPlayer                 # noqa: E402
from expedition import Expedition                # noqa: E402
from game import ENGINE_GOAL, EVENTS, Game       # noqa: E402

SCENE_DIR = Path(__file__).resolve().parent.parent / "scenes"


def play_until(day):
    """잘하는 사람이 day일 차 아침까지 진행한 게임."""
    game = Game()
    player = ExpertPlayer(random.Random("scene"))
    while game.day < day and game.phase != "end":
        player.morning(game)
        for event_id in list(game.open_events()):
            game.resolve(event_id, player.choose(game, event_id))
        fed, trip = player.evening(game)
        game.finish_day(fed=fed, trip=trip)
        game.next_day()
    return game


def wake(game, *names):
    """장면에 필요한 사람을 깨워 둔다 (후유증 없이, 밖에 있지 않게)."""
    for name in names:
        person = game.find(name)
        person.dead, person.awake, person.recovery = False, True, 0
        person.hp = max(person.hp, 3)
        if game.trip and game.trip.member == name:
            game.trip = None


def set_stock(game, food_days, engine):
    """장면의 긴장감에 맞게 식량(깨어 있는 사람 기준 며칠 치)과 엔진 진행을 맞춘다."""
    game.food = len(game.eaters()) * food_days
    game.engine = engine


def only_event(game, event_id):
    """그날 사건을 하나로 정한다."""
    game.today, game.resolved = [event_id], []
    if event_id not in game.done_events:
        game.done_events.append(event_id)


# ------------------------------------------------------------ 장면들
def ration_dispute():
    game = play_until(13)
    wake(game, "카이", "마르코", "레아")
    set_stock(game, 1, 20)                               # 하루 치뿐: 다 먹이기엔 빠듯하다
    only_event(game, "ration_dispute")
    return "13일 · 배급 다툼", game


def lair():
    game = play_until(16)
    wake(game, "잭", "소피아")
    set_stock(game, 2, 24)
    only_event(game, "lair")
    return "16일 · 놈의 굴", game


def are_you_captain():
    game = play_until(17)
    wake(game, "레아")
    game.find("레아").affinity = 4
    set_stock(game, 2, 26)
    only_event(game, "are_you_captain")
    return "17일 · 진짜 선장", game


def engine_ready():
    """엔진이 다 됐는데 잭이 탐사에서 아직 안 돌아왔다. 기다릴까, 떠날까."""
    game = play_until(24)
    wake(game, "잭")
    set_stock(game, 2, ENGINE_GOAL)
    game.trip = Expedition("잭", "산악", 1)
    game.today, game.resolved = [], []
    return "24일 · 잭이 아직 밖에", game


SCENES = (ration_dispute, lair, are_you_captain, engine_ready)   # 날짜 순서


def main():
    SCENE_DIR.mkdir(exist_ok=True)
    for old in SCENE_DIR.glob("*.json"):
        old.unlink()
    for number, make in enumerate(SCENES, start=1):
        label, game = make()
        for event_id in game.today:
            assert event_id in EVENTS, event_id
        path = SCENE_DIR / f"{number:02d}_{make.__name__}.json"
        game.save(path, label)
        print(f"{path.name}: {label} (식량 {game.food}, 전력 {game.power}, 엔진 {game.engine}/{ENGINE_GOAL})")


if __name__ == "__main__":
    main()
