"""작가가 고치는 story.json(대사, 선원, 사건, 지형, 위험, 엔딩, 지시, 일지)을 읽어 둔다.

이야기 데이터는 코드가 아니라 story.json에 있다. 작가는 코드를 몰라도 그 파일만 고치면 된다.
다른 파일은 여기서 STORY를 가져다 쓴다: from story import STORY
"""

import json
from pathlib import Path

# 실행 위치와 관계없이 이 파일 옆의 story.json을 읽는다. 한글이라 utf-8로 읽는다.
STORY_PATH = Path(__file__).resolve().parent / "story.json"
STORY = json.loads(STORY_PATH.read_text(encoding="utf-8"))
