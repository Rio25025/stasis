import unittest

from core import config
from core.crew import make_crew


class TestCrew(unittest.TestCase):

    def setUp(self):
        self.crew = make_crew()
        self.doyun = self.crew["도윤"]

    def test_eight_crew_all_asleep(self):
        self.assertEqual(len(self.crew), 8)
        for name in self.crew:
            self.assertTrue(self.crew[name].is_asleep())

    def test_wake_gives_groggy(self):
        self.assertTrue(self.doyun.wake(1))
        self.assertEqual(self.doyun.groggy, config.GROGGY_DAYS)

    def test_rehibernate_needs_three_days(self):
        self.doyun.wake(1)
        self.assertFalse(self.doyun.hibernate(3))
        self.assertTrue(self.doyun.hibernate(4))