"""사건(Event)과 지형(Terrain) 객체를 따로 시험한다. 게임 전체 없이도 객체 하나만으로 확인할 수 있다."""
import unittest

from event import Event
from expedition import Expedition
from journal import Journal
from memory import Memory
from threat import Threat
from crew import Crew
from game import Game
from terrain import Terrain


class EventTests(unittest.TestCase):
    def setUp(self):
        self.event = Event({
            "id": "test", "title": "시험", "room": "함교", "who": ["카이"], "day": 3,
            "scene": [["카이", "시험 장면"]],
            "choices": [{"text": "그냥 한다"}, {"text": "레아에게 맡긴다", "needs": ["레아"]}],
        })

    def test_fields_come_from_data(self):
        self.assertEqual((self.event.title, self.event.room, self.event.gather), ("시험", "함교", False))
        self.assertTrue(self.event.involves("카이"))
        self.assertFalse(self.event.involves("잭"))

    def test_can_happen_checks_day_and_people(self):
        game = Game()
        game.wake(1)                                    # 카이
        self.assertFalse(self.event.can_happen(game))   # 아직 3일이 안 됐다
        game.day = 3
        self.assertTrue(self.event.can_happen(game))

    def test_choices_hide_when_needed_person_is_missing(self):
        game = Game()
        self.assertEqual(len(self.event.choices(game)), 1)
        game.wake(0)                                    # 레아
        self.assertEqual(len(self.event.choices(game)), 2)


class TerrainTests(unittest.TestCase):
    def setUp(self):
        self.cave = Terrain({"name": "동굴", "icon": "동굴", "days": 2, "food": 1, "parts": 3,
                             "risk": 25, "expert": "도윤", "dark": True, "salvage": True})

    def test_risk_rules(self):
        doyun, jack = Crew("도윤", awake=True), Crew("잭", awake=True)
        self.assertEqual(self.cave.risk_for(jack, surveyed=False), 25)
        self.assertEqual(self.cave.risk_for(doyun, surveyed=False), 12)            # 전문가: 절반
        self.assertEqual(self.cave.risk_for(jack, surveyed=True), 12)              # ★: 절반
        self.assertEqual(self.cave.risk_for(jack, surveyed=False, gear=["조명탄"]), 10)
        jack.hungry = 1
        self.assertEqual(self.cave.risk_for(jack, surveyed=False), 35)             # 배고픔 +10

    def test_loot_rules(self):
        doyun, jack = Crew("도윤"), Crew("잭")
        self.assertEqual(self.cave.loot_for(jack, surveyed=False), (1, 3))
        self.assertEqual(self.cave.loot_for(doyun, surveyed=False), (2, 4))       # 전문가: +1씩
        self.assertEqual(self.cave.loot_for(jack, surveyed=False, gear=["공구"]), (1, 5))

    def test_story_lines_put_in_name(self):
        self.cave.story = {"ok": [["{이름}", "{이름}이 돌아왔다."]]}
        self.assertEqual(self.cave.story_lines("ok", "잭"), [["잭", "잭이 돌아왔다."]])
        self.assertEqual(self.cave.story_lines("lost", "잭"), [])


class CrewTests(unittest.TestCase):
    def test_wake_and_sleep(self):
        jack = Crew("잭")
        jack.wake()
        self.assertEqual((jack.awake, jack.recovery, jack.ready), (True, 2, False))
        jack.sleep()
        self.assertFalse(jack.awake)

    def test_hp_returns_true_only_when_dying(self):
        jack = Crew("잭")
        self.assertFalse(jack.change_hp(-2))
        self.assertTrue(jack.weak is False and jack.hp == 3)
        self.assertFalse(jack.change_hp(-1))
        self.assertTrue(jack.weak)                       # 하트 2개 이하
        self.assertTrue(jack.change_hp(-5))              # 이번에 0이 됐다 → True
        self.assertEqual(jack.hp, 0)

    def test_affinity_crossings_and_face(self):
        jack = Crew("잭")
        self.assertEqual(jack.face, "무표정")
        self.assertEqual(jack.change_affinity(-3), "low")
        self.assertEqual(jack.face, "찡그림")
        self.assertEqual(jack.change_affinity(6), "high")
        self.assertEqual(jack.face, "웃음")

    def test_close_people_come_from_story(self):
        self.assertEqual(Crew("미라").close, ["에밀"])
        self.assertEqual(Crew("카이").close, [])


class ExpeditionTests(unittest.TestCase):
    def test_days_count_down(self):
        trip = Expedition("잭", "동굴", ["비상식량"], days_left=2)
        self.assertFalse(trip.pass_day())
        self.assertTrue(trip.pass_day())                 # 이틀째에 돌아온다

    def test_damage_from_roll(self):
        self.assertEqual(Expedition.damage(roll=50, risk=30, medic_on_ship=False), 0)    # 사고 아님
        self.assertEqual(Expedition.damage(roll=20, risk=30, medic_on_ship=False), 2)    # 작은 사고
        self.assertEqual(Expedition.damage(roll=5, risk=30, medic_on_ship=False), 4)     # 큰 사고
        self.assertEqual(Expedition.damage(roll=5, risk=30, medic_on_ship=True), 3)      # 에밀이 있으면 1 덜


class JournalTests(unittest.TestCase):
    def test_write_mark_and_new_day(self):
        journal = Journal({"food": 12})
        journal.write("카이 · 전력 +6")
        journal.mark("카이", "배터리", 6)
        journal.news.append(["잭", "돌아왔다."])
        self.assertEqual(journal.marks, {"카이": [["배터리", 6]]})
        journal.new_day({"food": 10})
        self.assertEqual((journal.lines, journal.marks, journal.morning), ([], {}, {"food": 10}))
        self.assertEqual(journal.take_news(), [["잭", "돌아왔다."]])   # 이야기는 아침에 꺼낼 때까지 남아 있다
        self.assertEqual(journal.news, [])


class MemoryObjectTests(unittest.TestCase):
    def test_remember_forget_and_conditions(self):
        memory = Memory()
        memory.remember("해치_용접", day=3)
        memory.remember("해치_용접", day=7)              # 다시 기억해도 처음 날짜 그대로
        self.assertEqual(memory.days_since("해치_용접", 10), 7)
        self.assertTrue(memory.allows({"if": ["해치_용접"]}))
        self.assertFalse(memory.allows({"unless": ["해치_용접"]}))
        self.assertTrue(memory.allows({}))               # 조건이 없으면 언제나 된다
        memory.forget("해치_용접")
        self.assertFalse(memory.knows("해치_용접"))


class ThreatObjectTests(unittest.TestCase):
    def setUp(self):
        self.threat = Threat({
            "id": "test", "strike": 5,
            "clues": [{"day": 2, "room": "창고", "text": "흔적 1"}, {"day": 3, "room": "창고", "text": "흔적 2"}],
            "readers": {"잭": {"ready": "또렷하게", "recovering": "흐릿하게"}},
            "outcomes": [{"if": ["막음"], "lines": [["노아", "막았다"]]},
                         {"ready": "잭", "lines": [["잭", "물리쳤다"]]},
                         {"effects": {"food": -4}}],
        })

    def test_clues_grow_by_day_and_vanish_when_done(self):
        game = Game()
        game.day = 2
        self.assertEqual(self.threat.clues_in(game, "창고"), ["흔적 1"])
        game.day = 3
        self.assertEqual(self.threat.clues_in(game, "창고"), ["흔적 1", "흔적 2"])
        game.memory.remember(self.threat.done_fact, 5)
        self.assertEqual(self.threat.clues_in(game, "창고"), [])

    def test_outcome_order(self):
        game = Game()
        self.assertEqual(self.threat.outcome(game), {"effects": {"food": -4}})   # 아무 조건도 안 맞음
        game.wake(5)                                       # 잭 (후유증 중)
        self.assertEqual(self.threat.readings(game), [["잭", "흐릿하게"]])
        game.crew[5].recovery = 0
        self.assertEqual(self.threat.outcome(game)["lines"], [["잭", "물리쳤다"]])
        game.memory.remember("막음", 1)
        self.assertEqual(self.threat.outcome(game)["lines"], [["노아", "막았다"]])   # 맨 위 조건이 먼저


if __name__ == "__main__":
    unittest.main()
