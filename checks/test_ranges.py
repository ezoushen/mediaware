import math
import unittest

from llm_media_bridge.ranges import RangePolicy


class RangeTests(unittest.TestCase):
    def setUp(self):
        self.policy = RangePolicy(split_above_s=35, target_s=30.5, context_s=1)

    def test_cutoff_and_coverage(self):
        for duration, count in [
            (0.01, 1), (34.999, 1), (35, 1), (35.001, 2),
            (61, 2), (61.001, 3), (120, 4), (975.967644, 32),
        ]:
            with self.subTest(duration=duration):
                parts = self.policy.plan(duration)
                self.assertEqual(len(parts), count)
                previous = 0
                for part in parts:
                    self.assertEqual(previous, part.start)
                    self.assertGreater(part.end, part.start)
                    self.assertAlmostEqual(part.end - part.start, duration / count)
                    self.assertEqual(part.left, max(0, part.start - 1))
                    self.assertEqual(part.right, min(duration, part.end + 1))
                    self.assertLessEqual(part.right - part.left, 35)
                    previous = part.end
                self.assertEqual(previous, duration)

    def test_independent_policy(self):
        other = RangePolicy(split_above_s=90, target_s=20, context_s=0)
        self.assertEqual(len(other.plan(80)), 1)
        self.assertEqual(len(self.policy.plan(80)), 3)
        self.assertEqual(other.plan(100)[1], (20, 40, 20, 40))

    def test_invalid_inputs(self):
        for duration in (0, -1, math.inf, math.nan):
            with self.assertRaises(ValueError):
                self.policy.plan(duration)
        for values in [(0, 0, 0), (10, 15, 0), (10, 5, -1), (math.inf, 1, 0)]:
            with self.assertRaises(ValueError):
                RangePolicy(*values)
