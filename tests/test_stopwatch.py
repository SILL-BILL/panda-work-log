import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from panda_work_log.stopwatch import Stopwatch, format_elapsed, rounded_minutes


class StopwatchTests(unittest.TestCase):
    def setUp(self):
        self.now = 0.0
        self.watch = Stopwatch(lambda: self.now)

    def test_start_and_running_stop(self):
        self.watch.start()
        self.now = 90.25
        self.assertEqual(self.watch.elapsed, 90.25)
        self.assertEqual(self.watch.stop(), 90.25)
        self.now = 1000
        self.assertEqual(self.watch.elapsed, 90.25)
        self.assertEqual(self.watch.state, "stopped")

    def test_repeated_pause_resume_excludes_breaks(self):
        self.watch.start()
        self.now = 2535
        self.watch.pause()
        self.now += 600
        self.assertEqual(self.watch.elapsed, 2535)
        self.watch.resume()
        self.now += 10
        self.watch.pause()
        self.now += 120
        self.watch.resume()
        self.now += 15
        self.watch.pause()
        self.now += 100
        self.assertEqual(self.watch.stop(), 2560)

    def test_reset_and_restart(self):
        self.watch.start()
        self.now = 60
        self.watch.reset()
        self.assertEqual(self.watch.elapsed, 0)
        self.assertEqual(self.watch.state, "idle")
        self.watch.start()
        self.now += 10
        self.watch.stop()
        self.watch.start()
        self.now += 5
        self.assertEqual(self.watch.elapsed, 5)

    def test_repeated_and_invalid_actions_do_not_change_elapsed(self):
        self.watch.pause()
        self.watch.resume()
        self.assertEqual(self.watch.stop(), 0)
        self.watch.start()
        self.now = 5
        self.watch.start()
        self.assertEqual(self.watch.elapsed, 5)
        self.watch.pause()
        self.now = 30
        self.watch.pause()
        self.assertEqual(self.watch.elapsed, 5)

    def test_elapsed_format(self):
        self.assertEqual(format_elapsed(0), "00:00:00")
        self.assertEqual(format_elapsed(5415.9), "01:30:15")
        self.assertEqual(format_elapsed(360000), "100:00:00")

    def test_minute_rounding_boundaries(self):
        for seconds, expected in ((0, 0), (29.99, 0), (30, 1), (5849, 97), (5850, 98), (5862, 98), (3590, 60)):
            with self.subTest(seconds=seconds):
                self.assertEqual(rounded_minutes(seconds), expected)


if __name__ == "__main__":
    unittest.main()
