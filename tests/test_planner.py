from pathlib import Path
import random
import socket
import subprocess
import sys
import unittest
from urllib.request import urlopen

from app import DEMO, render
from planner import Option, best_starts, longest_common_gap, minute, parse_people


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

    def test_shorter_meeting(self):
        people = parse_people(DEMO)
        self.assertEqual(longest_common_gap(people, 540, 1080), (690, 810))
        self.assertIn('data-duration="120"', render({"duration": "150"}))
        self.assertNotIn('id="shorten"', render({"duration": "120"}))

    def test_no_common_gap(self):
        self.assertIsNone(longest_common_gap({"甲": [(0, 3)], "乙": [(3, 5)]}, 0, 5))
        page = render({"people": "甲 | 00:00-24:00"})
        self.assertIn("没有全员空档", page)
        self.assertNotIn('id="shorten"', page)

    def test_first_longest_gap(self):
        self.assertEqual(longest_common_gap({"甲": [(10, 15)]}, 5, 20), (5, 10))

    def test_pasted_time_formats(self):
        raw = "\ufeff甲 ｜ 9：30 至 10:00；12:00 – 13:00\n乙 |"
        self.assertEqual(parse_people(raw), {"甲": [(570, 600), (720, 780)], "乙": []})
        with self.assertRaises(ValueError):
            parse_people("甲 | ，")

    def test_chinese_input_method_characters(self):
        for dash in "－−〜到":
            with self.subTest(dash=dash):
                self.assertEqual(parse_people(f"甲 | 9：00{dash}10:00"), {"甲": [(540, 600)]})
        self.assertIn("全员可参加", render({"start": "9：00", "end": " 18:00 "}))

    def test_idle_connection_does_not_block(self):
        root = Path(__file__).resolve().parent.parent
        with subprocess.Popen([sys.executable, str(root / "app.py"), "--no-browser"],
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              text=True) as process:
            try:
                url = process.stdout.readline().split()[1]
                port = int(url.rstrip("/").rsplit(":", 1)[1])
                with socket.create_connection(("127.0.0.1", port)):
                    with urlopen(url, timeout=5) as response:
                        self.assertEqual(response.status, 200)
            finally:
                process.kill()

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
            # Independent minute grid for the longest all-member window.
            longest = 0
            run = 0
            expected_gap = None
            for t in range(3, 30):
                occupied = any(a <= t < b for busy in people.values() for a, b in busy)
                run = 0 if occupied else run + 1
                if run > longest:
                    longest = run
                    expected_gap = (t + 1 - run, t + 1)
            self.assertEqual(longest_common_gap(people, 3, 30), expected_gap)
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

