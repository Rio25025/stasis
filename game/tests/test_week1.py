"""게임 규칙과 흐름 확인. python -m unittest discover -s tests -v"""

import json
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import game as game_module
from controller import Controller
from event import Event
from game import ROOMS, STORY, TERRAINS, THREATS, Game
from inputs import Buttons


def person_index(game, name):
    return next(index for index, person in enumerate(game.crew) if person.name == name)


def end_day(game):
    lines = game.finish_day()
    game.next_day()
    return lines


# 시험용 사건. 실제 사건 글은 작가가 story.json에 쓰므로, 테스트는 이 가짜 사건을 쓴다.
TEST_EVENT = {
    "id": "test_quarrel", "title": "시험 다툼", "room": "수리실", "who": ["도윤", "카이"], "gather": True,
    "day": 1,
    "scene": [["도윤", "시험 장면입니다."]],
    "choices": [
        {"text": "도윤 편", "effects": {"parts": -1}, "result": [["도윤", "고마워요."]]},
        {"text": "카이 편", "effects": {"power": 2}},
        {"text": "레아에게 맡긴다", "needs": ["레아"]},
    ],
}


@contextmanager
def test_event(event=TEST_EVENT):
    """시험 동안만 사건 목록을 이 사건 하나로 바꾼다 (story.json의 실제 사건은 잠시 빼 둔다)."""
    real = dict(game_module.EVENTS)
    game_module.EVENTS.clear()
    game_module.EVENTS[event["id"]] = Event(event)
    try:
        yield
    finally:
        game_module.EVENTS.clear()
        game_module.EVENTS.update(real)


class RulesTests(unittest.TestCase):
    def test_two_full_workdays_of_recovery(self):
        game = Game()
        game.wake(person_index(game, "미라"))
        game.finish_day()
        self.assertIn("미라 · 식량 +3", game.report)
        game.next_day()
        end_day(game)
        game.finish_day()
        self.assertIn("미라 · 식량 +6", game.report)

    def test_everyone_lives_in_own_room(self):
        game = Game()
        game.power = 40
        for index in range(8):
            game.wake(index)
        self.assertEqual([p.name for p in game.people_in("수리실")], ["도윤"])
        self.assertEqual({p.name for p in game.people_in("에어록")}, {"잭", "소피아"})
        for room in ROOMS:                                  # 미라는 바깥에서 일한다
            self.assertNotIn("미라", [p.name for p in game.people_in(room)])

    def test_rehibernate_and_wake_again(self):
        game = Game()
        index = person_index(game, "도윤")
        game.wake(index)
        game.hibernate(index)
        self.assertFalse(game.crew[index].awake)
        game.wake(index)
        self.assertEqual(game.crew[index].recovery, 2)
        self.assertEqual(game.power, 16)

    def test_wake_needs_power(self):
        game = Game()
        game.power = 3
        game.wake(0)
        self.assertFalse(game.crew[0].awake)
        game.power = 4
        game.wake(0)
        self.assertEqual(game.power, 0)

    def test_doyun_repairs_engine(self):
        game = Game()
        game.wake(person_index(game, "도윤"))
        before = game.parts
        end_day(game)
        self.assertEqual(game.engine, 2)                    # 후유증 중이라 절반
        self.assertEqual(game.parts, before - 1)

    def test_clues_precede_incident_and_jack_interprets_them(self):
        game = Game()
        self.assertEqual(game.clues("창고"), [])
        game.day = 2
        self.assertEqual(len(game.clues("창고")), 1)        # 2일차: 뜯긴 상자
        game.wake(person_index(game, "잭"))
        words = THREATS["creature"].readers["잭"]
        self.assertIn(["잭", words["recovering"]], game.inspect("창고"))
        end_day(game)
        self.assertEqual(len(game.clues("창고")), 2)        # 3일차: 발자국도
        end_day(game)
        self.assertIn(["잭", words["ready"]], game.inspect("창고"))

    def test_jack_on_ship_changes_incident_result(self):
        for wake_day, expected_loss in ((2, 0), (4, 1), (None, 4)):
            with self.subTest(wake_day=wake_day):
                game = Game()
                game.power = game.food = 100
                while game.day < 5:
                    if game.day == wake_day:
                        game.wake(person_index(game, "잭"))
                    end_day(game)
                self.assertTrue(game.finish_day())
                self.assertIn(f"위험 · creature: 식량 -{expected_loss}", game.report)
                self.assertEqual(game.clues("창고"), [])            # 지나간 위험의 흔적은 사라진다

    def test_night_cannot_resolve_twice(self):
        game = Game()
        game.wake(0)
        game.finish_day()
        before = (game.food, game.power, game.report.copy(), game.crew[0].recovery)
        game.finish_day()
        self.assertEqual((game.food, game.power, game.report, game.crew[0].recovery), before)

    def test_shortage_safely_hibernates_and_resources_stay_nonnegative(self):
        game = Game()
        for index in range(6):
            game.wake(index)
        game.food = 0
        game.power = 0
        end_day(game)
        self.assertLess(len(game.awake_crew()), 6)
        self.assertGreaterEqual(game.food, 0)
        self.assertGreaterEqual(game.power, 0)

    def test_repair_cannot_overspend_or_exceed_goal(self):
        game = Game()
        game.wake(person_index(game, "도윤"))
        game.crew[person_index(game, "도윤")].recovery = 0
        game.parts = 1
        game.engine = 11
        end_day(game)
        self.assertEqual(game.engine, 12)
        self.assertEqual(game.parts, 0)
        end_day(game)
        self.assertEqual(game.parts, 0)

    def test_save_restore(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "save.json"
            game = Game()
            game.wake(0)
            game.finish_day()
            game.save(path)
            loaded = Game.load(path)
            self.assertEqual(vars(loaded), vars(game))
            loaded.next_day()
            self.assertEqual(loaded.day, 2)
            before = path.read_bytes()
            with patch.object(Path, "replace", side_effect=OSError("disk error")):
                with self.assertRaises(OSError):
                    loaded.save(path)
            self.assertEqual(path.read_bytes(), before)
            self.assertFalse(path.with_suffix(".tmp").exists())

    def test_invalid_save_is_rejected(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "save.json"
            Game().save(path)
            data = json.loads(path.read_text(encoding="utf-8"))
            data["game"]["food"] = -1
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(ValueError):
                Game.load(path)

    def test_everyone_dead_ends_the_game(self):
        game = Game()
        for person in game.crew:
            person.dead = True
        game.finish_day()
        game.next_day()
        self.assertEqual((game.phase, game.ending), ("end", "dead"))

    def test_thirty_days_have_a_defined_stop(self):
        game = Game()
        for _ in range(30):
            end_day(game)
        self.assertEqual(game.day, 30)
        self.assertEqual(game.phase, "end")


class ExpeditionTests(unittest.TestCase):
    def test_sofia_marks_terrain_for_three_days(self):
        game = Game()
        game.wake(person_index(game, "소피아"))
        end_day(game)
        self.assertEqual(len(game.surveyed), 1)
        land = next(iter(game.surveyed))
        for _ in range(3):
            end_day(game)
        self.assertNotEqual(game.surveyed.get(land), 3)    # 사흘이 지나면 그 ★는 사라졌다가 다시 돌 수 있다

    def test_expedition_leaves_and_returns_with_loot(self):
        game = Game()
        kai = person_index(game, "카이")
        game.wake(kai)
        self.assertIn(("잔해", kai), game.trips())          # 지형 4개는 처음부터 갈 수 있다
        game.finish_day(trip=("잔해", kai, ["비상식량"]))   # 저녁에 꾸려서
        game.next_day()
        self.assertNotIn("카이", [p.name for p in game.people_in("함교")])   # 다음 날엔 방에 없다
        self.assertEqual(game.trips(), [])              # 한 번에 한 팀만
        parts = game.parts
        with patch("game.random.Random") as fake:
            fake.return_value.randint.return_value = 100
            fake.return_value.shuffle = lambda items: None
            end_day(game)                               # 잔해는 1일 거리
        self.assertIsNone(game.trip)                    # 돌아왔다
        self.assertGreater(game.parts, parts)

    def test_condition_raises_risk(self):
        game = Game()
        kai = person_index(game, "카이")
        game.wake(kai)                                  # 후유증 중
        groggy = game.trip_risk(kai, "평원")
        game.crew[kai].recovery = 0
        fresh = game.trip_risk(kai, "평원")
        game.crew[kai].hungry = 1
        self.assertEqual(groggy, fresh + 10)
        self.assertEqual(game.trip_risk(kai, "평원"), fresh + 10)

    def test_expert_and_survey_halve_risk(self):
        game = Game()
        mira, jack = person_index(game, "미라"), person_index(game, "잭")
        for index in (mira, jack):
            game.wake(index)
            game.crew[index].recovery = 0
        self.assertEqual(game.trip_risk(mira, "평원"), game.trip_risk(jack, "평원") // 2)
        before = game.trip_risk(jack, "평원")
        game.surveyed["평원"] = 3
        self.assertEqual(game.trip_risk(jack, "평원"), before // 2)

    def test_flare_only_helps_in_dark_places(self):
        game = Game()
        jack = person_index(game, "잭")
        game.wake(jack)
        self.assertLess(game.trip_risk(jack, "동굴", ["조명탄"]), game.trip_risk(jack, "동굴"))
        self.assertEqual(game.trip_risk(jack, "평원", ["조명탄"]), game.trip_risk(jack, "평원"))

    def test_gear_slots_and_costs(self):
        game = Game()
        game.wake(person_index(game, "잭"))
        self.assertEqual(game.gear_slots(), 1)
        self.assertFalse(game.gear_ok("동굴", ["비상식량", "공구"], 50))     # 칸이 하나뿐
        game.wake(person_index(game, "마르코"))
        self.assertEqual(game.gear_slots(), 2)          # 마르코가 짐을 꾸려 준다
        self.assertTrue(game.gear_ok("동굴", ["비상식량", "공구"], 50))
        self.assertFalse(game.gear_ok("동굴", ["비상식량"], 1))             # 동굴 2일치 식량이 모자람

    def test_emil_softens_accident_damage(self):
        for emil_awake, expected in ((False, 3), (True, 4)):
            game = Game()
            game.power = 40
            jack = person_index(game, "잭")
            game.wake(jack)
            if emil_awake:
                game.wake(person_index(game, "에밀"))
            game.send(jack, "평원", ["비상식량"])
            with patch("game.random.Random") as fake:
                fake.return_value.randint.return_value = 12  # 사고(작은 사고)가 나는 굴림
                fake.return_value.shuffle = lambda items: None
                game.finish_day()
            # 작은 사고는 체력 -2, 에밀이 있으면 -1 (그리고 그날 밤 에밀이 가장 다친 사람을 +1 치료할 수도 있다)
            self.assertLessEqual(game.crew[jack].hp, expected + (1 if emil_awake else 0))
            self.assertEqual(game.crew[jack].hp >= 4, emil_awake)


class EndingTests(unittest.TestCase):
    def _ready_to_launch(self):
        game = Game()
        game.wake(person_index(game, "도윤"))
        game.engine = 12
        return game

    def test_launch_needs_finished_engine(self):
        game = Game()
        game.wake(0)
        self.assertFalse(game.can_launch())
        game.engine = 12
        self.assertTrue(game.can_launch())

    def test_launch_endings_depend_on_lost_crew(self):
        game = self._ready_to_launch()
        self.assertTrue(game.launch())
        self.assertEqual((game.phase, game.ending), ("end", "escape_all"))
        game = self._ready_to_launch()
        game.find("잭").dead = True
        game.launch()
        self.assertEqual(game.ending, "escape_some")
        game = self._ready_to_launch()
        for name in ("잭", "카이", "미라"):
            game.find(name).dead = True
        game.launch()
        self.assertEqual(game.ending, "escape_few")

    def test_crew_out_on_expedition_is_left_behind(self):
        game = self._ready_to_launch()
        game.wake(person_index(game, "잭"))
        game.send(person_index(game, "잭"), "평원", ["비상식량"])
        self.assertEqual([p.name for p in game.lost_crew()], ["잭"])
        game.launch()
        self.assertEqual(game.ending, "escape_some")

    def test_storm_on_day_thirty_without_launch(self):
        game = Game()
        for _ in range(30):
            end_day(game)
        self.assertEqual((game.phase, game.ending), ("end", "storm"))

    def test_launch_from_bridge_shows_ending(self):
        with TemporaryDirectory() as folder:
            app = Controller(lambda lines: lines, Path(folder) / "save.json")
            game = app.game
            game.wake(person_index(game, "도윤"))
            game.engine = 12
            app.screen, app.room_index = "room", ROOMS.index("함교")
            app.handle("confirm")                       # 함교에서 A → 출발할까요?
            self.assertEqual(app.screen, "launch")
            app.handle("confirm")                       # 예
            self.assertEqual(app.screen, "dialogue")    # 엔딩 장면
            while app.screen == "dialogue":
                app.handle("confirm")
            self.assertEqual(app.screen, "end")
            app.handle("confirm")
            self.assertEqual(app.screen, "title")


class TalkTests(unittest.TestCase):
    def test_chat_raises_affinity_once_a_day(self):
        game = Game()
        kai = game.find("카이")
        game.wake(person_index(game, "카이"))
        lines = game.chat(kai)
        self.assertEqual(lines[0][0], "카이")
        game.chat(kai)                                  # 같은 날 두 번째는 오르지 않는다
        self.assertEqual(kai.affinity, 6)
        end_day(game)
        game.chat(kai)
        self.assertEqual(kai.affinity, 7)

    def test_order_works_every_night_with_cost(self):
        game = Game()
        doyun = game.find("도윤")
        game.wake(person_index(game, "도윤"))
        doyun.recovery = 0
        game.set_order(doyun, "doyun_overtime")         # 밤새 수리해: 엔진 +2, 체력 -1
        game.finish_day()
        self.assertEqual(game.engine, 4 + 2)            # 평소 수리 4 + 지시 2
        self.assertEqual(doyun.hp, 4)

    def test_guard_order_stops_raid_and_is_forgotten_when_cleared(self):
        game = Game()
        game.power = game.food = 100
        jack = game.find("잭")
        game.wake(person_index(game, "잭"))             # 후유증 중이라 원래는 식량 -1
        game.set_order(jack, "jack_guard")
        self.assertTrue(game.memory.knows("경계_강화"))
        game.day = 5
        game.finish_day()
        self.assertIn("위험 · creature: 식량 -0", game.report)
        game.set_order(jack, "")
        self.assertFalse(game.memory.knows("경계_강화"))

    def test_sleeping_clears_order(self):
        game = Game()
        index = person_index(game, "잭")
        game.wake(index)
        game.set_order(game.crew[index], "jack_guard")
        game.hibernate(index)
        self.assertEqual(game.crew[index].order, "")
        self.assertFalse(game.memory.knows("경계_강화"))

    def test_talk_screen_flow(self):
        with TemporaryDirectory() as folder:
            app = Controller(lambda lines: lines, Path(folder) / "save.json")
            game = app.game
            game.wake(person_index(game, "잭"))
            game.wake(person_index(game, "소피아"))     # 둘 다 에어록
            app.screen, app.room_index = "room", ROOMS.index("에어록")
            app.handle("confirm")                       # 사람이 있으니 말 걸기
            self.assertEqual(app.screen, "talk")
            self.assertEqual(app.talk_with, ["잭", "소피아"])
            self.assertEqual(app.talk_items(), ["chat", "order", "look"])
            app.handle("right")                         # 소피아로 (지시가 없어서 메뉴가 둘)
            self.assertEqual(app.talk_items(), ["chat", "look"])
            app.handle("left")                          # 다시 잭
            app.handle("down")
            app.handle("confirm")                       # 지시한다
            self.assertEqual(app.screen, "orders")
            app.handle("confirm")                       # 경계를 강화해
            self.assertEqual(game.find("잭").order, "jack_guard")
            while app.screen == "dialogue":
                app.handle("confirm")
            self.assertEqual(app.screen, "talk")
            app.handle("cancel")
            self.assertEqual(app.screen, "room")

    def test_empty_room_still_shows_facility(self):
        with TemporaryDirectory() as folder:
            app = Controller(lambda lines: lines, Path(folder) / "save.json")
            app.screen, app.room_index = "room", ROOMS.index("선실")
            app.handle("confirm")
            self.assertEqual(app.screen, "dialogue")
            self.assertEqual(app.pages[0][0], "시설 안내")


class MemoryTests(unittest.TestCase):
    def test_welded_hatch_stops_the_raid(self):
        game = Game()
        game.power = game.food = 100
        game.memory.remember("해치_용접", 3)               # 3일째 '해치 밖의 소리'에서 용접을 골랐다고 치자
        game.day = 5
        lines = game.finish_day()
        self.assertIn("위험 · creature: 식량 -0", game.report)
        self.assertIn("용접", lines[0][1])
        self.assertTrue(game.memory.knows("침입_막음"))

    def test_choice_remembers_and_later_event_needs_it(self):
        later = dict(TEST_EVENT, id="test_later", who=["카이"], gather=False, **{"if": ["test_fact"]})
        with test_event(later):
            game = Game()
            game.wake(person_index(game, "카이"))
            game.pick_events()
            self.assertEqual(game.today, [])            # 아직 기억이 없어서 안 일어난다
            game.memory.remember("test_fact", 1)
            game.pick_events()
            self.assertEqual(game.today, ["test_later"])

    def test_resolve_writes_memory(self):
        event = dict(TEST_EVENT, choices=[{"text": "기억할 선택", "remember": ["test_fact"]},
                                          {"text": "기억이 있어야 보이는 선택", "if": ["test_fact"]}])
        with test_event(event):
            game = Game()
            game.wake(person_index(game, "도윤"))
            game.wake(person_index(game, "카이"))
            game.pick_events()
            self.assertEqual(len(game.choices("test_quarrel")), 1)
            game.resolve("test_quarrel", 0)
            self.assertTrue(game.memory.knows("test_fact"))
            self.assertEqual(len(game.choices("test_quarrel")), 2)


class EventTests(unittest.TestCase):
    def test_event_gathers_people_and_blocks_evening(self):
        with test_event():
            game = Game()
            game.wake(person_index(game, "도윤"))
            game.wake(person_index(game, "카이"))
            game.pick_events()
            self.assertEqual(game.today, ["test_quarrel"])
            # 카이가 자기 방(함교)을 떠나 수리실에 모였다.
            self.assertEqual({p.name for p in game.people_in("수리실")}, {"도윤", "카이"})
            self.assertEqual(game.event_in("수리실"), "test_quarrel")
            self.assertEqual(game.finish_day(), [])         # 해결 전에는 정산 안 됨
            self.assertEqual(game.phase, "day")

    def test_choice_needs_person_and_applies_effects(self):
        with test_event():
            game = Game()
            game.wake(person_index(game, "도윤"))
            game.wake(person_index(game, "카이"))
            game.pick_events()
            self.assertEqual(len(game.choices("test_quarrel")), 2)   # 레아가 없어서 2개
            parts = game.parts
            result = game.resolve("test_quarrel", 0)
            self.assertEqual(game.parts, parts - 1)
            self.assertEqual(result, [["도윤", "고마워요."]])
            self.assertIsNone(game.event_in("수리실"))
            game.finish_day()
            self.assertEqual(game.phase, "report")

    def test_without_gather_people_stay_home(self):
        alone = dict(TEST_EVENT, id="test_signal", room="함교", who=["카이"], gather=False)
        with test_event(alone):
            game = Game()
            game.wake(person_index(game, "카이"))
            game.pick_events()
            self.assertEqual([p.name for p in game.people_in("함교")], ["카이"])
            self.assertEqual(game.event_in("함교"), "test_signal")

    def test_story_events_are_well_formed(self):
        for event in STORY["events"]:
            with self.subTest(event=event["id"]):
                self.assertIn(event["room"], ROOMS)
                self.assertTrue(event["scene"] and event["choices"])
                self.assertTrue(set(event["who"]) <= set(game_module.HOME))
                for choice in event["choices"]:
                    self.assertTrue(set(choice.get("effects", {})) <= {"food", "power", "parts", "engine"})

    def test_same_event_happens_once(self):
        with test_event():
            game = Game()
            game.wake(person_index(game, "도윤"))
            game.wake(person_index(game, "카이"))
            game.pick_events()
            game.resolve("test_quarrel", 1)
            end_day(game)
            self.assertEqual(game.today, [])


class DeathAndStoryTests(unittest.TestCase):
    def _trip(self, name, land, gear, roll):
        game = Game()
        game.food = game.parts = game.power = 50
        index = person_index(game, name)
        game.wake(index)
        game.crew[index].recovery = 0
        game.send(index, land, gear)
        with patch("game.random.Random") as fake:
            fake.return_value.randint.return_value = roll
            fake.return_value.shuffle = lambda items: None
            for _ in range(TERRAINS[land].days):
                game.finish_day()
                if game.trip:
                    game.next_day()
        return game, game.crew[index]

    def test_worst_accident_is_death_and_tool_is_lost(self):
        game, jack = self._trip("잭", "동굴", ["공구"], roll=1)
        self.assertTrue(jack.dead)
        self.assertFalse(game.has_tool)
        self.assertIn("캡슐은 비어", game.wake(person_index(game, "잭")))

    def test_tool_brings_more_parts(self):
        with_tool, _ = self._trip("잭", "잔해", ["공구"], roll=100)
        without, _ = self._trip("잭", "잔해", ["비상식량"], roll=100)
        self.assertEqual(with_tool.parts - without.parts, 2)

    def test_no_rations_costs_hp(self):
        _, jack = self._trip("잭", "평원", [], roll=100)
        self.assertEqual(jack.hp, 4)

    def test_return_story_shows_next_morning(self):
        land = TERRAINS["잔해"]
        saved, land.story = land.story, {"ok": [["{이름}", "{이름}이 돌아왔다."]]}
        try:
            with TemporaryDirectory() as folder:
                app = Controller(lambda lines: lines, Path(folder) / "save.json")
                game = app.game
                kai = person_index(game, "카이")
                game.wake(kai)
                game.send(kai, "잔해", ["비상식량"])
                with patch("game.random.Random") as fake:
                    fake.return_value.randint.return_value = 100
                    fake.return_value.shuffle = lambda items: None
                    game.finish_day()
                app.screen = "report"
                app.handle("confirm")                   # 다음 날 아침
                self.assertEqual(app.screen, "dialogue")
                self.assertEqual(app.pages, [["카이", "카이이 돌아왔다."]])
        finally:
            land.story = saved


class EveningTests(unittest.TestCase):
    def test_starvation_weakens_then_kills(self):
        game = Game()
        mira = person_index(game, "미라")
        game.wake(mira)
        game.crew[mira].recovery = 0
        work = []
        for day in range(5):
            game.finish_day(fed=[])                     # 아무도 안 먹인다
            work.append(next((line for line in game.report if line.startswith("미라 ·")), ""))
            game.next_day()
        # 체력 5 → 4 → 3 → 2(절반) → 1(못 함) → 0(사망)
        self.assertEqual(work[:3], ["미라 · 식량 +6"] * 3)
        self.assertEqual(work[3], "미라 · 식량 +3")
        self.assertEqual(work[4], "미라 · 몸이 너무 약해 일을 못 함")
        self.assertTrue(game.crew[mira].dead)

    def test_eating_resets_hunger_and_uses_food(self):
        game = Game()
        game.wake(0)
        game.wake(1)
        food = game.food
        game.finish_day(fed=["레아"])
        self.assertEqual(game.food, food - 1)              # 레아 한 명만 먹었다
        self.assertEqual(game.crew[0].hungry, 0)
        self.assertEqual(game.crew[1].hungry, 1)

    def test_cannot_feed_more_than_food(self):
        with TemporaryDirectory() as folder:
            app = Controller(lambda lines: lines, Path(folder) / "save.json")
            game = app.game
            game.power = 40
            for index in range(3):
                game.wake(index)
            game.food = 2
            app.screen = "room"
            app.handle("cancel")
            app.handle("confirm")                       # 저녁 화면
            self.assertEqual(len(app.fed), 2)           # 기본값: 되는 만큼만
            app.cursor = [0, 2]                         # 세 번째 얼굴(못 먹는 중)
            app.handle("confirm")
            self.assertEqual(len(app.fed), 2)

    def test_evening_icons_send_trip(self):
        with TemporaryDirectory() as folder:
            app = Controller(lambda lines: lines, Path(folder) / "save.json")
            game = app.game
            jack = person_index(game, "잭")
            game.wake(jack)
            app.screen = "room"
            app.handle("cancel")
            app.handle("confirm")
            rows = app.evening_rows()
            self.assertEqual(rows[app.cursor[0]][0], "bottom")   # 커서는 맨 아래 달(밤으로)
            app.handle("up")                            # 지형 줄
            self.assertEqual(rows[app.cursor[0]][0], "land")
            app.handle("right")                         # 안 보냄 → 산악 (맨 끝에서 처음으로)
            self.assertEqual(app.trip_choice(), ("산악", jack, []))
            app.handle("right")                         # 동굴
            rows = app.evening_rows()
            self.assertIn(("who", ["who"]), rows)       # 지형을 고르면 '보낼 사람' 줄이 생긴다
            app.cursor = [len(rows) - 1, 0]             # 장비: 비상식량
            app.handle("confirm")
            self.assertEqual(app.gear, ["비상식량"])
            food = game.food
            app.cursor = [len(rows) - 1, len(rows[-1][1]) - 1]   # 달
            app.handle("confirm")
            self.assertEqual((game.trip.member, game.trip.days_left, game.trip.gear), ("잭", 2, ["비상식량"]))
            self.assertEqual(game.food, food - 1 - 2)   # 잭의 저녁 1 + 비상식량 2일치


class HpAffinityTests(unittest.TestCase):
    def test_hunger_costs_hp_and_affinity(self):
        game = Game()
        game.wake(0)
        game.finish_day(fed=[])
        person = game.crew[0]
        self.assertEqual((person.hp, person.affinity), (4, 4))

    def test_hp_recovers_after_two_fed_days(self):
        game = Game()
        jack = game.find("잭")
        game.wake(person_index(game, "잭"))
        jack.hp = 3
        end_day(game)
        self.assertEqual(jack.hp, 3)                        # 하루 먹음: 아직
        end_day(game)
        self.assertEqual(jack.hp, 4)                        # 이틀 먹음: +1

    def test_close_person_speeds_recovery(self):
        for emil_awake, expected in ((False, 3), (True, 4)):
            game = Game()
            mira = game.find("미라")
            game.wake(person_index(game, "미라"))
            if emil_awake:
                game.wake(person_index(game, "에밀"))       # 미라의 연인 (에밀은 치료도 한다)
            mira.hp = 3
            end_day(game)
            self.assertGreaterEqual(mira.hp, expected)

    def test_lea_lifts_lowest_affinity(self):
        game = Game()
        game.wake(person_index(game, "레아"))
        game.wake(person_index(game, "잭"))
        game.find("잭").affinity = 2
        end_day(game)
        self.assertEqual(game.find("잭").affinity, 3)

    def test_low_hp_halves_work_and_one_heart_stops(self):
        game = Game()
        mira = game.find("미라")
        game.wake(person_index(game, "미라"))
        mira.recovery = 0
        mira.hp = 2
        game.finish_day()
        self.assertIn("미라 · 식량 +3", game.report)
        game.next_day()
        mira.hp = 1
        game.finish_day()
        self.assertIn("미라 · 몸이 너무 약해 일을 못 함", game.report)

    def test_death_lowers_everyone_affinity_close_more(self):
        game = Game()
        game.food = 100
        for name in ("미라", "에밀", "카이"):
            game.wake(person_index(game, name))
        game.find("미라").hp = 1
        game.finish_day(fed=["에밀", "카이"])               # 미라가 굶어 죽는다
        self.assertTrue(game.find("미라").dead)
        self.assertEqual(game.find("카이").affinity, 4)
        self.assertEqual(game.find("에밀").affinity, 3)     # 연인은 한 번 더

    def test_event_choice_changes_affinity_and_hp(self):
        event = dict(TEST_EVENT, choices=[{"text": "도윤 편", "affinity": {"도윤": 1, "카이": -1}, "hp": {"모두": -1}}])
        with test_event(event):
            game = Game()
            game.wake(person_index(game, "도윤"))
            game.wake(person_index(game, "카이"))
            game.pick_events()
            game.resolve("test_quarrel", 0)
            self.assertEqual((game.find("도윤").affinity, game.find("카이").affinity), (6, 4))
            self.assertEqual(game.find("카이").hp, 4)

    def test_personal_event_needs_affinity(self):
        event = dict(TEST_EVENT, id="test_personal", who=["도윤"], affinity_min={"도윤": 8})
        with test_event(event):
            game = Game()
            game.wake(person_index(game, "도윤"))
            game.pick_events()
            self.assertEqual(game.today, [])
            game.find("도윤").affinity = 8
            game.pick_events()
            self.assertEqual(game.today, ["test_personal"])

    def test_low_average_affinity_leads_to_vote(self):
        with test_event(dict(TEST_EVENT, id="test_never", who=["잭"])):   # 실제 사건이 끼어들지 않게
            game = Game()
            game.food = 100
            for index in (1, 2, 3):                         # 레아(다독임) 없이
                game.wake(index)
                game.crew[index].affinity = 3
            game.finish_day()                               # 1밤째: 경고
            self.assertTrue(any("투표까지" in line for line in game.report))
            game.next_day()
            end_day(game)                                   # 2밤째: 경고
            game.finish_day()                               # 3밤째: 투표
            self.assertEqual(game.ending, "vote")
            game.next_day()
            self.assertEqual(game.phase, "end")


class InputAndFlowTests(unittest.TestCase):
    def test_debounce_repeat_and_single_confirmation(self):
        buttons = Buttons()
        self.assertEqual(buttons.update({"confirm", "right"}, 0), [])
        self.assertEqual(buttons.update(set(), 0.01), [])
        self.assertEqual(buttons.update({"confirm", "right"}, 0.02), [])
        self.assertEqual(buttons.update({"confirm", "right"}, 0.05), ["right", "confirm"])
        self.assertEqual(buttons.update({"confirm", "right"}, 0.1), [])
        self.assertEqual(buttons.update({"confirm", "right"}, 0.41), ["right"])

    def test_wake_in_pods_then_end_day_and_continue(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "save.json"
            app = Controller(lambda lines: lines, path)
            app.handle("confirm")                       # 타이틀 → 새로 시작
            while app.screen == "dialogue":
                app.handle("confirm")
            self.assertEqual((app.screen, ROOMS[app.room_index]), ("room", "동면실"))
            app.handle("confirm")                       # 동면실에서 A → 캡슐 고르기
            self.assertEqual(app.screen, "pods")
            app.handle("confirm")                       # 0번(레아) 깨우기
            self.assertTrue(app.game.crew[0].awake)
            app.handle("confirm")                       # 노아의 안내 넘기기
            app.handle("cancel")                        # 방으로
            app.handle("cancel")                        # B → 하루를 마칠까요?
            self.assertEqual(app.screen, "confirm")
            app.handle("cancel")                        # 아니요 → 방
            self.assertEqual(app.screen, "room")
            app.handle("cancel")
            app.handle("confirm")                       # 예 → 저녁 화면
            self.assertEqual(app.screen, "evening")
            row, col = app.cursor
            self.assertEqual(app.evening_rows()[row][1][col], "night")   # 커서는 달(밤으로)
            app.handle("confirm")                       # 밤으로
            self.assertEqual(app.screen, "report")
            self.assertTrue(path.exists())
            other = Controller(lambda lines: lines, path)
            other.handle("down")                        # 새로 시작 → 이어서 하기
            other.handle("confirm")                     # 이어서 하기
            self.assertEqual(other.screen, "report")
            other.handle("confirm")
            self.assertEqual(other.screen, "room")
            self.assertEqual(other.game.day, 2)

    def test_tutorial_is_in_title_menu(self):
        with TemporaryDirectory() as folder:
            app = Controller(lambda lines: lines, Path(folder) / "save.json")
            self.assertEqual(app.title_items(), ["new", "help"])
            app.handle("down")
            app.handle("confirm")                       # 조작 안내
            self.assertEqual(app.pages, STORY["tutorial"])
            while app.screen == "dialogue":
                app.handle("confirm")
            self.assertEqual(app.screen, "title")       # 다 읽으면 타이틀로 돌아온다

    def test_look_around_wraps_through_seven_rooms(self):
        with TemporaryDirectory() as folder:
            app = Controller(lambda lines: lines, Path(folder) / "save.json")
            app.screen, app.room_index, app.look = "room", 0, 0
            app.handle("left")                          # 첫 방 왼쪽 끝 → 마지막 방 오른쪽
            self.assertEqual((ROOMS[app.room_index], app.look), ("에어록", 1))
            app.handle("right")                         # 다시 첫 방으로
            self.assertEqual((ROOMS[app.room_index], app.look), ("함교", 0))
            for _ in range(2 * len(ROOMS)):
                app.handle("right")
            self.assertEqual((app.room_index, app.look), (0, 0))   # 한 바퀴

    def test_event_must_be_resolved_before_evening(self):
        with test_event(), TemporaryDirectory() as folder:
            app = Controller(lambda lines: lines, Path(folder) / "save.json")
            game = app.game
            game.wake(person_index(game, "도윤"))
            game.wake(person_index(game, "카이"))
            game.pick_events()
            app.screen, app.room_index = "room", ROOMS.index("수리실")
            app.handle("cancel")                        # B → 사건이 남아서 넘어가지 않는다
            self.assertEqual(app.screen, "room")
            self.assertIn("수리실", app.message)
            app.handle("confirm")                       # 사건 장면
            self.assertEqual(app.screen, "dialogue")
            app.handle("confirm")                       # 장면 다 읽으면 선택지
            self.assertEqual(app.screen, "choice")
            app.handle("down")
            app.handle("confirm")                       # 카이 편
            self.assertEqual(app.screen, "room")        # 결과 대사가 없으면 바로 방으로
            self.assertEqual(game.open_events(), [])


if __name__ == "__main__":
    unittest.main()
