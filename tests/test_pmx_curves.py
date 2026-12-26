import io
import struct
import unittest

import numpy as np

from tools.pmx_curves import tracks, write_vmd


class PmxCurvesTests(unittest.TestCase):
    def setUp(self):
        self.names = ('_neutral jawOpen mouthClose mouthPucker mouthFunnel '
                      'browInnerUp eyeBlinkLeft eyeBlinkRight eyeWideLeft eyeWideRight '
                      'mouthSmileLeft mouthSmileRight mouthFrownLeft mouthFrownRight '
                      'browDownLeft browDownRight browOuterUpLeft browOuterUpRight').split()
        self.motion = np.zeros((2, 63))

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
