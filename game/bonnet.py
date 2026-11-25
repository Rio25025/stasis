"""라즈베리파이에 달린 LCD와 버튼을 다루는 파일.

게임 규칙은 몰라도 된다. 버튼을 읽어 Controller에 전달하고
Renderer가 그린 Pillow 이미지를 SPI LCD에 전송한다.
"""

from contextlib import ExitStack
from time import monotonic, sleep

from PIL import Image, ImageDraw

from inputs import Buttons
from style import ACCENT, BG, INK, SIZE


def test_frame(renderer, pressed):
    """--hardware-test 전용 색상/버튼 확인 화면을 만든다."""
    image = Image.new("RGB", (SIZE, SIZE), BG)
    draw = ImageDraw.Draw(image)
    renderer.text(draw, (10, 8), "LCD / GPIO 확인", ACCENT)
    for index, color in enumerate(("#de625f", "#7fb176", "#749ec4")):
        draw.rectangle((10 + index * 74, 37, 77 + index * 74, 65), fill=color)
    labels = {"up": "위", "down": "아래", "left": "왼쪽", "right": "오른쪽",
              "confirm": "A 확인", "cancel": "B 취소", "center": "스틱 중앙"}
    for index, (key, label) in enumerate(labels.items()):
        renderer.text(draw, (16, 78 + index * 18), f"{label}  {'눌림' if key in pressed else '-'}", ACCENT if key in pressed else INK)
    renderer.text(draw, (10, 217), "240×240 · 종료 Ctrl+C", font=renderer.small)
    return image


def run_bonnet(app, renderer, hardware_test=False):
    """실제 Raspberry Pi의 게임 루프. Ctrl+C로 중단한다."""
    # PC에서 이 파일을 읽을 때는 GPIO 라이브러리를 불러오지 않는다.
    import board
    from adafruit_rgb_display.st7789 import ST7789
    from digitalio import DigitalInOut

    # ExitStack은 사용한 GPIO 핀을 종료할 때 자동으로 해제하는 도구다.
    # try/finally를 핀마다 여러 번 작성하지 않도록 해준다.
    with ExitStack() as hardware:
        # SPI = Pi와 LCD 사이의 직렬 통신. CE0/DC/RST는 LCD 제어용 핀이다.
        spi = board.SPI()
        hardware.callback(spi.deinit)
        cs = hardware.enter_context(DigitalInOut(board.CE0))
        dc = hardware.enter_context(DigitalInOut(board.D25))
        reset = hardware.enter_context(DigitalInOut(board.D24))
        # 240x240 픽셀, SPI 24MHz. 방향이 틀리면 rotation을 점검한다.
        display = ST7789(spi, cs=cs, dc=dc, rst=reset, width=SIZE, height=SIZE,
                         y_offset=80, rotation=180, baudrate=24_000_000)
        # D26을 HIGH로 만들지 않으면 LCD는 검은 화면으로 보일 수 있다.
        backlight = hardware.enter_context(DigitalInOut(board.D26))
        backlight.switch_to_output(value=True)
        hardware.callback(backlight.switch_to_output, value=False)
        # 현재 보드의 조이스틱: 위17 아래22 왼27 오른23 / A5 B6 중앙4.
        pins = {"up": board.D17, "down": board.D22, "left": board.D27, "right": board.D23,
                "confirm": board.D5, "cancel": board.D6, "center": board.D4}
        switches = {}
        for key, pin in pins.items():
            switch = hardware.enter_context(DigitalInOut(pin))
            switch.switch_to_input()
            switches[key] = switch
        # 입력 변화가 있을 때만 화면을 갱신하여 SPI 전송량을 줄인다.
        buttons = Buttons()
        previous_bytes = None
        previous_pressed = None
        try:
            while True:
                # 버튼을 누르면 GPIO 신호가 LOW(False)가 된다.
                pressed = {key for key, switch in switches.items() if not switch.value}
                if hardware_test:
                    if pressed == previous_pressed:
                        sleep(0.01)
                        continue
                    previous_pressed = pressed.copy()
                    frame = test_frame(renderer, pressed)
                else:
                    # 조이스틱 중앙 버튼은 A(확인) 버튼과 같은 입력으로 해석한다.
                    actions = pressed - {"center"}
                    if "center" in pressed:
                        actions.add("confirm")
                    # 이벤트가 없다면 이미 그린 화면을 또 전송할 필요가 없다.
                    events = buttons.update(actions, monotonic())
                    if not events and previous_bytes is not None:
                        sleep(0.01)
                        continue
                    for action in events:
                        old_room, old_look = app.room_index, app.look
                        previous = renderer.draw(app) if app.screen == "room" else None
                        app.handle(action)
                        if previous is not None:
                            # 움직이는 동안 새 확인 입력을 처리하지 않는다.
                            for frame in renderer.moving_frames(app, old_room, old_look, previous, 4):
                                display.image(frame)
                    frame = renderer.draw(app)
                # RGB565 변환과 SPI 전송은 Adafruit 드라이버가 처리한다.
                pixels = frame.tobytes()
                if pixels != previous_bytes:
                    display.image(frame)
                    previous_bytes = pixels
                sleep(0.01)
        finally:
            # 실행 중단 시 LCD를 검은 화면으로 정리한다.
            display.image(Image.new("RGB", (SIZE, SIZE), BG))
