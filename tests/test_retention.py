import unittest

import numpy as np

from tools.retention import event


class RetentionTests(unittest.TestCase):
    def test_shared_threshold_and_disjoint_peaks(self):
        raw = np.zeros(24)
        raw[10:13] = 1
        filtered = np.zeros_like(raw)
        filtered[9] = .6
        filtered[12:14] = .8
        filtered[14] = .45
        result = event(raw, filtered, (8, 18, 10, .1))
        self.assertEqual(result['shift'], 2)
        self.assertEqual(result['after']['first'], 12)
        self.assertEqual(result['after']['last'], 13)
        self.assertEqual(result['after']['duration'], 2)
        self.assertEqual(result['retention'], .8)

    def test_opposite_direction_is_not_a_positive_event(self):
        x = np.zeros(24)
        x[12] = -1
        result = event(x, x, (8, 18, 10, .1))
        self.assertIsNone(result['retention'])
        self.assertIsNone(result['shift'])
        self.assertEqual(result['before']['min'], -1)

    def test_below_half_peak_has_no_duration(self):
        x = np.zeros(24)
        x[12:19] = 1
        result = event(x, .4*x, (8, 18, 10, .1))
        self.assertTrue(result['before']['truncated'])
        self.assertNotIn('duration', result['after'])
