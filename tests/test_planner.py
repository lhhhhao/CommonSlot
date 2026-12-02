import random
import unittest

from app import DEMO, render
from planner import Option, best_starts, minute, parse_people


class PlannerTest(unittest.TestCase):
    def test_demo(self):
        names = ("小周", "小林", "小陈")
        self.assertEqual(best_starts(parse_people(DEMO), 540, 1080, 90),
                         [Option(690, 720, names), Option(990, 990, names)])

    def test_exact_fit_and_touching(self):
        self.assertEqual(best_starts({"A": [(0, 10), (15, 20)]}, 0, 20, 5),
                         [Option(10, 10, ("A",))])

    def test_best_ties_with_different_attendees(self):
        people = {"A": [(5, 10)], "B": [(0, 5)], "C": []}
        self.assertEqual(best_starts(people, 0, 10, 5),
                         [Option(0, 0, ("A", "C")), Option(5, 5, ("B", "C"))])

    def test_changing_people_mid_meeting(self):
        self.assertEqual(best_starts({"A": [(0, 5)], "B": [(5, 10)]}, 0, 10, 10), [])

    def test_clipping_merging(self):
        self.assertEqual(best_starts({"A": [(30, 34), (10, 20), (0, 12), (8, 9)]},
                                     5, 30, 8), [Option(20, 22, ("A",))])

    def test_empty_schedule_and_midnight(self):
        self.assertEqual(best_starts(parse_people("甲 ｜ "), 1435, minute("24:00"), 1),
                         [Option(1435, 1439, ("甲",))])

    def test_bad_input(self):
        for raw in ["", "甲", "|", "甲 |\n甲 |", "甲 | 24:01-25:00", "甲 | 10:00-09:00"]:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse_people(raw)
        for start, end, d in [(2, 1, 1), (0, 5, 6), (0, 5, 0)]:
            with self.assertRaises(ValueError):
                best_starts({"A": []}, start, end, d)

    def test_form(self):
        self.assertIn("全员可参加", render({}))
        self.assertIn("请检查输入", render({"duration": ""}))
        self.assertIn("请检查输入", render({"day": "2026-02-30"}))
        self.assertIn("&lt;张&gt;", render({"people": "<张> |"}))

    def test_partial_attendance_result(self):
        changes = DEMO.replace("小林 |", "小林 | 12:00-12:30")
        page = render({"people": changes, "duration": "120"})
        self.assertIn("最多可到场 · 2/3", page)
        self.assertIn("选 11:30 开始，13:30 结束", page)
        self.assertIn("可全程参加：小周、小陈", page)
        self.assertIn("可在 15:00 至 16:00 之间开始", page)

    def test_against_brute_force(self):
        rng = random.Random(2026)
        for case in range(1000):
            people = {}
            for i in range(rng.randint(1, 6)):
                busy = []
                for _ in range(rng.randint(0, 6)):
                    a = rng.randrange(35)
                    busy.append((a, a + rng.randint(1, 12)))
                people[str(i)] = busy
            d = rng.randint(1, 25)
            candidates = {}
            for t in range(3, 30-d+1):
                candidates[t] = tuple(name for name, busy in people.items()
                                      if all(b <= t or a >= t+d for a, b in busy))
            maximum = max(map(len, candidates.values()))
            expected = {t: names for t, names in candidates.items() if names and len(names) == maximum}
            actual = {}
            for opt in best_starts(people, 3, 30, d):
                for t in range(opt.first, opt.last + 1):
                    self.assertNotIn(t, actual)
                    actual[t] = opt.names
            self.assertEqual(expected, actual, f"seed=2026 case={case}")


if __name__ == "__main__":
    unittest.main()

