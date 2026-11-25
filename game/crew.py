"""선원 한 명을 나타내는 클래스.

Crew는 '한 사람'의 상태만 다룬다: 깨어 있는지, 체력, 호감도, 굶은 날 수.
전력이 충분한지, 누가 죽으면 동료들이 슬퍼하는지 같은 '배 전체'의 일은 game.py가 한다.

    jack = Crew("잭")
    jack.wake()                 # 캡슐에서 깨운다 (후유증 2일)
    jack.change_hp(-2)          # 체력 2 깎기 → 0이 되면 True(죽음)를 돌려준다
    jack.face                   # 호감도 이모티콘 이름: "웃음" / "무표정" / "찡그림"
"""

from dataclasses import dataclass

from story import STORY

# 사람마다 자기 방과 역할이 있다. 일과표 없이 깨어 있으면 알아서 자기 일을 한다.
# 미라는 바깥(식물 군락)에서 일해서 방 화면에는 보이지 않는다.
HOME = {
    "레아": "회의실", "카이": "함교", "도윤": "수리실", "미라": "식물 군락",
    "에밀": "선실", "잭": "에어록", "소피아": "에어록", "마르코": "창고",
}
ROLE = {
    "레아": "분위기 관리", "카이": "전력 관리", "도윤": "엔진 수리", "미라": "식량 재배",
    "에밀": "치료", "잭": "경계", "소피아": "지질 조사", "마르코": "탐사 관리",
}

RECOVERY_DAYS = 2            # 해동 후유증: 깨어난 날과 다음 날은 작업량 절반
# 체력: 하트 5개. 굶거나 다치면 깎이고, 0이 되면 죽는다.
HP_MAX = 5
HP_LOW = 2                   # 이 이하면 작업량 절반, 탐사 위험 +10, 방에서는 금 간 하트
HEAL_DAYS = 2                # 밥을 먹고 다치지 않은 채 이만큼 지나면 체력 +1 (가까운 사람이 있으면 1일)
# 호감도: 선장을 얼마나 좋아하고 따르는지 (0~10). 얼굴 이모티콘으로 보인다.
AFFINITY_START = 5
AFFINITY_MAX = 10
AFFINITY_LOW = 2             # 이 이하면 경고 (발더스 게이트 3의 승인도 경고처럼)
AFFINITY_HIGH = 8            # 이 이상이면 그 사람의 개인 사건이 열릴 수 있다


@dataclass
class Crew:
    """선원 한 명의 상태. @dataclass가 __init__ 등을 자동으로 만들어 준다."""
    name: str
    awake: bool = False
    recovery: int = 0                  # 해동 후유증 남은 날 (일을 절반만 한다)
    hungry: int = 0                    # 연달아 굶은 날 수 (먹으면 0으로)
    hp: int = HP_MAX                   # 체력 (하트 개수)
    rest: int = 0                      # 밥을 먹고 다치지 않은 채 지난 날 (체력 회복에 쓴다)
    affinity: int = AFFINITY_START     # 선장에 대한 호감도 (0~10)
    dead: bool = False                 # 죽었다 (다시는 깨울 수 없다)
    order: str = ""                    # 걸어 둔 지시 id (order.py). 없으면 ""
    talked: int = 0                    # 마지막으로 선장과 이야기한 날 (하루 한 번만 호감도가 오른다)

    # ------------------------------------------------------------ 상태 묻기
    @property
    def ready(self):
        """깨워 놓았고 후유증이 없는 선원만 제 몫을 한다."""
        return self.awake and self.recovery == 0

    @property
    def role(self):
        return ROLE[self.name]

    @property
    def home(self):
        """자기 방 (사건으로 모이지 않으면 여기 서 있다)."""
        return HOME[self.name]

    @property
    def close(self):
        """가까운 사람들 (연인·친구). story.json의 "close"."""
        profile = next(person for person in STORY["crew"] if person["name"] == self.name)
        return profile.get("close", [])

    @property
    def weak(self):
        """체력이 하트 2개 이하: 작업량 절반, 탐사 위험이 오른다."""
        return self.hp <= HP_LOW

    @property
    def face(self):
        """호감도를 얼굴 이모티콘 이름으로: 웃음 / 무표정 / 찡그림."""
        if self.affinity >= 7:
            return "웃음"
        return "무표정" if self.affinity >= 4 else "찡그림"

    # ------------------------------------------------------------ 동면관
    def wake(self):
        """캡슐에서 깨운다. 후유증 이틀. (전력이 있는지는 game.py가 먼저 확인한다)"""
        self.awake = True
        self.recovery = RECOVERY_DAYS

    def sleep(self):
        """다시 캡슐에 넣는다. (걸어 둔 지시는 game.py가 먼저 거둔다)"""
        self.awake = False
        self.recovery = 0
        self.hungry = 0

    # ------------------------------------------------------------ 체력과 호감도
    def change_hp(self, amount):
        """체력을 바꾼다. 깎이면 회복 날 수가 처음부터. 이번에 0이 됐으면 True(죽음)를 돌려준다."""
        before = self.hp
        self.hp = max(0, min(HP_MAX, self.hp + amount))
        if amount < 0:
            self.rest = 0
        return before > 0 and self.hp == 0

    def change_affinity(self, amount):
        """호감도를 바꾼다. 경계선을 넘었으면 "low"(바닥) 또는 "high"(믿기 시작함)를 돌려준다."""
        before = self.affinity
        self.affinity = max(0, min(AFFINITY_MAX, self.affinity + amount))
        if before > AFFINITY_LOW >= self.affinity:
            return "low"
        if before < AFFINITY_HIGH <= self.affinity:
            return "high"
        return None

    def eat(self):
        """저녁을 먹었다: 굶은 날이 0, 무사히 지난 날 +1."""
        self.hungry = 0
        self.rest += 1

    def chat_line(self):
        """선장과 이야기할 때의 한마디. story.json의 "talk"에 호감도(얼굴)별로 있으면 그것,
        없으면 평소 대사("line")나 후유증 대사("recovery_line")."""
        profile = next(person for person in STORY["crew"] if person["name"] == self.name)
        talk = profile.get("talk", {})
        if self.face in talk:
            return talk[self.face]
        return profile["recovery_line"] if self.recovery else profile["line"]

    def can_heal(self, fast):
        """체력이 회복될 때가 됐나. fast면 하루, 아니면 HEAL_DAYS일."""
        return self.hp < HP_MAX and self.rest >= (1 if fast else HEAL_DAYS)

    def pass_night(self):
        """밤이 지나면 후유증이 하루씩 풀린다."""
        self.recovery = max(0, self.recovery - 1)
