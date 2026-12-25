import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

class PerformTests(unittest.TestCase):
    def test_missing_config_reports_stage(self):
        with tempfile.TemporaryDirectory() as d:
            p = subprocess.run([sys.executable, '-m', 'aidirector', 'perform', 'prepare', '--config', str(Path(d)/'missing.toml'), '--text', '好。', '--out', str(Path(d)/'run')], capture_output=True, text=True)
            self.assertNotEqual(p.returncode, 0)
            self.assertEqual(json.loads(p.stdout)['stage'], 'configuration')

    def test_finish_rejects_changed_timeline_audio_before_motion(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / 'config.json').write_text('{}', encoding='utf-8')
            (root / 'timeline.json').write_text(json.dumps({'n_frames': 30, 'audio_sha256': 'original', 'script': {}}), encoding='utf-8')
            (root / 'timeline.wav').write_bytes(b'changed')
            (root / 'timeline.script.json').write_text('{}', encoding='utf-8')
            notes = root / 'input-notes.json'
            notes.write_text(json.dumps({'n_frames': 30, 'hz': 30}), encoding='utf-8')
            p = subprocess.run([sys.executable, '-m', 'aidirector', 'perform', 'finish', '--out', d, '--notes', str(notes), '--actor-asset', str(root / 'scene')], capture_output=True, text=True)
            self.assertNotEqual(p.returncode, 0)
            self.assertIn('audio', json.loads(p.stdout)['error'].lower())
            self.assertFalse((root / 'motion.npz').exists())
