from core.ship import Ship

ship = Ship()
print("시작:", ship.day, "일째", ship.res)

ship.wake("레아")
ship.wake("도윤")
print("둘 깨움:", ship.res)
print("밤에 필요한 전력:", ship.power_need())

ship.end_night()
print("하룻밤 뒤:", ship.day, "일째", ship.res)
print(ship.crew["도윤"])