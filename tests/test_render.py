from integration import integration
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class RenderCLI(unittest.TestCase):
    def test_missing_configuration_is_reported_as_json(self):
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run([sys.executable, '-m', 'aidirector', 'render', '--config', str(Path(directory) / 'missing.toml'), '--motion', 'missing.npz', '--names', 'missing.json', '--out', str(Path(directory) / 'out')], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout)['status'], 'error')

    def test_invalid_motion_is_rejected_without_launching_blender(self):
        import numpy as np
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / 'config.toml'
            executable = sys.executable.replace('\\', '/')
            scene = root / 'scene.blend'
            scene.touch()
            config.write_text(f'[render]\nblender = "{executable}"\nffmpeg = "{executable}"\nscene = "{scene.as_posix()}"\ntranslation_scale = 0.01\ngaze_scale = 1.0\n', encoding='utf-8')
            names = root / 'names.json'
            names.write_text(json.dumps({'names': ['_neutral'] + [f'key{i}' for i in range(51)], 'hz': 30}), encoding='utf-8')
            motion = root / 'motion.npz'
            np.savez(motion, x=np.zeros((2, 62)))
            result = subprocess.run([sys.executable, '-m', 'aidirector', 'render', '--config', str(config), '--motion', str(motion), '--names', str(names), '--out', str(root / 'out')], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('(frames, 63)', json.loads(result.stdout)['error'])
            self.assertFalse((root / 'out').exists())


    @integration('blender')
    def test_known_poses_in_real_blender_artifacts(self):
        import os
        import numpy as np
        config = os.environ.get('AIDIRECTOR_RENDER_TEST_CONFIG')
        names = os.environ.get('AIDIRECTOR_RENDER_TEST_NAMES')
        if not config or not names:
            self.skipTest('set AIDIRECTOR_RENDER_TEST_CONFIG and AIDIRECTOR_RENDER_TEST_NAMES')
        import tomllib
        settings = tomllib.loads(Path(config).read_text(encoding='utf-8'))['render']
        shape = json.loads(Path(names).read_text(encoding='utf-8'))['names']
        data = np.zeros((6, 63), dtype=np.float32)
        data[:, 55:61] = [1, 0, 0, 0, 1, 0]
        data[1, shape.index('jawOpen')] = 1
        data[2, 52] = 1
        data[3, 55:61] = [0, 1, 0, -1, 0, 0]
        data[4, 61] = .2
        data[5, 62] = .2
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            motion = root / 'known.npz'
            np.savez(motion, x=data)
            result = subprocess.run([sys.executable, '-m', 'aidirector', 'render', '--config', config, '--motion', str(motion), '--names', names, '--out', str(root / 'out')], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            output = json.loads(result.stdout)
            self.assertEqual(output['frames'], 6)
            self.assertTrue(Path(output['video']).is_file())
            inspected = subprocess.run([settings['blender'], '-b', output['scene'], '--python-exit-code', '1', '--python', str(Path(__file__).with_name('blender_inspect.py'))], capture_output=True, text=True)
            self.assertEqual(inspected.returncode, 0, inspected.stdout + inspected.stderr)
            values = json.loads(next(line.split('=', 1)[1] for line in inspected.stdout.splitlines() if line.startswith('INSPECT_JSON=')))
            f = values['frames']
            self.assertEqual((values['fps'], values['end']), (30, 6))
            self.assertAlmostEqual(f[1]['jaw'], 1)
            self.assertGreater(f[2]['head'][0], f[0]['head'][0] + .005)
            self.assertGreater(f[3]['rotated_right'][1], .9)
            self.assertGreater(f[4]['iris'][1], f[0]['iris'][1] + .001)
            self.assertGreater(f[5]['iris'][0], f[0]['iris'][0] + .001)
