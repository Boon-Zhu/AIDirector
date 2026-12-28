import itertools
import unittest

from tools.brow_study import candidate, comparison, stronger


class BrowStudyTests(unittest.TestCase):
    def test_stronger_bilateral_travel_and_one_sided_limits(self):
        self.assertFalse(any(stronger({}).values()))
        for channel, key in [('browDown', '下'), ('browOuterUp', '怒り')]:
            one = {channel + 'Left': 1}
            w = stronger(one)
            self.assertGreater(w[key + '左'], candidate(one)[key + '左'])
            self.assertFalse(any(v for k, v in w.items() if not k.endswith('左')))
        both = stronger(dict(browOuterUpLeft=1, browOuterUpRight=1))
        self.assertAlmostEqual(both['怒り'] + both['怒り左'], .32 * 46.878 / 12.522)
        self.assertGreater(both['上'] + both['上左'], 1)
        raised = stronger(dict(browInnerUp=1))
        self.assertAlmostEqual(raised['困る'] + raised['困る右'], .32 * 41.526 / 7.537)

    def test_shared_keys_never_exceed_requested_travel(self):
        names = ['browInnerUp', 'browDownLeft', 'browDownRight', 'browOuterUpLeft', 'browOuterUpRight']
        for levels in itertools.product((0, .5, 1), repeat=5):
            values = dict(zip(names, levels))
            w = stronger(values)
            self.assertTrue(all(0 <= v <= 1 for v in w.values()))
            for k, v in candidate(values).items():
                actual = w[k] + w[k[:-1]]
                self.assertAlmostEqual(actual, min(v * .32 / .18, 1 + w[k[:-1]]))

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
