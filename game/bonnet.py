"""라즈베리파이의 LCD(Adafruit 1.3인치 TFT Bonnet, ST7789, 240×240)와 버튼 7개.

게임 규칙은 모른다. 버튼을 읽어 Controller에 넘기고, Renderer가 그린 그림을 SPI로 LCD에 보낸다.
SPI = 파이와 LCD 사이의 직렬 통신. 이 파일은 파이에서만 쓰므로 GPIO 라이브러리를 함수 안에서 불러온다.
"""

from time import monotonic, sleep

from inputs import Buttons


def run_bonnet(app, renderer):
    import board
    from adafruit_rgb_display.st7789 import ST7789
    from digitalio import DigitalInOut

    # LCD 제어용 핀: CS(칩 선택), DC(명령/데이터), RESET
    cs = DigitalInOut(board.CE0)
    dc = DigitalInOut(board.D25)
    reset = DigitalInOut(board.D24)
    display = ST7789(board.SPI(), cs=cs, dc=dc, rst=reset, width=240, height=240,
                     y_offset=80, rotation=180, baudrate=24_000_000)   # 화면이 뒤집혀 보이면 rotation을 바꾼다
    backlight = DigitalInOut(board.D26)
    backlight.switch_to_output(value=True)                  # 백라이트를 켜야 화면이 보인다

    # 버튼 이름 → GPIO 핀 (BCM 번호)
    switches = {
        "up": DigitalInOut(board.D17),
        "down": DigitalInOut(board.D22),
        "left": DigitalInOut(board.D27),
        "right": DigitalInOut(board.D23),
        "confirm": DigitalInOut(board.D5),    # A
        "cancel": DigitalInOut(board.D6),     # B
        "center": DigitalInOut(board.D4),     # 스틱 가운데 (A로 쓴다)
    }
    for key in switches:
        switches[key].switch_to_input()

    buttons = Buttons()
    shown = None             # 마지막으로 보낸 그림 (같은 그림을 또 보내지 않으려고)
    try:
        while True:
            pressed = read_pressed(switches)
            actions = buttons.update(pressed, monotonic())
            for action in actions:
                app.handle(action)
            if len(actions) > 0 or shown is None:
                frame = renderer.draw(app)
                if frame.tobytes() != shown:        # 같은 그림은 다시 보내지 않는다 (통신량 절약)
                    display.image(frame)
                    shown = frame.tobytes()
            sleep(0.01)                             # 10ms마다 버튼을 읽는다
    finally:                                        # Ctrl+C로 끝나도 백라이트는 끈다
        backlight.value = False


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
