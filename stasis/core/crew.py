from core import config


class Crew:
    """선원 한 명."""

    def __init__(self, name, role):
        self.name = name
        self.role = role
        self.state = "동면"
        self.mood = config.MOOD_START
        self.groggy = 0        
        self.woke_day = None
        self.sleeps = 0

    def is_awake(self):
        return self.state == "활동"
    
    def is_asleep(self):
        return self.state == "동면"

    def wake(self, day):
        if not self.is_asleep():
            return False
        self.state = "활동"
        self.woke_day = day
        self.groggy = config.GROGGY_DAYS + config.GROGGY_PER_SLEEP * self.sleeps
        return True

    def change_mood(self, amount):
        self.mood = self.mood + amount
        if self.mood < 0:
            self.mood = 0
        if self.mood > 100:
            self.mood = 100

    def can_hibernate(self, day):
        return (self.is_awake()
                and self.woke_day is not None
                and day - self.woke_day >= config.REHIB_MIN_DAYS)

    def hibernate(self, day):
        if not self.can_hibernate(day):
            return False
        self.state = "동면"
        self.sleeps = self.sleeps + 1
        self.groggy = 0
        self.change_mood(config.REHIB_MOOD)
        return True
    
    def pass_night(self):
        if self.groggy > 0:
            self.groggy = self.groggy - 1

    def work_amount(self, base):
        if self.groggy > 0:
            return max(1, base // 2)
        return base

    def __repr__(self):
        return f"<{self.name} {self.state} 기분{self.mood} 후유증{self.groggy}>"
    
def make_crew():
    crew = {}
    for name, role in config.CREW:
        crew[name] = Crew(name, role)
    return crew