import itertools
import unittest

from tools.brow_study import candidate, comparison


class BrowStudyTests(unittest.TestCase):
    def test_same_old_lift_opposite_new_slopes(self):
        poses = comparison()
        self.assertEqual(len(poses), 36)
        self.assertEqual(poses['browInnerUp1old']['上左'], poses['browOuterUpLeft1old']['上左'])
        self.assertGreater(poses['browInnerUp1new']['困る左'], 0)
        self.assertGreater(poses['browOuterUpLeft1new']['怒り左'], 0)
        self.assertFalse(any(v for k, v in poses['browOuterUpLeft1new'].items() if k.endswith('右')))

    def test_endpoint_fit_and_side_isolation(self):
        for inner, down, outer in itertools.product((0, .25, .5, .75, 1), repeat=3):
            w = candidate(dict(browInnerUp=inner, browDownLeft=down, browOuterUpLeft=outer))
            self.assertTrue(all(0 <= v <= 1 for v in w.values()))
            self.assertEqual(w['上左'] * w['下左'], 0)
            self.assertEqual(w['怒り左'] * w['困る左'], 0)
            for side, d, o in [('左', down, outer), ('右', 0, 0)]:
                lift = 7.248 * w['上' + side] - 15.447 * w['下' + side]
                steep, droop, arch = (w[k + side] for k in ('怒り', '困る', 'にこり'))
                head = lift - 11.871 * steep + .718 * droop + .487 * arch
                tail = lift + .651 * steep - 4.823 * droop - 1.509 * arch
                self.assertAlmostEqual(head, .18 * (41.526 * inner - 50.777 * d - 13.357 * o))
                self.assertAlmostEqual(tail, .18 * (33.521 * o - 35.126 * d))
