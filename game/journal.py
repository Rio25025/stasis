"""하루의 기록. 밤사이 일을 세 가지로 적어 두었다가 다음 날 아침에 보여 준다.

    marks : 밤 정산 화면의 그림 기록. {이름: [[아이콘, 숫자], ...]} → 얼굴 옆에 아이콘을 늘어놓는다
    notes : 아침 선장 일지 메모. [[종류, 이름, 지형], ...] → diary.py가 선장의 글로 바꾼다
    news  : 탐사에서 돌아온 사람의 대사 → 아침 일지를 덮은 뒤 보여 준다

    journal.mark("미라", "통조림", 6)          # 미라 얼굴 옆에 통조림 +6
    journal.note("trip_hurt", "잭", "동굴")    # 아침 일지에 "잭이 동굴에서 다쳐서 왔다" 쪽
"""

from dataclasses import dataclass, field


@dataclass   # 저장할 때 asdict()로 사전이 되고, 불러올 때 Journal(**사전)으로 돌아온다
class Journal:
    morning: dict                               # 아침 자원 (밤 정산에서 하루 동안 바뀐 양을 계산한다)
    marks: dict = field(default_factory=dict)   # field(default_factory=dict): 객체마다 새 빈 사전
    notes: list = field(default_factory=list)
    news: list = field(default_factory=list)

    def mark(self, name, icon, amount=None):
        """amount: 숫자(+6, -1), "x"(못 함), None(아이콘만)."""
        if name not in self.marks:
            self.marks[name] = []
        self.marks[name].append([icon, amount])

    def note(self, kind, name="", land=""):
        self.notes.append([kind, name, land])

    def new_day(self, morning):
        """그림 기록을 비우고 새 아침 자원을 적는다. (notes와 news는 아침에 꺼내 가면서 비운다)"""
        self.marks = {}
        self.morning = morning

    def take_notes(self):
        """메모를 꺼내고 비운다. 한 번 쓴 메모가 다음 날 다시 나오지 않게."""
        notes = self.notes
        self.notes = []
        return notes

    def take_news(self):
        news = self.news
        self.news = []
        return news
