"""프로그램의 시작점 (식당의 주인).

    python main.py             # PC 창 (방향키, Enter = A, Esc = B)
    python main.py --bonnet    # 라즈베리파이 LCD
    python main.py --new       # 타이틀을 건너뛰고 새 게임
    python main.py --bonnet --measure   # LCD 그리기·전송 시간을 재서 터미널에 찍는다

이 파일은 규칙을 계산하지 않는다. 입력을 받아 Controller에 넘기고, Renderer가 그린 그림을 보여 준다.
"""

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
    parser = argparse.ArgumentParser(description="DORMANT")
    parser.add_argument("--bonnet", action="store_true", help="Adafruit 1.3인치 TFT Bonnet으로 실행")
    parser.add_argument("--new", action="store_true", help="새 게임으로 바로 시작")
    parser.add_argument("--measure", action="store_true", help="LCD 그리기·전송 시간 측정")
    parser.add_argument("--scale", type=int, default=2, help="PC 창 배율 (영상 녹화용으로 3이나 4)")
    options = parser.parse_args()
    renderer = Renderer()                               # 그리기
    app = Controller(renderer.paginate, SAVE_PATH)      # 진행 (안에 Game = 규칙이 있다)
    if options.new:
        app.start()
    if options.bonnet:
        from bonnet import run_bonnet          # GPIO 라이브러리는 파이에서만 불러온다
        run_bonnet(app, renderer, options.measure)
    else:
        run_desktop(app, renderer, options.scale)


# 이 파일을 직접 실행했을 때만 main()을 부른다 (다른 파일이 import할 땐 실행하지 않는다).
if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:        # Ctrl+C로 끄면 조용히 끝낸다
        pass
