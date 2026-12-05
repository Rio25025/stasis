"""화면과 입력 흐름 시험: 버튼을 눌러 화면이 바뀌고, 모든 화면이 240×240으로 그려지는지."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from controller import MOON, Controller
from diary import DIARY, fill
from game import DEADLINE, EVENTS, Game
from screen import Renderer
from views.journal_view import MAX_LINES

RENDERER = Renderer()


class FlowTests(unittest.TestCase):
    def test_first_two_days_by_buttons(self):
        with TemporaryDirectory() as folder:
            app = Controller(RENDERER.paginate, Path(folder) / "save.json")
            RENDERER.draw(app)
            app.handle("confirm")                       # 새로 시작 → 프롤로그
            self.assertEqual(app.screen, "journal")
            while app.screen == "journal":
                RENDERER.draw(app)
                app.handle("confirm")
            self.assertEqual(app.screen, "ration")
            self.assertEqual(app.cursor, MOON)
            RENDERER.draw(app)
            app.cursor = 0
            app.handle("confirm")                       # 카이 굶기기
            self.assertNotIn("카이", app.fed)
            app.cursor = MOON
            app.handle("confirm")                       # 밤으로 → 2일 차 아침
            self.assertTrue(Path(folder, "save.json").exists())
            self.assertEqual(app.screen, "journal")
            self.assertEqual(app.game.day, 2)
            kinds = []
            for page in app.pages:
                kinds.append(page["kind"])
            self.assertIn("choice", kinds)              # 2일 차: 신호 사건
            while app.pages[app.page_index]["kind"] != "choice":
                app.handle("confirm")
            RENDERER.draw(app)
            app.handle("right")                         # 선택지는 고르기 전에 못 넘긴다
            self.assertEqual(app.pages[app.page_index]["kind"], "choice")
            app.handle("confirm")                       # 첫 번째: 응답한다
            self.assertTrue(app.game.memory.knows("신호_응답"))
            while app.screen == "journal":
                RENDERER.draw(app)
                app.handle("confirm")
            self.assertEqual(app.screen, "ration")

    def test_ending_screens_draw(self):
        with TemporaryDirectory() as folder:
            app = Controller(RENDERER.paginate, Path(folder) / "save.json")
            app.game.day = DEADLINE
            app.game.find("잭").dead = True
            app.screen = "ration"
            app.fed = ["카이"]
            RENDERER.draw(app)
            app.cursor = MOON
            app.handle("confirm")
            while app.screen == "journal":
                RENDERER.draw(app)
                app.handle("confirm")
            self.assertEqual(app.screen, "end")
            self.assertEqual(RENDERER.draw(app).size, (240, 240))

    def test_scenes_load(self):
        scene_dir = Path(__file__).resolve().parent.parent / "scenes"
        files = sorted(scene_dir.glob("*.json"))
        self.assertGreater(len(files), 0)
        for path in files:
            Game.load(path)

    def test_no_art_is_missing(self):
        self.assertEqual(RENDERER.missing_art, [])

    def test_every_choice_fits_one_line(self):
        width = 226 - 28                                # 선택지 줄의 폭 (journal_view.py)
        for event_id in EVENTS:
            for choice in EVENTS[event_id].options:
                text = "> " + choice["text"]
                self.assertLessEqual(RENDERER.font.getlength(text), width, text)

    def test_every_diary_text_fits_one_page(self):
        for kind in DIARY["pages"]:
            for text in DIARY["pages"][kind]:
                lines = RENDERER.wrap(fill(text, ["소피아"], 10), 196)
                self.assertLessEqual(len(lines), MAX_LINES, text)


if __name__ == "__main__":
    unittest.main()
