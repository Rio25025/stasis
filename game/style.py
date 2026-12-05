"""화면 공통 값: 크기, 색, 그림 폴더, 한글 글꼴 찾기."""

import os
from pathlib import Path

SIZE = 240                 # LCD 해상도 240×240

BG = "#101923"             # 기본 배경
PANEL = "#1d2c37"          # 고른 메뉴 줄의 배경
LINE = "#52616a"           # 테두리 선
EMPTY = "#2b3642"          # 꺼진 칸
INK = "#e8efec"            # 기본 글자
MUTED = "#abb9bc"          # 흐린 글자
ACCENT = "#b8d49a"         # 강조 글자
WARN = "#edc17d"           # 경고 (노랑)
GOOD = "#7fd06a"           # 좋음 (초록)
BAD = "#e0604a"            # 나쁨 (빨강)
SHADE = (10, 16, 24, 170)  # 반투명 띠 (빨강, 초록, 파랑, 투명도)

ASSET_DIR = Path(__file__).resolve().parent / "assets"


def find_font():
    """한글 글꼴을 찾는다: 직접 지정한 것(DORMANT_FONT) → 게임 폴더 → Windows → 라즈베리파이(나눔) → Mac."""
    paths = [
        os.environ.get("DORMANT_FONT", ""),
        str(ASSET_DIR / "font.ttf"),
        "C:/Windows/Fonts/malgun.ttf",
        "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
        "/System/Library/Fonts/AppleSDGothicNeo.ttc",
    ]
    for path in paths:
        if path != "" and Path(path).is_file():
            return path
    raise FileNotFoundError("한글 글꼴이 없습니다. 파이에서는 sudo apt install fonts-nanum")
