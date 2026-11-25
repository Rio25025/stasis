"""하루의 기록(일지)을 나타내는 클래스.

하루 동안 있었던 일을 두 가지로 적는다.
    lines : 글로 된 기록 ("카이 · 전력 +6"). 테스트와 나중의 일지 기능에 쓴다.
    marks : 그림 기록 {이름: [[아이콘, 숫자], ...]}. 밤 결과 화면이 이걸 보고 얼굴 옆에 아이콘을 늘어놓는다.
그리고 아침 자원(morning)을 기억해 두었다가 하루 동안의 변화를 보여 주고,
탐사에서 돌아온 사람의 이야기(news)를 다음 날 아침까지 보관한다.
"""

from dataclasses import dataclass, field


@dataclass
class Journal:
    """하루 일지. @dataclass라서 저장(asdict)과 비교(==)가 저절로 된다."""
    morning: dict                                # 오늘 아침의 자원 {"food": .., "power": .., "parts": .., "engine": ..}
    lines: list = field(default_factory=list)    # 글로 된 기록
    marks: dict = field(default_factory=dict)    # 그림 기록: 이름 → [[아이콘, 숫자 또는 None], ...]
    news: list = field(default_factory=list)     # 다음 날 아침에 보여 줄 대사

    def write(self, line):
        """글 기록을 한 줄 더한다."""
        self.lines.append(line)

    def mark(self, name, icon, amount=None):
        """그 사람 얼굴 옆에 띄울 아이콘을 하나 더한다. amount: 숫자(+6), "x"(못 함), None(아이콘만)."""
        self.marks.setdefault(name, []).append([icon, amount])

    def new_day(self, morning):
        """다음 날을 시작한다: 기록을 비우고 아침 자원을 새로 적는다. (news는 아침에 꺼내 간다)"""
        self.lines, self.marks, self.morning = [], {}, morning

    def take_news(self):
        """아침에 보여 줄 대사를 꺼내고 비운다."""
        news, self.news = self.news, []
        return news
