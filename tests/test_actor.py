import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class ActorCLI(unittest.TestCase):
    def test_missing_config_is_reported_as_json(self):
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(
                [sys.executable, '-m', 'aidirector.actor', 'validate', '--config',
                 str(Path(directory) / 'missing.toml')],
                capture_output=True, text=True,
            )
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout)['status'], 'error')

    def test_incomplete_actor_configuration_reports_missing_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / 'config.toml'
            config.write_text('[actor]\n', encoding='utf-8')
            result = subprocess.run(
                [sys.executable, '-m', 'aidirector.actor', 'validate', '--config', str(config)],
                capture_output=True, text=True,
            )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('blender', json.loads(result.stdout)['error'])

    def test_missing_asset_is_reported_without_starting_blender(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / 'config.toml'
            config.write_text('[actor]\nblender = "missing-blender"\nasset = "missing.vrm"\noutput = "output"\n', encoding='utf-8')
            result = subprocess.run([sys.executable, '-m', 'aidirector.actor', 'validate', '--config', str(config)], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout)['status'], 'error')


if __name__ == '__main__':
    unittest.main()
