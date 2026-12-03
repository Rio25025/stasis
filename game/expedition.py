"""밖에 나가 있는 탐사 한 팀: 누가, 어디로, 며칠 남았나. 한 번에 한 팀만 나간다.

    trip = Expedition("잭", "산악", 3)
    trip.pass_day()                 # 하루 지남 → 돌아올 날이면 True
"""

from dataclasses import dataclass

HURT_DAMAGE = 2        # 사고로 깎이는 체력
SEVERE_DAMAGE = 4      # 큰 사고로 깎이는 체력 (굴림이 위험의 1/3 이하)


@dataclass
class Expedition:
    member: str        # 나간 사람
    land: str          # 지형 이름
    days_left: int = 1 # 돌아오기까지 남은 날

    def pass_day(self):
        self.days_left = self.days_left - 1
        return self.days_left <= 0

    @staticmethod   # self가 필요 없는 계산이라 객체 없이도 부를 수 있다: Expedition.damage(...)
    def damage(roll, risk, medic_on_ship):
        """사고 굴림(1~100)으로 깎일 체력. 굴림이 위험보다 크면 사고가 아니라 0.
        사고의 크기를 먼저 정한 뒤, 에밀(의사)이 배에 있으면 1 덜 다친다."""
        if roll > risk:
            return 0
        if roll <= risk // 3:
            damage = SEVERE_DAMAGE
        else:
            damage = HURT_DAMAGE
        if medic_on_ship:
            damage = damage - 1
        return damage
