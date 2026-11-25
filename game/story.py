"""story.json을 한 번만 읽어 두는 파일.

대사, 선원 설정, 사건, 지형 같은 '이야기 데이터'는 코드가 아니라 story.json에 있다.
작가는 코드를 몰라도 story.json만 고치면 된다. 다른 파일은 여기서 STORY를 가져다 쓴다.
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STORY = json.loads((ROOT / "story.json").read_text(encoding="utf-8"))
