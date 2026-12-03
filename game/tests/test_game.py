"""게임 규칙 시험: python -m unittest discover -s tests"""
import unittest
from unittest.mock import patch

import game as game_module
from game import ENGINE_GOAL, EVENTS, FOOD_PER_DAY, REPAIR_PER_DAY, THREATS, Game


def index(game, name):
    return next(number for number, person in enumerate(game.crew) if person.name == name)


def ready(game, *names):
    """깨우고 후유증 없이."""
    for name in names:
        game.wake(index(game, name))
        game.find(name).recovery = 0


def end_day(game, fed=None, trip=None):
    game.today, game.resolved = [], []
    game.finish_day(fed, trip)
    game.next_day()


class CrewTests(unittest.TestCase):
    def test_wake_costs_power_and_recovery_halves_work(self):
        game = Game()
        game.wake(index(game, "미라"))
        self.assertEqual(game.power, 24 - 4)
        food = game.food
        game.finish_day(fed=[])
        self.assertEqual(game.food, food + FOOD_PER_DAY // 2)     # 후유증: 절반

    def test_hunger_hurts_then_kills(self):
        game = Game()
        ready(game, "미라")
        for _ in range(5):
            end_day(game, fed=[])
        self.assertTrue(game.find("미라").dead)

    def test_death_lowers_affinity_more_for_close_friends(self):
        game = Game()
        ready(game, "도윤", "소피아", "카이")
        game.change_hp(game.find("도윤"), -5)
        self.assertEqual(game.find("소피아").affinity, 3)          # 가까운 사이: −2
        self.assertEqual(game.find("카이").affinity, 4)

    def test_order_works_every_night_until_cleared(self):
        game = Game()
        ready(game, "도윤")
        doyun = game.find("도윤")
        game.set_order(doyun, "doyun_overtime")         # 밤새 수리해: 엔진 +2, 체력 −1
        game.finish_day()
        self.assertEqual((game.engine, doyun.hp), (REPAIR_PER_DAY + 2, 4))
        game.set_order(doyun, "")
        game.next_day()
        game.today = []
        game.finish_day()
        self.assertEqual(game.engine, REPAIR_PER_DAY * 2 + 2)

    def test_guard_order_remembered_while_active(self):
        game = Game()
        ready(game, "잭")
        game.set_order(game.find("잭"), "jack_guard")
        self.assertTrue(game.memory.knows("경계_강화"))
        game.hibernate(index(game, "잭"))               # 재우면 지시도 거둔다
        self.assertFalse(game.memory.knows("경계_강화"))

    def test_power_shortage_puts_people_back_to_sleep(self):
        game = Game()
        for name in ("레아", "잭", "도윤", "미라", "에밀"):
            ready(game, name)
        game.power = 0
        end_day(game)
        self.assertLess(len(game.awake_crew()), 5)


class EngineTests(unittest.TestCase):
    def test_doyun_repairs_with_parts(self):
        game = Game()
        ready(game, "도윤")
        parts = game.parts
        game.finish_day()
        self.assertEqual((game.engine, game.parts), (REPAIR_PER_DAY, parts - 1))

    def test_kai_repairs_slowly_when_doyun_is_dead(self):
        game = Game()
        game.find("도윤").dead = True
        ready(game, "카이")
        game.finish_day()
        self.assertEqual(game.engine, REPAIR_PER_DAY // 2)

    def test_launch_endings_depend_on_lost_crew(self):
        game = Game()
        ready(game, "도윤", "잭")
        game.engine = ENGINE_GOAL
        game.send(index(game, "잭"), "평원")
        game.launch()
        self.assertEqual(game.ending, "escape_some")               # 잭을 두고 떠났다

    def test_storm_after_thirty_days(self):
        game = Game()
        for _ in range(30):
            end_day(game)
        self.assertEqual((game.phase, game.ending), ("end", "storm"))


class EventTests(unittest.TestCase):
    def test_event_must_be_resolved_before_night(self):
        game = Game()
        ready(game, "카이")
        game.today = ["signal"]
        self.assertEqual(game.finish_day(), [])
        self.assertEqual(game.phase, "day")
        game.resolve("signal", 0)
        game.finish_day()
        self.assertEqual(game.phase, "report")

    def test_choices_need_people_on_ship(self):
        game = Game()
        ready(game, "도윤", "카이")
        self.assertEqual(len(game.choices("last_part")), 2)       # 레아가 없다
        ready(game, "레아")
        self.assertEqual(len(game.choices("last_part")), 3)

    def test_memory_and_engine_conditions(self):
        game = Game()
        ready(game, "소피아", "도윤", "마르코", "레아")
        game.day = 20
        self.assertFalse(EVENTS["hull_crack"].can_happen(game))   # 땅울림이 없었다
        game.memory.remember("땅_울림", 11)
        self.assertTrue(EVENTS["hull_crack"].can_happen(game))
        self.assertFalse(EVENTS["last_supper"].can_happen(game))  # 엔진이 덜 됐다
        game.engine = ENGINE_GOAL
        self.assertTrue(EVENTS["last_supper"].can_happen(game))

    def test_threat_outcome_depends_on_earlier_choice(self):
        game = Game()
        ready(game, "잭")
        game.memory.remember("해치_용접", 3)
        game.day = THREATS["creature"].strike
        food = game.food
        game.finish_day(fed=[])
        self.assertEqual(game.food, food)                          # 용접해 둬서 피해 없음


class ExpeditionTests(unittest.TestCase):
    def test_trip_returns_with_loot_and_story(self):
        game = Game()
        ready(game, "잭")
        game.finish_day(trip=("평원", index(game, "잭")))
        self.assertTrue(game.is_away(game.find("잭")))
        game.next_day()
        with patch.object(game_module.random, "Random") as luck:
            luck.return_value.randint.return_value = 100            # 사고 없음
            luck.return_value.shuffle = lambda items: None
            game.today = []
            game.finish_day(fed=[])
        self.assertFalse(game.is_away(game.find("잭")))
        self.assertTrue(game.journal.news)

    def test_expert_halves_risk(self):
        game = Game()
        ready(game, "잭", "미라")
        self.assertLess(game.trip_risk(index(game, "미라"), "평원"), game.trip_risk(index(game, "잭"), "평원"))


class SaveTests(unittest.TestCase):
    def test_save_and_load(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        game = Game()
        ready(game, "도윤")
        game.memory.remember("굴_발견", 16)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "save.json"
            game.save(path, "시험")
            loaded = Game.load(path)
            self.assertEqual(Game.read_label(path), "시험")
        self.assertEqual(loaded.crew, game.crew)
        self.assertEqual(loaded.memory, game.memory)


if __name__ == "__main__":
    unittest.main()
