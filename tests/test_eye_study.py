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
            for mode in ("area", "joint", "lower", "joint2"):
                w = eyelids(dict(zip(names, values)), mode)
                self.assertTrue(all(0 <= x <= 1 for x in w.values()))
                for suffix in ("", "右"):
                    total = w["まばたき"] + w["ウィンク２" + suffix] + w["ウィンク" + suffix]
                    self.assertLessEqual(total + w["びっくり"], 1.000001)

    def test_joint2_preserves_isolated_actions_and_strong_blinks(self):
        for blink, squint in itertools.product((0, .15, .5, .6, 1), (0, .7)):
            if blink == .15 and squint:
                continue
            channels = dict(eyeBlinkLeft=blink, eyeBlinkRight=blink,
                            eyeSquintLeft=squint, eyeSquintRight=squint)
            self.assertEqual(eyelids(channels, "joint2"), eyelids(channels))

    def test_joint2_does_not_transfer_relief_to_other_eye(self):
        channels = dict(eyeBlinkLeft=.16, eyeBlinkRight=.13, eyeSquintLeft=.68)
        w = eyelids(channels, "joint2")
        self.assertLess(w["まばたき"] + w["ウィンク２"], .08)
        self.assertAlmostEqual(w["まばたき"] + w["ウィンク２右"], .13)
        self.assertEqual(w["下眼上"], 0)

    def test_joint2_weak_blink_still_closes_progressively(self):
        for s in (.25, .68, 1.):
            previous = 0.
            for i in range(101):
                w = eyelids(dict(eyeBlinkLeft=i / 100, eyeSquintLeft=s), "joint2")
                self.assertGreaterEqual(w["ウィンク２"], previous)
                previous = w["ウィンク２"]
