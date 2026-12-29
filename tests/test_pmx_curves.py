import io
import json
from pathlib import Path
import struct
import tempfile
import unittest

import numpy as np

from aidirector.perform import digest
from aidirector.pmx import replay
from tools.pmx_curves import calibrated_tracks, tracks, write_vmd


class PmxCurvesTests(unittest.TestCase):
    def setUp(self):
        self.names = ('_neutral jawOpen mouthClose mouthPucker mouthFunnel '
                      'browInnerUp eyeBlinkLeft eyeBlinkRight eyeWideLeft eyeWideRight '
                      'mouthSmileLeft mouthSmileRight mouthFrownLeft mouthFrownRight '
                      'browDownLeft browDownRight browOuterUpLeft browOuterUpRight '
                      'eyeSquintLeft eyeSquintRight').split()
        self.motion = np.zeros((2, 63))

    def test_replay_brow_variants_only_change_brow_keys(self):
        names = self.names + [f'other{i}' for i in range(52 - len(self.names))]
        self.motion[1, names.index('browOuterUpLeft')] = 1.1
        self.motion[1, names.index('eyeBlinkLeft')] = .6
        self.motion[1, names.index('jawOpen')] = .2
        self.motion[1, 62] = .08
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / 'names.json').write_text(json.dumps(dict(names=names, hz=30)))
            np.savez(base / 'raw.npz', x=self.motion)
            src = dict(names='names.json', motion='raw.npz', input='input.json')
            hashes = {k: digest(base / src[k]) for k in ('motion', 'names')}
            path = base / src['input']
            path.write_text(json.dumps(dict(names=names, finish='vrm-v3', gaze_scale=1.5,
                                            motion=self.motion.tolist(), sha256=hashes)))
            src['sha256'] = digest(path)
            original = replay(base, src, (1, 1))[0]
            baseline, = replay(base, src, (1, 1), brows='v3', eyes='b2')
            legacy, = replay(base, src, (1, 1), brows='v3')
            self.assertEqual(baseline['motion'], legacy['motion'])
            w = baseline['weights']
            self.assertAlmostEqual(w['ウィンク２'], .6)
            self.assertEqual(w['ウィンク２右'], 0)
            self.assertEqual(w['ウィンク'], 0)
            self.assertNotIn('笑い', w)
            self.assertNotIn('ジト目', w)
            for key, value in legacy['weights'].items():
                if key not in ('まばたき', 'ウィンク', 'ウィンク右', 'びっくり', '笑い', 'ジト目', '下眼上'):
                    self.assertEqual(w[key], value)
            for version, expected in [('v1', .674), ('v2', 1.), ('v3', 1.)]:
                pose, = replay(base, src, (1, 1), brows=version)
                self.assertEqual(pose['frame'], 1)
                self.assertEqual(pose['motion'], original['motion'])
                self.assertAlmostEqual(pose['weights']['怒り左'], expected, places=3)
                self.assertEqual(pose['weights']['怒り右'], 0)
                for key, value in original['weights'].items():
                    if key not in ('上左', '下左', '上右', '下右'):
                        self.assertEqual(pose['weights'][key], value)
            path.write_text(path.read_text() + ' ')
            with self.assertRaisesRegex(ValueError, 'source mismatch'):
                replay(base, src, (0, 1), brows='v2')

    def test_blink_and_wink_share_budget(self):
        self.motion[:, self.names.index('eyeBlinkLeft')] = [1, .2]
        self.motion[:, self.names.index('eyeBlinkRight')] = [.5, 1]
        self.motion[:, self.names.index('eyeWideLeft')] = 1
        original = self.motion.copy()
        w = tracks(self.names, self.motion, False)['weights']
        self.assertEqual(w['まばたき'], [.5, .2])
        self.assertEqual(w['ウィンク'], [.5, 0])
        self.assertEqual(w['ウィンク右'], [0, .8])
        self.assertEqual(w['びっくり'], [0, 0])
        np.testing.assert_array_equal(self.motion, original)

    def test_adjusted_mouth_and_vmd_layout(self):
        self.motion[:, 1:4] = [[.5, .25, .5], [.1, .2, 1]]
        w = tracks(self.names, self.motion, True)['weights']
        self.assertEqual(w['あ'], [.375, 0])
        self.assertEqual(w['お'], [.375, 0])
        stream = io.BytesIO()
        write_vmd(stream, w)
        data = stream.getvalue()
        self.assertEqual(struct.unpack_from('<II', data, 50), (0, 24))
        self.assertEqual(data[58 + 24 * 23:], bytes(16))
        for i, (key, frame, weight) in enumerate(struct.iter_unpack('<15sIf', data[58:-16])):
            name = key.rstrip(b'\0').decode('cp932')
            self.assertEqual(frame, i % 2)
            self.assertEqual(weight, w[name][frame])

    def test_squint_preserves_wink_and_full_blink(self):
        for side in ('Left', 'Right'):
            self.motion[:, self.names.index('eyeSquint' + side)] = 1
        self.motion[:, self.names.index('eyeBlinkLeft')] = [.4, 1]
        self.motion[:, self.names.index('eyeBlinkRight')] = [.2, 1]
        self.motion[:, self.names.index('eyeWideLeft')] = .5
        original = self.motion.copy()
        w = calibrated_tracks(self.names, self.motion)['weights']
        self.assertAlmostEqual(w['ウィンク'][0], .29)
        self.assertGreater(w['ジト目'][0], 0)
        self.assertEqual(w['ジト目'][1], 0)
        for i in range(2):
            self.assertAlmostEqual(sum(w[k][i] for k in (
                'まばたき', 'ウィンク', 'びっくり', 'ジト目')), 1)
        np.testing.assert_array_equal(self.motion, original)

    def test_zero_squint_changes_only_vowel_opening(self):
        self.motion[:, 1:4] = [[.5, .25, .5], [.1, .2, 1]]
        old = tracks(self.names, self.motion, True)['weights']
        new = calibrated_tracks(self.names, self.motion)['weights']
        self.assertEqual(new['ジト目'], [0, 0])
        for key, values in old.items():
            factor = .8 if key in ('あ', 'お') else 1
            np.testing.assert_allclose(new[key], factor * np.array(values))

    def test_lower_lids_follow_upward_gaze_without_redirecting_eyes(self):
        for side in ('Left', 'Right'):
            self.motion[:, self.names.index('eyeSquint' + side)] = .55
        self.motion[:, 61] = [0, .1]
        original = self.motion.copy()
        w = calibrated_tracks(self.names, self.motion, lower_lids=True)['weights']
        self.assertLess(w['ジト目'][1], w['ジト目'][0])
        self.assertLess(w['笑い'][1], w['笑い'][0])
        self.assertGreater(w['下眼上'][1], w['下眼上'][0])
        np.testing.assert_array_equal(self.motion, original)

    def test_lower_lids_do_not_stack_on_full_blink_or_wink(self):
        for side in ('Left', 'Right'):
            self.motion[:, self.names.index('eyeSquint' + side)] = 1
        self.motion[:, self.names.index('eyeBlinkLeft')] = 1
        self.motion[:, self.names.index('eyeBlinkRight')] = [1, 0]
        w = calibrated_tracks(self.names, self.motion, lower_lids=True)['weights']
        self.assertEqual(w['下眼上'], [0, 0])
        self.assertEqual(w['ジト目'], [0, 0])
        self.assertEqual(w['ウィンク'], [0, 1])
        self.assertEqual(w['まばたき'], [.85, 0])
        self.assertEqual(w['笑い'], [.15, 0])
