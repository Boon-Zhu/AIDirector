from integration import integration
"""Actor finishing operates on a copy of the raw performance."""
import tempfile
import unittest
import wave
from pathlib import Path

import numpy as np

from aidirector.finish import finish_motion


class FinishingTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.audio = Path(temp.name) / 'timeline.wav'
        with wave.open(str(self.audio), 'wb') as wav:
            wav.setparams((1, 2, 30000, 0, 'NONE', ''))
            wav.writeframes(np.repeat([0, 0, 0, 10000, 10000], 1000).astype('<i2').tobytes())
        self.names = ['_neutral', 'jawOpen', 'mouthPucker', 'mouthSmileRight', 'eyeBlinkLeft']
        self.raw = np.full((5, 63), .6)

    def apply(self, visemes):
        return finish_motion(self.raw, self.names, visemes, self.audio)

    def test_stationary_head_keeps_rotation_gaze_blinks_and_original(self):
        out = self.apply(['sil'] * 5)
        np.testing.assert_array_equal(out[:, 52:55], 0)
        np.testing.assert_array_equal(out[:, 55:], self.raw[:, 55:])
        np.testing.assert_array_equal(out[:, 4], self.raw[:, 4])
        self.assertLess(out[:, 1].max(), .05)
        self.assertLess(out[:, 3].max(), .25)
        np.testing.assert_array_equal(self.raw, .6)

    def test_closure_rounding_and_energy(self):
        out = self.apply(['AA', 'AA', 'PP', 'UU', 'AA'])
        np.testing.assert_array_equal(out[2, 1:4], 0)
        self.assertGreater(out[3, 2], out[0, 2])
        self.assertGreater(out[4, 1], out[0, 1])

    def test_invalid_tracks_stop_before_render(self):
        for invalid in [['sil'], ['?'] * 5, None, [[]] * 5]:
            with self.assertRaises(ValueError):
                self.apply(invalid)
        self.raw = self.raw[:2]
        with self.assertRaisesRegex(ValueError, 'timeline length'):
            self.apply(['AA'] * 2)

    @integration('blender')
    def test_finished_blender_scene(self):
        self.check_scene(False)

    @integration('blender')
    def test_stabilized_blender_scene(self):
        self.check_scene(True)

    @integration('blender')
    def test_expression_gain_round_trip_in_blender_and_diagnostics(self):
        self.check_scene(True, gain=True)

    def check_scene(self, stabilize, gain=False):
        import json
        import os
        import subprocess
        import sys
        import tomllib

        config = os.getenv('AIDIRECTOR_RENDER_TEST_CONFIG')
        names = os.getenv('AIDIRECTOR_RENDER_TEST_NAMES')
        if not config or not names:
            self.skipTest('requires the calibrated VRM Blender scene')
        blender = tomllib.loads(Path(config).read_text(encoding='utf-8'))['render']['blender']
        root = self.audio.parent
        motion = np.zeros((5, 63))
        motion[:, 55:61] = [1, 0, 0, 0, 1, 0]
        motion[2, 53] = 1.45
        if gain:
            keys = json.loads(Path(names).read_text(encoding='utf-8'))['names']
            motion[2, keys.index('browInnerUp')] = 1
            motion[2, keys.index('eyeSquintRight')] = .7
        if stabilize:
            angle = np.radians(12)
            motion[:, 55:61] = [np.cos(angle), 0, -np.sin(angle), 0, 1, 0]
        np.savez(root / 'test.npz', x=motion)
        (root / 'vis.json').write_text(json.dumps(['sil', 'sil', 'PP', 'AA', 'AA']))
        response = subprocess.check_output([
            sys.executable, '-m', 'aidirector', 'render', '--config', config, '--names', names,
            '--motion', root / 'test.npz', '--audio', self.audio, '--visemes', root / 'vis.json',
            '--out', root / 'out'] + (['--stabilize'] if stabilize else []) +
            (['--smooth-brows', '--brow-gain', '1.6', '--squint-gain', '1.3'] if gain else []), text=True)
        output = json.loads(response)
        report = json.loads(Path(output['report']).read_text(encoding='utf-8'))
        if gain:
            from aidirector.finish import stabilize_motion
            meta = report['expression_gain']
            self.assertEqual((meta['brow'], meta['squint']), (1.6, 1.3))
            ref = stabilize_motion(motion, keys, smooth_brows=True)
            subprocess.run([sys.executable, '-m', 'aidirector', 'diagnose', '--before',
                            root / 'out/input.json', '--out', root / 'scan'], check=True, capture_output=True)
            scan = json.loads((root / 'scan/diagnostics.json').read_text(encoding='utf-8'))
            track = scan['tracks']['before']
            self.assertEqual(track['expression_gain'], meta)
            for name, scale in [('browInnerUp', 1.6), ('eyeSquintRight', 1.3)]:
                values = ref[:, keys.index(name)]
                middle = np.median(values)
                self.assertAlmostEqual(track['frames'][2]['values'][name],
                                       middle + scale * (values[2] - middle))
        else:
            self.assertNotIn('expression_gain', report)
        self.assertTrue(any('Face' in name for name in report['diffuse_materials']))
        inspected = subprocess.check_output([
            blender, '-b', output['scene'], '--python-exit-code', '1', '--python',
            Path(__file__).with_name('blender_inspect.py')], encoding='utf-8', errors='replace')
        frames = json.loads(next(line.split('=', 1)[1] for line in inspected.splitlines()
                                 if line.startswith('INSPECT_JSON=')))['frames']
        np.testing.assert_allclose(frames[0]['head'], frames[2]['head'])
        self.assertEqual(frames[2]['jaw'], 0)
        if stabilize:
            self.assertAlmostEqual(frames[0]['neck_angle'], angle * .28, places=4)
            self.assertAlmostEqual(frames[0]['head_angle'], angle, places=4)
            np.testing.assert_allclose(frames[0]['shoulder'], frames[-1]['shoulder'])
        else:
            self.assertAlmostEqual(frames[0]['neck_angle'], 0)
        self.assertGreater(frames[3]['jaw'], .15)

class StabilizationTests(unittest.TestCase):
    def setUp(self):
        from aidirector.finish import stabilize_motion
        self.stabilize = stabilize_motion
        self.names = ['_neutral'] + [stem + side for stem in (
            'eyeBlink', 'eyeSquint', 'eyeWide', 'eyeLookIn', 'eyeLookOut',
            'eyeLookUp', 'eyeLookDown', 'cheekSquint') for side in ('Left', 'Right')]
        self.names += ['jawOpen', 'mouthSmileLeft', 'browInnerUp']
        self.motion = np.zeros((61, 63))
        self.motion[:, 55:61] = [1, 0, 0, 0, 1, 0]

    def test_reduces_flutter_but_preserves_blink_peak_time_and_gaze_destination(self):
        self.motion[28:33, 1:3] = 1
        self.motion[30, 3:17] = 1
        self.motion[30:, 61:] = [.05, -.1]
        self.motion[1::2, 17:20] = .8
        original = self.motion.copy()
        out = self.stabilize(self.motion, self.names)
        np.testing.assert_array_equal(self.motion, original)
        np.testing.assert_array_equal(out[:, 17:55], original[:, 17:55])
        self.assertEqual(out[:, 1].argmax(), 30)
        self.assertGreater(out[30, 1], .95)
        self.assertLess(abs(np.diff(out[:, 1:17], axis=0)).max(), .5)
        self.assertLess(abs(np.diff(out[:, 61:], axis=0)).max(), .04)
        np.testing.assert_allclose(out[-1, 61:], original[-1, 61:])

    def test_head_spike_is_damped_and_sustained_turn_is_retained(self):
        angle = np.radians(12)
        pose = [np.cos(angle), 0, -np.sin(angle), 0, 1, 0]
        self.motion[10, 55:61] = pose
        self.motion[30:, 55:61] = pose
        out = self.stabilize(self.motion, self.names)
        self.assertLess(abs(out[10, 57]), .04)
        np.testing.assert_allclose(out[-1, 55:61], pose)
        axes = out[:, 55:61].reshape(-1, 2, 3)
        np.testing.assert_allclose(np.linalg.norm(axes, axis=2), 1)
        np.testing.assert_allclose((axes[:, 0] * axes[:, 1]).sum(axis=1), 0, atol=1e-9)

    def test_single_frame_and_invalid_rotation(self):
        np.testing.assert_allclose(self.stabilize(self.motion[:1], self.names), self.motion[:1])
        self.motion[0, 58:61] = [1, 0, 0]
        with self.assertRaisesRegex(ValueError, 'degenerate'):
            self.stabilize(self.motion, self.names)

    def test_brow_option_only_softens_transients_and_preserves_asymmetry(self):
        names = self.names[:-1] + ['mouthClose', 'browInnerUp', 'browDownRight', 'browOuterUpRight',
                              'browDownLeft', 'browOuterUpLeft']
        self.motion[:, 1:20] = .2
        self.motion[30, 20:25] = [.5, .7, .8, .1, .6]
        self.motion[40:, 20:25] = [.2, .4, .1, .7, .5]
        previous = self.stabilize(self.motion, names)
        revised = self.stabilize(self.motion, names, smooth_brows=True)
        np.testing.assert_array_equal(previous[:, 20:25], self.motion[:, 20:25])
        np.testing.assert_array_equal(previous[:, :20], revised[:, :20])
        np.testing.assert_array_equal(previous[:, 25:], revised[:, 25:])
        np.testing.assert_allclose(revised[-1, 20:25], self.motion[-1, 20:25])
        self.assertTrue((revised[30, 20:25] < self.motion[30, 20:25]).all())
        np.testing.assert_allclose(revised[29, 20:25], revised[31, 20:25])
        np.testing.assert_array_equal(revised[:36, 20:25].argmax(axis=0), [30] * 5)

class ExpressionGainTests(unittest.TestCase):
    def setUp(self):
        from aidirector.finish import BROWS, SQUINT
        self.names = ['_neutral', 'eyeBlinkLeft', *reversed(BROWS), 'mouthSmileLeft', *SQUINT]
        self.x = np.random.default_rng(17).random((5, 63))
        self.x[:, 2] = [0, .2, .2, .5, 1]
        self.x[:, 3] = .7
        self.x[:, 8] = [.3, .4, .5, .6, .7]

    def test_full_clip_medians_independent_gains_and_clipping(self):
        from aidirector.finish import expression_gain
        original = self.x.copy()
        result, report = expression_gain(self.x, self.names, brow=1.6, squint=1.3)
        np.testing.assert_array_equal(self.x, original)
        np.testing.assert_allclose(result[:, 2], [0, .2, .2, .68, 1])
        np.testing.assert_array_equal(result[:, 3], .7)
        np.testing.assert_allclose(result[:, 8], [.24, .37, .5, .63, .76])
        self.assertEqual(report['channels'][self.names[2]],
                         dict(median=.2, below_zero=1, above_one=1))
        self.assertEqual(len(report['channels']), 7)
        untouched = [0, 1, 7, *range(10, 63)]
        np.testing.assert_array_equal(result[:, untouched], original[:, untouched])

    def test_unit_gain_bypasses_even_out_of_range_values(self):
        from aidirector.finish import expression_gain
        self.x[0, 2] = -.01
        result, report = expression_gain(self.x, self.names)
        np.testing.assert_array_equal(result, self.x)
        self.assertFalse(report['channels'])
        result, _ = expression_gain(self.x, self.names, squint=1.3)
        np.testing.assert_array_equal(result[:, :8], self.x[:, :8])

    def test_invalid_gains(self):
        from aidirector.finish import expression_gain
        for bad in (.9, float('inf'), float('nan')):
            with self.assertRaisesRegex(ValueError, 'gain'):
                expression_gain(self.x, self.names, brow=bad)
