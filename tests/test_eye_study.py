import itertools
import unittest

from tools.eye_study import eyelids


class EyeStudyTests(unittest.TestCase):
    def test_only_blink_squint_and_wide_drive_lids(self):
        extra = dict(eyeLookUpLeft=1, cheekSquintRight=1, browDownLeft=.6,
                     mouthSmileLeft=1, eyeLookDownRight=.5)
        self.assertFalse(any(eyelids(extra).values()))
        self.assertEqual(set(eyelids(extra)), {
            "まばたき", "ウィンク２", "ウィンク２右", "ウィンク", "ウィンク右",
            "下眼上", "びっくり"})

    def test_blink_reconstructs_both_sides_without_curved_pose(self):
        for left, right in itertools.product((0., .25, .75, 1.), repeat=2):
            w = eyelids(dict(eyeBlinkLeft=left, eyeBlinkRight=right))
            self.assertAlmostEqual(w["まばたき"] + w["ウィンク２"], left)
            self.assertAlmostEqual(w["まばたき"] + w["ウィンク２右"], right)
            self.assertEqual(w["ウィンク"] + w["ウィンク右"] + w["下眼上"], 0)

    def test_unilateral_squint_and_full_blink(self):
        w = eyelids(dict(eyeSquintLeft=.7))
        self.assertGreater(w["ウィンク"], 0)
        self.assertEqual(w["ウィンク右"] + w["下眼上"], 0)
        w = eyelids(dict(eyeBlinkRight=1, eyeSquintLeft=1, eyeSquintRight=1,
                         eyeWideLeft=1, eyeWideRight=1))
        self.assertEqual(w["ウィンク２右"], 1)
        self.assertEqual(w["ウィンク右"] + w["下眼上"] + w["びっくり"], 0)

    def test_travel_budget_for_combinations(self):
        names = [k + side for k in ("eyeBlink", "eyeSquint", "eyeWide")
                 for side in ("Left", "Right")]
        for values in itertools.product((0., .5, 1.), repeat=6):
            for mode in ("area", "joint", "lower"):
                w = eyelids(dict(zip(names, values)), mode)
                self.assertTrue(all(0 <= x <= 1 for x in w.values()))
                for suffix in ("", "右"):
                    total = w["まばたき"] + w["ウィンク２" + suffix] + w["ウィンク" + suffix]
                    self.assertLessEqual(total + w["びっくり"], 1.000001)
