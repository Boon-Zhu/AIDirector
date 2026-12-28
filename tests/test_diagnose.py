from integration import integration
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

import numpy as np


class Diagnostics(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.names = self.root / 'names.json'
        names = ['_neutral', 'eyeBlinkLeft', 'browInnerUp'] + [f'key{i}' for i in range(49)]
        self.names.write_text(json.dumps(dict(names=names, hz=30)))
        self.x = np.zeros((20, 63))
        self.x[:, 55:61] = [1, 0, 0, 0, 1, 0]

    def call(self, *args, success=True):
        motion = self.root / 'motion.npz'
        np.savez(motion, x=self.x)
        result = subprocess.run([sys.executable, '-m', 'aidirector', 'diagnose',
                                 '--motion', motion, '--names', self.names,
                                 '--out', self.root / 'out', *args], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0 if success else 1, result.stdout + result.stderr)
        response = json.loads(result.stdout)
        if success:
            return json.loads(Path(response['report']).read_text(encoding='utf-8'))
        return response['error']

    def test_spike_blink_saccade_and_hold_are_review_cues(self):
        self.x[4, 2] = .7
        self.x[9:11, 1] = 1
        self.x[14:, 62] = .3
        self.x[15:, 55:61] = [0, 1, 0, -1, 0, 0]
        report = self.call()
        cues = {c['channel']: c for c in report['candidates']}
        self.assertEqual(cues['browInnerUp']['range'], [1, 7])
        self.assertEqual(cues['eyeBlinkLeft']['frame'], 9)
        self.assertEqual(cues['gaze.yaw']['frame'], 14)
        self.assertAlmostEqual(cues['head.rotation']['change'], 90)
        self.assertEqual(cues['head.rotation']['unit'], 'deg')
        self.assertEqual(len(cues), 4)
        rows = report['tracks']['before']['frames']
        self.assertEqual(rows[5]['delta']['browInnerUp'], -.7)
        self.assertEqual(rows[19]['delta']['gaze.yaw'], 0)
        self.assertEqual(rows[15]['seconds'], .5)

    def test_saved_render_input_requires_same_source(self):
        import hashlib
        source = self.root / 'motion.npz'
        np.savez(source, x=self.x)
        after = self.root / 'input.json'
        data = dict(names=json.loads(self.names.read_text())['names'], motion=self.x.tolist(),
                    finish='vrm-v1', sha256={'motion': '0' * 64, 'names': hashlib.sha256(self.names.read_bytes()).hexdigest()})
        data['motion'][3][2] = .5
        after.write_text(json.dumps(data))
        self.assertIn('source', self.call('--after', after, success=False))
        data['sha256']['motion'] = hashlib.sha256(source.read_bytes()).hexdigest()
        after.write_text(json.dumps(data))
        report = self.call('--after', after)
        self.assertEqual(report['tracks']['after']['frames'][3]['delta']['browInnerUp'], .5)
        self.assertEqual(report['candidates'][0]['track'], 'after')
        self.assertIn('exists', self.call(success=False).lower())

    def test_bad_ranges_and_invalid_frames_stop_before_blender(self):
        for bounds in [('-1', '1'), ('4', '3'), ('0', '20')]:
            self.assertIn('range', self.call('--frames', *bounds, success=False))
        self.x[6, 58:61] = [1, 0, 0]
        self.assertIn('degenerate head rotation at frame 6', self.call(success=False))
        self.x[0, 1] = np.nan
        self.assertIn('finite', self.call(success=False))
        self.names.unlink()
        self.assertIn('names.json', self.call(success=False))

    def test_preview_respects_render_sampling_for_both_versions(self):
        from aidirector.diagnose import preview
        config = self.root / 'render.toml'
        track = dict(names=json.loads(self.names.read_text())['names'], motion=self.x, sha256={})
        tracks = dict(before=track, after=dict(track, finish='vrm-v1'))

        def capture(settings, folder, payload):
            (folder / 'projection.json').write_text('[]')

        for setting, expected in (('samples=64', 64), ('', 24), ('samples=0', None)):
            config.write_text(f"[render]\nscene='{self.names.as_posix()}'\n{setting}\n"
                              "translation_scale=0.01\ngaze_scale=1.0\n", encoding='utf-8')
            out = self.root / str(expected)
            out.mkdir()
            with patch('aidirector.diagnose.render_video', side_effect=capture) as render:
                if expected:
                    preview(config, tracks, [0, 1], out)
                    self.assertEqual([c.args[2]['samples'] for c in render.call_args_list], [expected] * 2)
                else:
                    with self.assertRaisesRegex(ValueError, 'samples'):
                        preview(config, tracks, [0, 1], out)
                    render.assert_not_called()

    @integration('blender')
    def test_known_poses_in_local_preview(self):
        config = os.getenv('AIDIRECTOR_DIAG_TEST_CONFIG')
        names = os.getenv('AIDIRECTOR_RENDER_TEST_NAMES')
        if not config or not names:
            self.skipTest('set AIDIRECTOR_DIAG_TEST_CONFIG and AIDIRECTOR_RENDER_TEST_NAMES')
        self.names = Path(names)
        brow = json.loads(self.names.read_text())['names'].index('browInnerUp')
        self.x[2:, 52] = 1
        self.x[2:, 55:61] = [0, 1, 0, -1, 0, 0]
        self.x[3:, brow] = 1
        self.x[4:, 62] = .2
        report = self.call('--config', config, '--frames', '2', '4')
        folder = self.root / 'out' / 'before'
        self.assertEqual(sorted(p.name for p in folder.glob('*.png')),
                         ['frame-000003.png', 'frame-000004.png', 'frame-000005.png'])
        self.assertTrue((folder / 'performance.mp4').stat().st_size)
        rows = report['preview']['before']
        self.assertEqual([row['frame'] for row in rows], [2, 3, 4])
        self.assertAlmostEqual(rows[0]['head_step_deg'], 90, places=3)
        self.assertGreater(rows[0]['regions']['brow']['screen']['max_px'], 1)
        self.assertLess(rows[0]['regions']['brow']['local']['max_px'], .01)
        self.assertGreater(rows[1]['regions']['brow']['shapes']['max_px'], 1)
        self.assertLess(rows[1]['regions']['brow']['eyes']['max_px'], .01)
        self.assertGreater(rows[2]['regions']['iris']['eyes']['max_px'], 1)
        self.assertLess(rows[2]['regions']['iris']['shapes']['max_px'], .01)
