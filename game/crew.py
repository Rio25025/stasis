"""선원 한 명의 상태: 체력, 호감도, 배고픔.

Crew는 '한 사람'의 일만 다룬다. 누가 죽으면 동료가 슬퍼하는 것 같은 '배 전체'의 일은 Game이 맡는다.

    jack = Crew("잭")
    jack.change_hp(-2)     # 체력 2 깎기 → 이번에 0이 되면 True(죽음)
    jack.face              # 호감도 얼굴: "웃음" / "무표정" / "찡그림"
"""

from dataclasses import dataclass

from story import STORY

HP_MAX = 5             # 체력 = 하트 5개. 0이 되면 죽는다
HP_LOW = 2             # 이 이하면 금 간 하트로 보인다
HEAL_DAYS = 2          # 이틀 연속 먹으면 체력 +1 (친한 사람이 살아 있으면 하루)
AFFINITY_MAX = 10      # 호감도: 선장을 얼마나 좋아하고 따르나 (0~10)


@dataclass   # 아래 칸 목록을 보고 __init__(), 비교(==), 출력을 자동으로 만들어 준다
class Crew:
    # 만드는 곳: game.py Game.__init__ (4명), Game.load (저장에서 되살릴 때)
    # 바꾸는 곳: game.py (resolve, _eat, _starve, _explore, change_hp)
    # 읽는 곳  : event.py (조건, 표정), views/ (하트, 얼굴, 상태 글자), diary.py (일지 문장)
    name: str                  # 이름 (꼭 줘야 한다. 나머지는 처음 값이 있다)
    hp: int = HP_MAX           # 체력 (하트 개수)
    affinity: int = 5          # 호감도 (처음은 보통)
    hungry: int = 0            # 연달아 굶은 날 (먹으면 0)
    rest: int = 0              # 연달아 먹은 날 (체력 회복에 쓴다)
    dead: bool = False         # 죽었다

    # @property: 함수지만 칸처럼 괄호 없이 읽는다. 예) jack.face → "웃음"
    @property
    def profile(self):
        """story.json에 적힌 이 사람의 설정 (친한 사람 등)."""
        for data in STORY["crew"]:
            if data["name"] == self.name:
                return data
        return {}

    @property
    def close(self):
        """친한 사람들. 살아 있으면 빨리 낫고, 죽으면 더 슬퍼한다."""
        return self.profile.get("close", [])

    @property
    def face(self):
        """호감도를 얼굴로: 웃음(7~) / 무표정(4~6) / 찡그림(~3)."""
        # 읽는 곳: event.py face (표정별 장면), screen.py face (초상화 표정), views/ration_view.py (머리 위 표정 아이콘)
        if self.affinity >= 7:
            return "웃음"
        if self.affinity >= 4:
            return "무표정"
        return "찡그림"

    def change_hp(self, amount):
        """체력을 바꾼다 (0~5 사이로). 이번에 0이 됐으면 True(죽음)를 돌려준다."""
        # 부르는 곳: game.py change_hp (죽음 처리까지 함께), game.py _eat (회복 +1)
        before = self.hp
        self.hp = self.hp + amount
        if self.hp > HP_MAX:
            self.hp = HP_MAX
        if self.hp < 0:
            self.hp = 0
        return before > 0 and self.hp == 0

    def change_affinity(self, amount):
        """호감도를 바꾼다 (0~10 사이로)."""
        # 부르는 곳: game.py resolve (사건 결과), _starve (이틀 굶김), change_hp (동료가 죽음)
        self.affinity = self.affinity + amount
        if self.affinity > AFFINITY_MAX:
            self.affinity = AFFINITY_MAX
        if self.affinity < 0:
            self.affinity = 0
