"""라즈베리파이의 LCD(Adafruit 1.3인치 TFT Bonnet, ST7789, 240×240)와 버튼 7개.

게임 규칙은 모른다. 버튼을 읽어 Controller에 넘기고, Renderer가 그린 그림을 SPI로 LCD에 보낸다.
SPI = 파이와 LCD 사이의 직렬 통신. 이 파일은 파이에서만 쓰므로 GPIO 라이브러리를 함수 안에서 불러온다.
"""

from time import monotonic, perf_counter, sleep

from inputs import Buttons


def run_bonnet(app, renderer, measure=False):
    """measure=True면 그림 한 장을 그리는 시간과 LCD로 보내는 시간을 재서 20장마다 터미널에 찍는다."""
    from Joystick import Joystick

    # 조교의 Joystick이 LCD와 GPIO를 연다. 여기서는 그 버튼에 게임에서 쓰는 이름을 붙인다.
    joystick = Joystick()
    display = joystick.disp
    switches = {
        "up": joystick.button_U,
        "down": joystick.button_D,
        "left": joystick.button_L,
        "right": joystick.button_R,
        "confirm": joystick.button_A,
        "cancel": joystick.button_B,
        "center": joystick.button_C,
    }

    buttons = Buttons()
    shown = None             # 마지막으로 보낸 그림 (같은 그림을 또 보내지 않으려고)
    draw_times = []          # 측정: 그리기 시간 (초)
    send_times = []          # 측정: SPI 전송 시간 (초)
    try:
        while True:
            pressed = read_pressed(switches)
            actions = buttons.update(pressed, monotonic())
            for action in actions:
                app.handle(action)
            if len(actions) > 0 or shown is None:
                start = perf_counter()
                frame = renderer.draw(app)
                drawn = perf_counter()
                if frame.tobytes() != shown:        # 같은 그림은 다시 보내지 않는다 (통신량 절약)
                    display.image(frame)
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
    draw_ms = sum(draw_times) / len(draw_times) * 1000
    send_ms = sum(send_times) / len(send_times) * 1000
    print(f"화면 {len(draw_times)}장 평균: 그리기 {draw_ms:.1f}ms, SPI 전송 {send_ms:.1f}ms, "
          f"합계 {draw_ms + send_ms:.1f}ms")


def read_pressed(switches):
    """지금 눌린 버튼 이름들. 이 보닛은 누르면 신호가 LOW(False)가 되는 배선이다."""
    pressed = []
    for key in switches:
        if switches[key].value == False:            # 눌렸다
            if key == "center":
                pressed.append("confirm")           # 스틱 가운데도 A로 쓴다
            else:
                pressed.append(key)
    return pressed
