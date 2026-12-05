"""게임 규칙 시험: python -m unittest discover -s tests"""
import random
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from diary import attach, fill, join_names
from game import DEADLINE, EVENTS, START_FOOD, Game


def choice_texts(game, event_id):
    """그 사건에서 지금 고를 수 있는 선택지 문구 목록."""
    texts = []
    for choice in game.choices(event_id):
        texts.append(choice["text"])
    return texts


def note_kinds(game):
    """어젯밤 메모의 종류만 모은 목록. 예: ["trip_ok", "healed"]"""
    kinds = []
    for note in game.notes:
        kinds.append(note[0])
    return kinds


class FoodTests(unittest.TestCase):
    def test_eating_uses_food_and_heals_after_two_meals(self):
        game = Game()
        kai = game.find("카이")
        kai.hp = 3
        game.end_day(["카이"])
        self.assertEqual(game.food, START_FOOD - 1)
        self.assertEqual(kai.hp, 3)
        game.end_day(["카이"])
        self.assertEqual(kai.hp, 4)                    # 이틀 연속 먹어서 +1

    def test_close_friend_heals_faster(self):
        game = Game()
        doyun = game.find("도윤")                       # 도윤과 소피아는 친한 사이
        doyun.hp = 3
        game.end_day(["도윤"])
        self.assertEqual(doyun.hp, 4)

    def test_hunger_hurts_and_second_night_costs_trust(self):
        game = Game()
        jack = game.find("잭")
        game.end_day([])
        self.assertEqual(jack.hp, 4)
        self.assertEqual(jack.affinity, 5)             # 하루는 참아 준다
        game.end_day([])
        self.assertEqual(jack.hp, 3)
        self.assertEqual(jack.affinity, 4)

    def test_starving_to_death_hurts_friends_more(self):
        game = Game()
        others = ["카이", "잭", "소피아"]
        game.find("도윤").hp = 1
        game.end_day(others)
        self.assertTrue(game.find("도윤").dead)
        self.assertEqual(game.find("소피아").affinity, 3)    # 친한 사이: −2
        self.assertEqual(game.find("카이").affinity, 4)

    def test_cannot_feed_without_food(self):
        game = Game()
        game.food = 1
        game.end_day(["카이", "도윤"])
        self.assertEqual(game.food, 0)
        self.assertEqual(game.find("도윤").hungry, 1)


class ChoiceTests(unittest.TestCase):
    def test_signal_answer_leads_to_rescue(self):
        """1일 차의 선택이 11일 차 사건과 14일째 엔딩을 바꾼다."""
        answered = Game()
        ignored = Game()
        answered.resolve("signal", 0)
        ignored.resolve("signal", 1)
        answered.day = 11
        ignored.day = 11
        self.assertTrue(EVENTS["rescue_contact"].can_happen(answered))
        self.assertFalse(EVENTS["rescue_contact"].can_happen(ignored))
        for game in [answered, ignored]:
            game.day = DEADLINE
            game.food = 10
            game.end_day(["카이", "도윤", "잭", "소피아"])
        self.assertEqual(answered.ending, "rescue_all")
        self.assertEqual(ignored.ending, "storm")

    def test_welding_changes_the_raid(self):
        game = Game()
        game.day = 5
        self.assertTrue(EVENTS["raid"].can_happen(game))
        game.memory.remember("해치_용접", 3)
        self.assertFalse(EVENTS["raid"].can_happen(game))
        self.assertTrue(EVENTS["raid_blocked"].can_happen(game))

    def test_low_trust_ends_in_mutiny(self):
        game = Game()
        game.resolve("signal", 0)
        for person in game.crew:
            person.affinity = 2
        game.day = DEADLINE
        game.food = 10
        game.end_day(["카이", "도윤", "잭", "소피아"])
        self.assertEqual(game.ending, "mutiny")

    def test_personal_event_needs_trust(self):
        game = Game()
        game.day = 9
        self.assertFalse(EVENTS["doyun_trick"].can_happen(game))
        game.find("도윤").affinity = 7
        self.assertTrue(EVENTS["doyun_trick"].can_happen(game))

    def test_choice_needing_dead_person_is_hidden(self):
        game = Game()
        self.assertEqual(len(game.choices("lair")), 4)
        game.find("소피아").dead = True
        self.assertEqual(len(game.choices("lair")), 3)

    def test_choice_needing_item_is_hidden_and_uses_it(self):
        game = Game()
        texts = choice_texts(game, "lair")
        self.assertIn("조명탄을 들려 보낸다", texts)
        number = texts.index("조명탄을 들려 보낸다")     # 그 선택지가 몇 번째인지
        game.resolve("lair", number)
        self.assertEqual(game.items["조명탄"], 0)
        self.assertNotIn("조명탄을 들려 보낸다", choice_texts(game, "lair"))

    def test_expedition_brings_food_or_hurts(self):
        game = Game()
        before = game.food
        game.end_day([], "잭", None)
        kinds = note_kinds(game)
        jack = game.find("잭")
        if "trip_hurt" in kinds:
            self.assertLess(jack.hp, 5)
        else:
            self.assertIn("trip_ok", kinds)
            self.assertGreater(game.food, before)

    def test_expedition_same_day_same_result(self):
        first = Game()
        second = Game()
        first.end_day([], "카이", "공구")
        second.end_day([], "카이", "공구")
        self.assertEqual(first.food, second.food)
        self.assertEqual(first.find("카이").hp, second.find("카이").hp)
        self.assertEqual(first.items, second.items)

    def test_flare_lowers_risk_and_is_used(self):
        game = Game()
        kai = game.find("카이")
        self.assertLess(game.trip_risk(kai, "조명탄", False), game.trip_risk(kai, None, False))
        game.end_day(["카이"], "카이", "조명탄")
        self.assertEqual(game.items["조명탄"], 0)

    def test_dead_on_trip_writes_only_lost_page(self):
        game = Game()
        game.find("잭").hp = 2           # 먹고 가도 위험 45%, 다치면 2 깎여서 죽는다
        day = 1
        while random.Random(f"{day}-잭").randint(1, 100) > 45:   # 잭이 다치는 날을 찾는다 (game.py와 같은 굴림)
            day = day + 1
        game.day = day
        game.end_day(["잭"], "잭", None)
        self.assertTrue(game.find("잭").dead)
        icons = []
        for page in game.diary_pages():
            icons.append(page["icon"])
        self.assertEqual(icons.count("해골"), 1)       # '돌아오지 않았다' 한 쪽만 (죽음 쪽이 또 나오지 않는다)

    def test_ignored_signal_gets_second_chance(self):
        """1일 차 신호를 무시 → 카이가 각오를 다짐(6일) → 9일에 신호가 다시 잡힌다."""
        game = Game()
        game.resolve("signal", 1)                       # 기록만 해 둔다
        game.day = 9
        self.assertFalse(EVENTS["second_signal"].can_happen(game))
        game.find("카이").affinity = 7
        game.resolve("kai_wings", 1)                    # 구조선을 불러 달라고 한다
        self.assertTrue(EVENTS["second_signal"].can_happen(game))
        game.resolve("second_signal", 0)
        self.assertTrue(game.memory.knows("신호_응답"))

    def test_trusted_person_opens_a_choice(self):
        """도윤을 믿으면(7 이상) 창고 사건에 '직접 물어본다'가 생긴다."""
        game = Game()
        self.assertNotIn("도윤에게 직접 물어본다", choice_texts(game, "suspicion"))
        game.find("도윤").affinity = 7
        self.assertIn("도윤에게 직접 물어본다", choice_texts(game, "suspicion"))

    def test_scene_changes_with_face(self):
        """같은 사건이라도 카이의 표정에 따라 장면이 다르다."""
        game = Game()
        normal = EVENTS["rescue_contact"].scene_for(game)
        game.find("카이").affinity = 8
        smile = EVENTS["rescue_contact"].scene_for(game)
        game.find("카이").affinity = 2
        frown = EVENTS["rescue_contact"].scene_for(game)
        self.assertNotEqual(normal, smile)
        self.assertNotEqual(normal, frown)
        self.assertNotEqual(smile, frown)

    def test_same_order_different_outcome(self):
        """'가지 말라고 한다'를 골라도 잭이 선장을 미워하면 혼자 나가서 다친다."""
        calm = Game()
        angry = Game()
        angry.find("잭").affinity = 2
        calm.resolve("lair", choice_texts(calm, "lair").index("가지 말라고 한다"))
        angry.resolve("lair", choice_texts(angry, "lair").index("가지 말라고 한다"))
        self.assertEqual(calm.find("잭").hp, 5)
        self.assertEqual(angry.find("잭").hp, 3)
        self.assertFalse(calm.memory.knows("굴_발견"))
        self.assertTrue(angry.memory.knows("굴_발견"))

    def test_all_dead_ending(self):
        game = Game()
        for person in game.crew:
            person.hp = 1
        game.end_day([])
        self.assertEqual(game.ending, "dead")


class SaveAndTextTests(unittest.TestCase):
    def test_save_and_load(self):
        game = Game()
        game.resolve("signal", 0)
        game.find("잭").hp = 2
        with TemporaryDirectory() as folder:
            path = Path(folder) / "save.json"
            game.save(path, "시험")
            loaded = Game.load(path)
            self.assertEqual(Game.read_label(path), "시험")
        self.assertEqual(loaded.crew, game.crew)
        self.assertEqual(loaded.memory, game.memory)
        self.assertEqual(loaded.items, game.items)

    def test_particles(self):
        self.assertEqual(attach("도윤", "이"), "도윤이")
        self.assertEqual(attach("카이", "이"), "카이가")
        self.assertEqual(join_names(["잭", "카이", "도윤"]), "잭, 카이와 도윤")
        self.assertEqual(fill("{이름이} {남은날}일", ["소피아"], 5), "소피아가 5일")


if __name__ == "__main__":
    unittest.main()
