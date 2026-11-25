"""화면 공통 값: 크기, 색, 그림 폴더, 글꼴 찾기. screen.py와 views/의 화면들이 같이 쓴다."""

import os
from pathlib import Path

# 실제 LCD 해상도. 여기와 게임의 이미지 크기가 일치해야 글자가 잘리지 않는다.
SIZE = 240
BG = "#101923"       # 기본 배경
PANEL = "#1d2c37"    # 선택한 메뉴의 배경
INK = "#e8efec"      # 기본 글자
MUTED = "#abb9bc"    # 보조 글자
ACCENT = "#b8d49a"   # 강조 글자
WARN = "#edc17d"     # 위험/경고 표시
GOOD = "#7fd06a"     # 좋음(초록): 늘어난 자원, 낮은 위험
BAD = "#e0604a"      # 나쁨(빨강): 줄어든 자원, 높은 위험
LINE = "#52616a"     # 테두리 선
EMPTY = "#2b3642"    # 꺼진 칸
SHADE = (10, 16, 24, 170)   # 반투명 띠

ASSET_DIR = Path(__file__).resolve().parent / "assets"


def find_font():
    """한글을 표시할 수 있는 글꼴을 운영체제별로 찾는다."""
    candidates = [
        os.environ.get("STASIS_FONT", ""),
        str(ASSET_DIR / "font.ttf"),
        "C:/Windows/Fonts/malgun.ttf",
        "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
        "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf",
        "/System/Library/Fonts/AppleSDGothicNeo.ttc",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return candidate
    raise FileNotFoundError(
        "한글 글꼴이 없습니다. 라즈베리파이에서는 sudo apt install fonts-nanum을 실행하세요."
    )
