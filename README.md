# DORMANT

임베디드 SW 입문 프로젝트. 라즈베리 파이와 1.3인치 240x240 LCD 보닛(조이스틱, 버튼 2개)에서 돌아가는 선택형 생존 게임.

불시착한 탐사선, 선장의 정신은 함선 AI '노아'로 옮겨졌다. 네 사람과 통조림 9개로 14일 뒤의 폭풍까지 버텨야 한다.

| 폴더 | 내용 |
|---|---|
| `game/` | 최종 게임. 실행 방법과 규칙은 [game/README.md](game/README.md) |
| `stasis/` | 1주차에 처음 만든 규칙 코드 (선원, 동면관, 배 자원) |

```bash
cd game
python -m pip install -r requirements.txt
python main.py              # PC
python main.py --bonnet     # 라즈베리 파이 LCD
```

시연 영상: https://youtu.be/sZG-FiUt6YA
