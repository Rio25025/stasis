"""화면과 입력 흐름 시험: 버튼을 눌러 화면이 바뀌고, 모든 화면이 240×240으로 그려지는지."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from controller import Controller
from diary import DIARY, Diary, attach, fill, join_names
from game import EVENTS, ROOMS, THREATS, Game
from screen import Renderer
from views.diary_view import MAX_LINES

RENDERER = Renderer()


def new_app(folder):
    return Controller(RENDERER.paginate, Path(folder) / "save.json")


class FlowTests(unittest.TestCase):
    def test_one_full_day_by_buttons(self):
        with TemporaryDirectory() as folder:
            app = new_app(folder)
            app.handle("confirm")                       # 새로 시작 → 프롤로그
            while app.screen == "dialogue":
                app.handle("confirm")
            self.assertEqual((app.screen, ROOMS[app.room_index]), ("room", "동면실"))
            app.handle("confirm")                       # 캡슐
            app.cursor = 2
            app.handle("confirm")                       # 도윤 깨우기
            self.assertTrue(app.game.find("도윤").awake)
            app.handle("confirm")
            app.handle("cancel")
            app.handle("right")
            app.handle("right")                         # 수리실
            app.handle("confirm")                       # 도윤에게 지시 메뉴
            self.assertEqual(app.screen, "orders")
            RENDERER.draw(app)
            app.handle("confirm")                       # 밤새 수리해
            self.assertEqual(app.game.find("도윤").order, "doyun_overtime")
            while app.screen == "dialogue":
                app.handle("confirm")
            app.handle("cancel")                        # 하루 마칠까?
            app.handle("confirm")                       # 저녁
            self.assertEqual(app.screen, "evening")
            RENDERER.draw(app)
            app.handle("confirm")                       # 달 = 밤으로
            while app.screen == "dialogue":
                app.handle("confirm")
            self.assertEqual(app.screen, "report")
            self.assertTrue(Path(folder, "save.json").exists())
            RENDERER.draw(app)
            app.handle("confirm")                       # 아침 일지
            self.assertEqual(app.screen, "diary")
            while app.screen == "diary":
                RENDERER.draw(app)
                app.handle("confirm")
            self.assertEqual((app.screen, app.game.day), ("room", 2))

    def test_every_room_and_screen_draws(self):
        with TemporaryDirectory() as folder:
            app = new_app(folder)
            for person in app.game.crew:
                person.awake = True
            app.game.today = ["last_part"]
            for screen in ("title", "room", "pods", "confirm", "launch", "evening", "report", "end"):
                app.screen, app.cursor = screen, ([0, 0] if screen == "evening" else 0)
                for number in range(len(ROOMS)):
                    app.room_index = number
                    self.assertEqual(RENDERER.draw(app).size, (240, 240))
            app.event_id, app.screen = "last_part", "choice"
            RENDERER.draw(app)

    def test_cannot_end_day_with_open_event(self):
        with TemporaryDirectory() as folder:
            app = new_app(folder)
            app.game.wake(1)
            app.game.today, app.screen = ["signal"], "room"
            app.handle("cancel")
            self.assertEqual((app.screen, app.message), ("room", "!"))

    def test_scenes_load(self):
        scene_dir = Path(__file__).resolve().parent.parent / "scenes"
        for path in sorted(scene_dir.glob("*.json")):
            with self.subTest(scene=path.name):
                Game.load(path)

    def test_no_art_is_missing(self):
        self.assertEqual(RENDERER.missing_art, [])


class DiaryTests(unittest.TestCase):
    def test_particles(self):
        self.assertEqual((attach("도윤", "이"), attach("레아", "이"), attach("잭", "을")), ("도윤이", "레아가", "잭을"))
        self.assertEqual(join_names(["레아", "미라", "카이"]), "레아, 미라와 카이")
        self.assertEqual(fill("{이름이} {지형}에서 {남은날}일", ["카이"], "동굴", 5), "카이가 동굴에서 5일")

    def test_every_text_fits_one_page(self):
        texts = [t for variants in DIARY["pages"].values() for t in variants]
        texts += [e.omen for e in EVENTS.values()] + [o["text"] for t in THREATS.values() for o in t.omens]
        for text in texts:
            self.assertLessEqual(len(RENDERER.wrap(fill(text, ["소피아"], "산악", 10), 196)), MAX_LINES, text)

    def test_pages_in_order_with_omen_last(self):
        game = Game()
        game.day, game.today = 9, ["signal"]
        pages = Diary(game).write([["trip_hurt", "잭", "동굴"], ["death", "카이", ""]])
        self.assertEqual([p["icon"] for p in pages], ["해골", "금간하트", "!"])
        self.assertEqual(Diary(game).write([])[-1]["icon"], "!")
        game.today = []
        self.assertIn(Diary(game).write([])[0]["text"], DIARY["pages"]["quiet"])


if __name__ == "__main__":
    unittest.main()
