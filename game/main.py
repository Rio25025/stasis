"""프로그램의 시작점 (식당의 주인).

    python main.py             # PC 창 (방향키, Enter = A, Esc = B)
    python main.py --bonnet    # 라즈베리파이 LCD
    python main.py --new       # 타이틀을 건너뛰고 새 게임
    python main.py --bonnet --measure   # LCD 그리기·전송 시간을 재서 터미널에 찍는다

이 파일은 규칙을 계산하지 않는다. 입력을 받아 Controller에 넘기고, Renderer가 그린 그림을 보여 준다.
"""

# [전체 흐름 한눈에]  python main.py --bonnet 을 치면
#
#   main.py   main()
#     ├─ Renderer()            screen.py   폰트·그림을 읽어 둔다 (화가)
#     ├─ Controller(...)       controller.py  안에서 Game()도 만든다 (직원 + 주방)
#     └─ run_bonnet(app, renderer, measure)   bonnet.py  여기서 끝날 때까지 돈다
#
#   bonnet.py 반복문 (10ms마다)
#     ① read_pressed(switches)     핀 상태 → ["confirm"] 같은 버튼 이름 (날것)
#     ② buttons.update(...)        inputs.py  떨림을 거르고 새로 눌린 것만
#     ③ app.handle(action)         controller.py  지금 화면 담당 함수 → 필요하면 app.game(game.py)에 규칙을 묻는다
#     ④ renderer.draw(app)         screen.py → views/  app 상태를 보고 240×240 그림 한 장
#     ⑤ display.image(frame)       Joystick.py의 LCD로 SPI 전송 (그림이 바뀌었을 때만)

import argparse
from pathlib import Path
from time import monotonic

from controller import Controller
from inputs import Buttons
from screen import Renderer

# 어느 폴더에서 실행해도 같은 저장 파일을 쓰도록 main.py가 있는 폴더를 기준으로 한다.
SAVE_PATH = Path(__file__).resolve().parent / "save.json"
# PC 키 이름 → 게임 버튼 이름
KEYS = {
    "Up": "up", "Down": "down", "Left": "left", "Right": "right",
    "Return": "confirm", "space": "confirm", "Escape": "cancel", "BackSpace": "cancel",
}


def run_desktop(app, renderer, scale=2):
    """PC용 창. 240×240 그림을 scale배로 키워 보여 주고, 16ms마다 키보드를 읽는다.
    영상으로 찍을 땐 --scale 3 (720×720)이나 4 (960×960)로 크게 띄우면 화질이 좋다."""
    # 부르는 곳: main() (--bonnet 없이 실행했을 때)
    # 받는 것  : app = Controller, renderer = Renderer, scale = 창 배율
    # 하는 일  : bonnet.py run_bonnet과 같은 순서. 버튼 대신 키보드, LCD 대신 tkinter 창
    #            키 → Buttons(inputs.py) → app.handle → renderer.draw → 창에 표시
    import tkinter as tk
    from PIL import ImageTk

    root = tk.Tk()
    root.title("DORMANT · 방향키 / Enter / Esc")
    label = tk.Label(root, borderwidth=0)
    label.pack()
    pressed = []             # 지금 눌려 있는 키들
    buttons = Buttons()

    def show():
        # 픽셀 모양 그대로(0 = NEAREST) scale배로 키운다. label.photo에 보관해야 Tk에서 그림이 사라지지 않는다.
        size = 240 * scale
        image = renderer.draw(app).resize((size, size), 0)
        label.photo = ImageTk.PhotoImage(image)
        label.configure(image=label.photo)

    def key_down(event):
        if event.keysym in KEYS and event.keysym not in pressed:
            pressed.append(event.keysym)

    def key_up(event):
        if event.keysym in pressed:
            pressed.remove(event.keysym)

    def focus_out(event):
        pressed.clear()      # 창 밖에서 키를 떼면 못 들으니 지운다

    def tick():
        """16ms마다: 눌린 키 → 확정된 입력 → Controller → 바뀌었으면 다시 그리기."""
        names = []
        for key in pressed:
            names.append(KEYS[key])
        actions = buttons.update(names, monotonic())
        for action in actions:
            app.handle(action)
        if len(actions) > 0:
            show()
        root.after(16, tick)

    root.bind("<KeyPress>", key_down)
    root.bind("<KeyRelease>", key_up)
    root.bind("<FocusOut>", focus_out)
    show()
    root.after(16, tick)
    root.mainloop()


def main():
    # 부르는 곳: 맨 아래 if __name__ == "__main__"
    # 하는 일  : ① 명령어 옵션 읽기 → ② 화가(Renderer)와 직원(Controller) 만들기 → ③ LCD 또는 PC 창으로 출발
    parser = argparse.ArgumentParser(description="DORMANT")
    parser.add_argument("--bonnet", action="store_true", help="Adafruit 1.3인치 TFT Bonnet으로 실행")
    parser.add_argument("--new", action="store_true", help="새 게임으로 바로 시작")
    parser.add_argument("--measure", action="store_true", help="LCD 그리기·전송 시간 측정")
    parser.add_argument("--scale", type=int, default=2, help="PC 창 배율 (영상 녹화용으로 3이나 4)")
    options = parser.parse_args()                       # 명령어를 읽어 options.bonnet, options.new ... 에 True/False
    renderer = Renderer()                               # 그리기  → screen.py Renderer.__init__ (폰트, 그림 읽기)
    app = Controller(renderer.paginate, SAVE_PATH)      # 진행 (안에 Game = 규칙이 있다)  → controller.py __init__
    if options.new:
        app.start()                                     # 타이틀 건너뛰고 바로 새 게임 → controller.py start
    if options.bonnet:
        from bonnet import run_bonnet          # GPIO 라이브러리는 파이에서만 불러온다
        run_bonnet(app, renderer, options.measure)      # → bonnet.py. 끌 때까지 여기서 돌아오지 않는다
    else:
        run_desktop(app, renderer, options.scale)       # → 위의 run_desktop. 창을 닫을 때까지


# 이 파일을 직접 실행했을 때만 main()을 부른다 (다른 파일이 import할 땐 실행하지 않는다).
if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:        # Ctrl+C로 끄면 조용히 끝낸다
        pass
