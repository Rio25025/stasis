"""발표용 장면 만들기: 이전 선택이 결말을 바꾸는 순간들을 저장 파일로 만든다.

    python tools/make_scenes.py

scenes/ 폴더에 저장 파일이 생기고, 게임 타이틀의 "발표 장면"에서 고를 수 있다.
저장 형식이 바뀌면 예전 장면은 읽히지 않으니, 그때 이 도구를 다시 돌린다.
"""

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from balance import CarefulPlayer      # noqa: E402
from game import Game                  # noqa: E402

SCENE_DIR = Path(__file__).resolve().parent.parent / "scenes"


def play_until(day, answer_signal):
    """잘하는 사람이 그 날 아침까지 진행한다. answer_signal: 1일 차 신호에 응답할지."""
    game = Game()
    player = CarefulPlayer(random.Random("scene"))
    game.pick_events()
    while game.day < day and game.ending == "":
        for event_id in list(game.today):
            number = player.choose(game, event_id)
            if event_id == "signal":
                if answer_signal:
                    number = 0
                else:
                    number = 1
            game.resolve(event_id, number)
        fed = player.feed(game)
        explorer, item = player.explore(game, fed)
        game.end_day(fed, explorer, item)
    return game


# 장면 하나 = 파일 이름, 타이틀에 보일 이름, 며칠 아침까지 진행할지, 2일 차 신호에 응답할지
SCENES = [
    {"file": "01_lair.json", "label": "7일 · 놈의 굴", "day": 7, "answer": True},
    {"file": "02_answered.json", "label": "14일 · 신호에 답했다", "day": 14, "answer": True},
    {"file": "03_ignored.json", "label": "14일 · 답하지 않았다", "day": 14, "answer": False},
]


def main():
    SCENE_DIR.mkdir(exist_ok=True)
    for old in SCENE_DIR.glob("*.json"):
        old.unlink()
    for scene in SCENES:
        game = play_until(scene["day"], scene["answer"])
        game.save(SCENE_DIR / scene["file"], scene["label"])
        facts = ", ".join(game.memory.facts)                 # 기억 이름들을 쉼표로 이어 붙인다
        print(f"{scene['file']}: {scene['label']} (식량 {game.food}, 기억 {facts})")


if __name__ == "__main__":
    main()
