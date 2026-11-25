"""에셋을 넣어도 게임 화면과 기본 테스트가 정상인지 확인한다 (GPIO 없이 실행 가능)."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from controller import Controller
from game import ROOMS
from screen import Renderer, SIZE


class AssetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.renderer = Renderer()

    def test_room_images_and_title_are_loaded(self):
        self.assertEqual(set(self.renderer.art), set(ROOMS))
        self.assertIsNotNone(self.renderer.title_art)

    def test_selected_sprites_are_available(self):
        self.assertTrue({"capsule_closed", "capsule_open", "box", "alert"}.issubset(self.renderer.sprites))
        self.assertTrue(all(sprite.mode == "RGBA" for sprite in self.renderer.sprites.values()))

    def test_all_rooms_render_without_lcd(self):
        # 하드웨어를 연결하지 않고도 PIL 이미지를 만들 수 있어야 한다.
        with TemporaryDirectory() as folder:
            app = Controller(self.renderer.paginate, Path(folder) / "save.json")
            app.screen = "room"
            for i, name in enumerate(ROOMS):
                with self.subTest(room=name):
                    app.room_index = i
                    image = self.renderer.draw(app)
                    self.assertEqual(image.size, (SIZE, SIZE))
                    self.assertEqual(image.mode, "RGB")

    def test_room_fills_whole_screen_at_every_look(self):
        # 방 그림은 화면보다 넓고, 어느 위치를 봐도 240×240 한 장이 나온다.
        with TemporaryDirectory() as folder:
            app = Controller(self.renderer.paginate, Path(folder) / "save.json")
            for room in ROOMS:
                self.assertGreater(self.renderer.art[room].width, SIZE)
                self.assertEqual(self.renderer.art[room].height, SIZE)
            for look in (0, 0.5, 1):
                image = self.renderer.room(app.game, 5, look)
                self.assertEqual(image.size, (SIZE, SIZE))
            left = self.renderer.room(app.game, 5, 0)
            right = self.renderer.room(app.game, 5, 1)
            self.assertNotEqual(left.tobytes(), right.tobytes())
            app.screen, app.room_index, app.look = "room", 1, 1
            app.handle("right")
            frames = self.renderer.moving_frames(app, 1, 1, self.renderer.room(app.game, 1, 1), 4)
            self.assertEqual(len(frames), 4)

    def test_each_crew_has_full_body_art(self):
        self.assertEqual(len(self.renderer.crew_art), 8)
        for name, art in self.renderer.crew_art.items():
            self.assertTrue(70 <= art.height <= 100, name)     # 방 가구에 맞는 키

    def test_dialogue_shows_portrait_for_people(self):
        self.assertIn(("노아", "기본"), self.renderer.portraits)
        faces = {face for (name, face) in self.renderer.portraits}
        self.assertEqual(faces, {"기본", "기쁨", "슬픔", "화남"})
        self.assertEqual(len({name for (name, face) in self.renderer.portraits}), 9)   # 선원 8명 + 노아
        with TemporaryDirectory() as folder:
            app = Controller(self.renderer.paginate, Path(folder) / "save.json")
            kai = app.game.find("카이")
            happy = self.renderer.portrait(app.game, "카이")
            kai.affinity = 0                                      # 호감도 바닥 → 화난 얼굴
            self.assertIsNot(self.renderer.portrait(app.game, "카이"), happy)
        with TemporaryDirectory() as folder:
            app = Controller(self.renderer.paginate, Path(folder) / "save.json")
            app.dialogue([["레아", "확인했습니다."], ["조작 안내", "설명입니다."]], "room")
            self.assertEqual(self.renderer.draw(app).size, (SIZE, SIZE))
            app.handle("confirm")
            self.assertEqual(self.renderer.draw(app).size, (SIZE, SIZE))

    def test_title_pods_and_menu_render(self):
        with TemporaryDirectory() as folder:
            app = Controller(self.renderer.paginate, Path(folder) / "save.json")
            self.assertEqual(self.renderer.draw(app).size, (SIZE, SIZE))
            app.start()
            self.assertEqual(self.renderer.draw(app).mode, "RGB")
            for screen in ("pods", "launch"):
                app.screen = screen
                self.assertEqual(self.renderer.draw(app).size, (SIZE, SIZE))
