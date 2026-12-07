"""라즈베리파이의 LCD(Adafruit 1.3인치 TFT Bonnet, ST7789, 240×240)와 버튼 7개.

게임 규칙은 모른다. 버튼을 읽어 Controller에 넘기고, Renderer가 그린 그림을 SPI로 LCD에 보낸다.
SPI = 파이와 LCD 사이의 직렬 통신. 이 파일은 파이에서만 쓰므로 GPIO 라이브러리를 함수 안에서 불러온다.
"""

from time import monotonic, perf_counter, sleep

from inputs import Buttons


def run_bonnet(app, renderer, measure=False):
    """measure=True면 그림 한 장을 그리는 시간과 LCD로 보내는 시간을 재서 20장마다 터미널에 찍는다."""
    # 부르는 곳: main.py main()  run_bonnet(app, renderer, options.measure)
    # 받는 것  : app = Controller (진행 담당), renderer = Renderer (그리기 담당), measure = 속도를 잴지
    # 하는 일  : LCD와 버튼을 연 뒤, 끌 때까지 [버튼 읽기 → app.handle → renderer.draw → LCD 전송] 반복
    # 돌려줌   : 없음 (Ctrl+C로 끝날 때까지 main.py로 돌아가지 않는다)
    from Joystick import Joystick

    # 조교의 Joystick이 LCD와 GPIO를 연다. 여기서는 그 버튼에 게임에서 쓰는 이름을 붙인다.
    joystick = Joystick()       # → Joystick.py __init__: SPI 열기, ST7789 LCD 켜기, 버튼 7개 입력 설정, 백라이트 켜기
    display = joystick.disp     # LCD 객체. 아래에서 display.image(그림)으로 보낸다
    # 게임용 이름 → 버튼 핀 객체. read_pressed가 이 표를 돌면서 .value로 눌림을 읽는다
    switches = {
        "up": joystick.button_U,
        "down": joystick.button_D,
        "left": joystick.button_L,
        "right": joystick.button_R,
        "confirm": joystick.button_A,
        "cancel": joystick.button_B,
        "center": joystick.button_C,
    }

    buttons = Buttons()      # → inputs.py Buttons: 떨림 거르기, 길게 누르기 반복
    shown = None             # 마지막으로 보낸 그림 (같은 그림을 또 보내지 않으려고)
    draw_times = []          # 측정: 그리기 시간 (초)
    send_times = []          # 측정: SPI 전송 시간 (초)
    try:
        while True:
            pressed = read_pressed(switches)                # ① 지금 눌린 버튼 이름들 (아래 read_pressed). 예) ["confirm"]
            actions = buttons.update(pressed, monotonic())  # ② inputs.py: 새로 확정된 입력만. 꾹 누르고 있으면 []
            for action in actions:
                app.handle(action)                          # ③ controller.py handle: 게임 상태(app.screen, app.game ...)가 바뀐다
            if len(actions) > 0 or shown is None:           #    버튼을 눌렀거나 아직 한 장도 안 보냈을 때만 그린다
                start = perf_counter()
                frame = renderer.draw(app)                  # ④ screen.py draw: app 상태 → 240×240 Pillow 그림
                drawn = perf_counter()
                if frame.tobytes() != shown:        # 같은 그림은 다시 보내지 않는다 (통신량 절약)
                    display.image(frame)                    # ⑤ SPI로 LCD에 전송. 이 순간 화면이 바뀐다
                    shown = frame.tobytes()
                    draw_times.append(drawn - start)
                    send_times.append(perf_counter() - drawn)
                if measure and len(draw_times) == 20:
                    print_times(draw_times, send_times)
                    draw_times = []
                    send_times = []
            sleep(0.01)                             # 10ms마다 버튼을 읽는다
    finally:                                        # Ctrl+C로 끝나도 백라이트는 끈다
        joystick.backlight.value = False


def print_times(draw_times, send_times):
    """측정 결과: 평균 그리기 시간, 평균 전송 시간 (밀리초)."""
    # 부르는 곳: run_bonnet 반복문 (--measure일 때 20장마다)
    # 결과     : 터미널에 평균 시간 한 줄 (보고서의 속도 수치가 여기서 나왔다)
    draw_ms = sum(draw_times) / len(draw_times) * 1000
    send_ms = sum(send_times) / len(send_times) * 1000
    print(f"화면 {len(draw_times)}장 평균: 그리기 {draw_ms:.1f}ms, SPI 전송 {send_ms:.1f}ms, "
          f"합계 {draw_ms + send_ms:.1f}ms")


def read_pressed(switches):
    """지금 눌린 버튼 이름들. 이 보닛은 누르면 신호가 LOW(False)가 되는 배선이다."""
    # 부르는 곳: run_bonnet 반복문 ① (10ms마다)
    # 받는 것  : switches = {"up": button_U, ...} (run_bonnet에서 만든 표)
    # 돌려줌   : 이 순간 눌린 버튼 이름 목록 (날것) → inputs.py Buttons.update로 넘어간다
    #            풀업 배선: 안 누르면 3.3V(True), 누르면 GND에 붙어 0V(False)
    pressed = []
    for key in switches:
        if switches[key].value == False:            # 눌렸다
            if key == "center":
                pressed.append("confirm")           # 스틱 가운데도 A로 쓴다
            else:
                pressed.append(key)
    return pressed
