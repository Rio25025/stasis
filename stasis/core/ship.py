from core import config
from core.crew import make_crew


class Ship:
    """배 전체: 날짜, 자원, 선원 8명."""

    def __init__(self):
        self.day = 1
        self.res = dict(config.START_RES)
        self.crew = make_crew()
        self.hungry_days = 0   

    def awake(self):
        result = []
        for c in self.crew.values():
            if c.is_awake():
                result.append(c)
        return result

    def asleep(self):
        result = []
        for c in self.crew.values():
            if c.is_asleep():
                result.append(c)
        return result

    def wake(self, name):
        if self.res["전력"] < config.WAKE_POWER:
            return False
        if not self.crew[name].wake(self.day):
            return False
        self.res["전력"] -= config.WAKE_POWER
        return True

    def hibernate(self, name):
        return self.crew[name].hibernate(self.day)

    def power_need(self):
        pods = len(self.asleep()) // config.PODS_PER_POWER
        return config.LIFE_POWER + config.CORE_POWER + pods

    def end_night(self):
        self.res["식량"] -= len(self.awake()) * config.FOOD_PER_CREW
        self.res["전력"] += config.SOLAR - self.power_need()
        for c in self.awake():
            c.pass_night()
        self.day += 1