"""선원 한 명의 상태: 동면, 체력, 호감도.

Crew는 '한 사람'의 일만 다룬다. 전력이 충분한지, 누가 죽으면 동료가 슬퍼하는지 같은
'배 전체'의 일은 Game(game.py)이 맡는다.

    jack = Crew("잭")
    jack.wake()            # 캡슐에서 깨운다 (후유증 2일). 전력 확인은 Game이 먼저 한다
    jack.change_hp(-2)     # 체력 2 깎기 → 이번에 0이 되면 True(죽음)
    jack.face              # 호감도 얼굴: "웃음" / "무표정" / "찡그림"
"""

from dataclasses import dataclass

from story import STORY

# 사람마다 자기 방이 있다. 일과표 없이, 깨어 있으면 자기 방에서 알아서 일한다.
# 미라는 바깥(식물 군락)에서 일해서 방 화면에는 보이지 않는다.
HOME = {
    "레아": "회의실",
    "카이": "함교",
    "도윤": "수리실",
    "미라": "식물 군락",
    "에밀": "선실",
    "잭": "에어록",
    "소피아": "에어록",
    "마르코": "창고",
}
RECOVERY_DAYS = 2      # 해동 후유증: 깨어난 날과 다음 날은 일을 절반만 한다
HP_MAX = 5             # 체력 = 하트 5개. 0이 되면 죽는다
HP_LOW = 2             # 이 이하면 일을 절반만 하고, 방에서 금 간 하트로 보인다
HEAL_DAYS = 2          # 밥 먹고 안 다친 채 이만큼 지나면 체력 +1 (가까운 사람이 있으면 1일)
AFFINITY_MAX = 10      # 호감도: 선장을 얼마나 좋아하고 따르나 (0~10)


@dataclass   # 아래 칸 목록을 보고 __init__(), 비교(==), 출력을 자동으로 만들어 준다
class Crew:
    name: str                  # 이름 (꼭 줘야 한다. 나머지는 처음 값이 있다)
    awake: bool = False        # 깨어 있나
    recovery: int = 0          # 해동 후유증 남은 날
    hungry: int = 0            # 연달아 굶은 날 (먹으면 0)
    hp: int = HP_MAX           # 체력 (하트 개수)
    rest: int = 0              # 밥 먹고 안 다친 채 지난 날 (체력 회복에 쓴다)
    affinity: int = 5          # 호감도 (처음은 보통)
    dead: bool = False         # 죽었다 (다시는 깨울 수 없다)
    order: str = ""            # 걸어 둔 지시의 id (order.py). 없으면 ""

    # @property: 함수지만 칸처럼 괄호 없이 읽는다. 예) jack.home → "에어록"
    @property
    def profile(self):
        """story.json에 적힌 이 사람의 설정 (대사, 친한 사람)."""
        for data in STORY["crew"]:
            if data["name"] == self.name:
                return data
        return {}

    @property
    def home(self):
        return HOME[self.name]

    @property
    def close(self):
        """가까운 사람들. 같이 있으면 빨리 낫고, 죽으면 더 슬퍼한다."""
        return self.profile.get("close", [])

    @property
    def ready(self):
        """깨어 있고 후유증도 끝나서 제 몫을 하는가."""
        return self.awake and self.recovery == 0

    @property
    def weak(self):
        return self.hp <= HP_LOW

    @property
    def face(self):
        """호감도를 얼굴로: 웃음(7~) / 무표정(4~6) / 찡그림(~3)."""
        if self.affinity >= 7:
            return "웃음"
        if self.affinity >= 4:
            return "무표정"
        return "찡그림"

    def wake(self):
        self.awake = True
        self.recovery = RECOVERY_DAYS

    def sleep(self):
        """다시 캡슐로. 잠들면 배고픔도 사라진다."""
        self.awake = False
        self.recovery = 0
        self.hungry = 0

    def change_hp(self, amount):
        """체력을 바꾼다 (0~5 사이로). 이번에 0이 됐으면 True(죽음)를 돌려준다."""
        before = self.hp
        self.hp = self.hp + amount
        if self.hp > HP_MAX:
            self.hp = HP_MAX
        if self.hp < 0:
            self.hp = 0
        if amount < 0:
            self.rest = 0      # 다치면 회복 날 수를 처음부터 다시 센다
        return before > 0 and self.hp == 0

    def change_affinity(self, amount):
        """호감도를 바꾼다 (0~10 사이로)."""
        self.affinity = self.affinity + amount
        if self.affinity > AFFINITY_MAX:
            self.affinity = AFFINITY_MAX
        if self.affinity < 0:
            self.affinity = 0

    def eat(self):
        self.hungry = 0
        self.rest = self.rest + 1

    def can_heal(self, fast):
        """오늘 밤 체력이 1 오를 수 있나. fast: 가까운 사람이 배에 있으면 하루만 쉬어도 된다."""
        if self.hp >= HP_MAX:
            return False
        if fast:
            return self.rest >= 1
        return self.rest >= HEAL_DAYS

    def chat_line(self, day):
        """방을 살펴볼 때 이 사람의 한마디.
        story.json "talk"에 얼굴별 대사가 있으면 날마다 돌아가며, 없으면 평소 대사(후유증 중이면 후유증 대사)."""
        talk = self.profile.get("talk", {})
        lines = talk.get(self.face, [])
        if isinstance(lines, str):     # 한 줄만 적혀 있어도 목록처럼 다룬다
            lines = [lines]
        if len(lines) > 0:
            return lines[day % len(lines)]
        if self.recovery > 0:
            return self.profile["recovery_line"]
        return self.profile["line"]
