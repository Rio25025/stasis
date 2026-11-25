"""프로그램의 시작점.

실행 예시:
    python main.py                      # Windows PC 미리보기
    python main.py --bonnet             # Raspberry Pi LCD
    python main.py --bonnet --hardware-test  # LCD/GPIO 검사

이 파일은 게임 규칙을 직접 계산하지 않는다. 입력을 받고 Controller에 전달한다.
"""

import argparse
from pathlib import Path
from time import monotonic

from controller import Controller
from inputs import Buttons
from screen import Renderer


# 저장 파일은 코드와 같은 폴더에 둔다.
# Path(__file__).parent는 이 파일이 들어 있는 폴더 경로이다.
SAVE_PATH = Path(__file__).resolve().parent / "save.json"


def run_desktop(app, renderer):
    """PC용 tkinter 화면. 라즈베리파이 LCD 실행 시 이 함수는 호출하지 않는다."""
    import tkinter as tk
    from PIL import ImageTk

    root = tk.Tk()
    root.title("STASIS / 30 · 방향키 / Enter / Esc")
    root.resizable(False, False)
    canvas = tk.Label(root, borderwidth=0)
    canvas.pack()
    # set은 현재 눌린 키를 중복 없이 저장한다.
    pressed = set()
    buttons = Buttons()
    keys = {"Up": "up", "Down": "down", "Left": "left", "Right": "right",
            "Return": "confirm", "space": "confirm", "Escape": "cancel", "BackSpace": "cancel"}
    photo = None
    animation = []

    def present(frame):
        """Renderer가 만든 240px 이미지를 PC에서는 두 배 확대해서 표시한다."""
        nonlocal photo
        # LCD 원본은 240×240이고 PC에서는 읽기 쉽게 두 배로 보여 준다.
        photo = ImageTk.PhotoImage(frame.resize((480, 480), resample=0))
        canvas.configure(image=photo)

    def key_event(event, down):
        """키를 누르면 pressed에 추가, 떼면 제거한다."""
        if event.keysym in keys:
            if down:
                pressed.add(event.keysym)
            else:
                pressed.discard(event.keysym)
        return "break"

    def tick():
        """16ms마다 실행되는 PC 게임 루프: 입력 → 처리 → 다시 그리기."""
        nonlocal animation
        # Buttons는 키 떨림을 제거하고 오래 누른 방향키를 반복 처리한다.
        actions = buttons.update({keys[key] for key in pressed}, monotonic())
        if animation:
            present(animation.pop(0))
        else:
            for action in actions:
                old_room, old_look = app.room_index, app.look
                previous = renderer.draw(app) if app.screen == "room" else None
                # 실제 게임 상태를 바꾸는 함수는 Controller.handle() 하나다.
                app.handle(action)
                # 방 안을 둘러보거나 옆 방으로 넘어가면 6장의 중간 그림으로 부드럽게 움직인다.
                if previous is not None:
                    animation = renderer.moving_frames(app, old_room, old_look, previous, 6)
                    if animation:
                        break
                present(renderer.draw(app))
        root.after(16, tick)

    root.bind("<KeyPress>", lambda event: key_event(event, True))
    root.bind("<KeyRelease>", lambda event: key_event(event, False))
    root.bind("<FocusOut>", lambda event: pressed.clear())
    present(renderer.draw(app))
    root.after(16, tick)
    root.mainloop()


def main():
    # argparse는 실행할 때 붙인 --bonnet, --new 같은 옵션을 읽는다.
    parser = argparse.ArgumentParser(description="STASIS / 30 1주차 구현")
    parser.add_argument("--bonnet", action="store_true", help="Adafruit 1.3 TFT Bonnet으로 실행")
    parser.add_argument("--hardware-test", action="store_true", help="LCD와 GPIO 입력만 시험")
    parser.add_argument("--new", action="store_true", help="새 게임으로 바로 시작")
    args = parser.parse_args()
    # Renderer=그리기, Controller=진행, Game=규칙. 세 역할을 분리했다.
    renderer = Renderer()
    app = Controller(renderer.paginate, SAVE_PATH)
    if args.new:
        app.start()
    if args.bonnet or args.hardware_test:
        # GPIO 라이브러리는 라즈베리파이 실행할 때만 불러온다.
        from bonnet import run_bonnet
        run_bonnet(app, renderer, args.hardware_test)
    else:
        run_desktop(app, renderer)


# 이 파일을 직접 실행했을 때만 main()을 시작한다 (다른 파일에서 import할 땐 실행 안 함).
if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (ImportError, FileNotFoundError) as error:
        raise SystemExit(f"실행 준비가 필요합니다. {error}\nREADME.md의 설치 방법을 확인하세요.")
