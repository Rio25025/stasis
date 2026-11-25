"""밖에 나가 있는 탐사 한 팀을 나타내는 클래스. 한 번에 한 팀만 나간다.

    trip = Expedition("잭", "동굴", ["비상식량"], days_left=2)
    trip.pass_day()             # 하루가 지났다 → 돌아올 날이면 True
"""

from dataclasses import dataclass, field

# 탐사 장비 (60 Seconds에서 방독면·손전등을 들려 보내는 것처럼). 들고 가는 칸은 1칸, 마르코가 있으면 2칸.
#   비상식량: 다녀오는 날 수만큼 식량을 쓴다. 안 챙기면 굶주린 채 돌아온다(체력 -1).
#   공구    : 배에 하나뿐. 잔해·동굴에서 부품을 2개 더 가져온다. 돌아오지 못하면 함께 잃는다.
#   조명탄  : 전력 2를 쓴다. 동굴·산악의 사고 위험을 줄인다.
GEAR = ("비상식량", "공구", "조명탄")
FLARE_POWER = 2
HURT_DAMAGE = 2              # 탐사 사고로 깎이는 체력
SEVERE_DAMAGE = 4            # 큰 사고로 깎이는 체력 (굴림이 위험의 1/3 이하)
SEVERE_SHARE = 3             # 사고 가운데 1/3은 큰 사고


@dataclass
class Expedition:
    """탐사 한 팀: 누가, 어디로, 무엇을 들고, 며칠 남았나."""
    member: str                                # 나간 사람 이름
    land: str                                  # 지형 이름
    gear: list = field(default_factory=list)   # 들고 간 장비
    days_left: int = 1                         # 돌아오기까지 남은 날

    def pass_day(self):
        """하루가 지났다. 돌아올 날이 됐으면 True."""
        self.days_left -= 1
        return self.days_left <= 0

    @staticmethod
    def damage(roll, risk, medic_on_ship):
        """사고 굴림(1~100)으로 깎일 체력을 정한다. 사고가 아니면 0.
        큰 사고(위험의 1/3 이하)는 더 크게, 에밀(의사)이 배에 있으면 1 덜."""
        if roll > risk:
            return 0
        damage = SEVERE_DAMAGE if roll <= risk // SEVERE_SHARE else HURT_DAMAGE
        return damage - (1 if medic_on_ship else 0)
