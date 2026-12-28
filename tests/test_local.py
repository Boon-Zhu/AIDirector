import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from aidirector.test import run


class LocalChecks(unittest.TestCase):
    def test_failure_and_empty_suite_are_nonzero(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stderr(io.StringIO()) as err, \
                contextlib.redirect_stdout(io.StringIO()):
            root = Path(tmp)
            self.assertEqual(run(['unit'], root), 1)
            (root / 'test_intentional_failure.py').write_text(
                'import unittest\nclass Example(unittest.TestCase):\n'
                '    def test_failure(self): self.fail("marker")\n')
            self.assertEqual(run(['unit'], root), 1)
            self.assertIn('marker', err.getvalue())
            sys.modules.pop('test_intentional_failure', None)
            sys.path.remove(tmp)

    def test_missing_render_and_private_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / 'local.toml'
            config.write_text("[local]\nrender_config='SECRET_PATH.toml'")
            cmd = [sys.executable, '-m', 'aidirector', 'doctor', '--config', config, '--stage']
            result = subprocess.run(cmd + ['render'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertNotIn('SECRET_PATH', result.stdout)
            self.assertIn('unchecked', {r['status'] for r in json.loads(result.stdout)['checks']})
            self.assertEqual(subprocess.run(cmd + ['project'], capture_output=True).returncode, 0)

    def test_actor_failure_does_not_print_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / 'local.toml'
            config.write_text("[local]\npmx='SECRET_ACTOR.json'")
            result = subprocess.run([sys.executable, '-m', 'aidirector', 'doctor',
                                     '--config', config, '--stage', 'pmx'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertNotIn('SECRET_ACTOR', result.stdout)
            self.assertIn('actor assets', result.stdout)

    def test_selected_suite_cannot_silently_skip(self):
        env = os.environ.copy()
        env.pop('AIDIRECTOR_LDN_SOURCE', None)
        result = subprocess.run([sys.executable, '-m', 'aidirector', 'test', '--suite', 'official'],
                                capture_output=True, text=True, env=env)
        self.assertEqual(result.returncode, 1)
        self.assertIn('skipped', result.stdout)
        self.assertIn(str(Path.cwd()), result.stdout)
