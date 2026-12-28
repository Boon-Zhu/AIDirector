from integration import integration
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


@unittest.skipUnless(os.environ.get('AIDIRECTOR_LDN_SOURCE'), 'set AIDIRECTOR_LDN_SOURCE for official LDN validation')
class NotesValidationTest(unittest.TestCase):
    @integration('official')
    def test_valid_and_invalid_notes_against_timeline(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            timeline = root / 'timeline.json'
            notes = root / 'notes.json'
            timeline.write_text(json.dumps({'hz': 30, 'n_frames': 90}), encoding='utf-8')
            track = {'hz': 30, 'n_frames': 90, 'rest': {}, 'reference': {'head_rotation': {'x': 0, 'y': 0, 'z': 0}}, 'tendency': None, 'state': [], 'event': []}
            def run():
                notes.write_text(json.dumps(track), encoding='utf-8')
                return subprocess.run([sys.executable, '-m', 'aidirector', 'ldn', 'validate', '--source', os.environ['AIDIRECTOR_LDN_SOURCE'], '--timeline', str(timeline), '--notes', str(notes)], capture_output=True, text=True)
            result = run()
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(json.loads(result.stdout)['status'], 'ok')
            track['state'] = [dict(family='eyelid', layer='state', t=[0, .1, .2, .3],
                                   level='slight', dir='widened', value=.24)]
            result = run()
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(json.loads(result.stdout)['expected_sign'], '-')
            track['state'][0]['value'] = -.24
            self.assertEqual(run().returncode, 0)
            track['n_frames'] = 89
            result = run()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('timeline', json.loads(result.stdout)['error'])
            track['n_frames'] = 90
            track['state'] = [{'family': 'invented', 'layer': 'state', 't': [0, 0.1, 0.2, 0.3], 'level': 'slight'}]
            result = run()
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(json.loads(result.stdout)['status'], 'error')
