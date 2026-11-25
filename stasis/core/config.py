DEADLINE = 30
WAKE_POWER = 4
CREW = [
    ("레아", "부선장"),
    ("카이", "파일럿"),
    ("도윤", "엔지니어"),
    ("미라", "식물학자"),
    ("에밀", "의사"),
    ("잭", "보안요원"),
    ("소피아", "지질학자"),
    ("마르코", "보급관"),
]
MOOD_START = 50
GROGGY_DAYS = 2
GROGGY_PER_SLEEP = 1   # 다시 재울 때마다 다음 해동 후유증 +1일
REHIB_MIN_DAYS = 3     # 깨어난 지 이만큼 지나야 다시 재울 수 있다
REHIB_MOOD = -5        # 다시 재운 사람의 기분 변화

# 처음 자원
START_RES = {"식량": 12, "전력": 20, "연료": 12, "자재": 0}

# 밤마다 드는 것과 들어오는 것
FOOD_PER_CREW = 1   # 깨어 있는 사람 1명당 식량
SOLAR = 4           # 태양광으로 들어오는 전력
LIFE_POWER = 1      # 생명 유지
CORE_POWER = 1      # 선장(AI) 코어
PODS_PER_POWER = 4  # 잠든 캡슐 4개당 전력 1
WAKE_POWER = 4      # (이미 있으면 그대로)
HUNGER_MOOD = -10   # 밤에 식량이 모자라면 깨어 있는 모두의 기분 변화