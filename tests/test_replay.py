import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

class ReplayTests(unittest.TestCase):
    def test_freeze_rejects_missing_prepared_inputs(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            result = subprocess.run([sys.executable, '-m', 'aidirector', 'perform', 'freeze', '--prepared', str(root), '--notes', str(root / 'notes.json'), '--actor-asset', str(root / 'scene'), '--out', str(root / 'frozen'), '--seeds', '17', '23', '42'], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(json.loads(result.stdout)['stage'], 'freeze')
            self.assertFalse((root / 'frozen' / 'motion.npz').exists())
    def test_replay_rejects_tampered_input_and_preserves_plan(self):
        import hashlib
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            prepared = root / 'prepared'
            prepared.mkdir()
            source = root / 'ldn' / 'strata'
            source.mkdir(parents=True)
            (source / 'generate.py').write_text('# source', encoding='utf-8')
            (source / 'notes.py').write_text('def validate_track(track): pass')
            (source / 'vocabulary.py').write_text('VOCABULARY = {}')
            for name in ('checkpoint', 'scene', 'names', 'gpt', 'sovits', 'reference'):
                (root / name).write_bytes(name.encode())
            (root / 'speech.toml').write_text('[speech]\ngpt_weights="gpt"\nsovits_weights="sovits"\nref_audio="reference"\n', encoding='utf-8')
            (root / 'ldn.toml').write_text('[ldn]\nsource="ldn"\n', encoding='utf-8')
            (root / 'render.toml').write_text('[render]\nscene="scene"\n', encoding='utf-8')
            config = {'speech_config': str(root / 'speech.toml'), 'ldn_source': str(root / 'ldn'), 'ldn_config': str(root / 'ldn.toml'), 'checkpoint': str(root / 'checkpoint'), 'render_config': str(root / 'render.toml'), 'names': str(root / 'names')}
            (prepared / 'config.json').write_text(json.dumps(config), encoding='utf-8')
            (prepared / 'input.json').write_text('{}', encoding='utf-8')
            (prepared / 'dialogue.json').write_text('{}', encoding='utf-8')
            (prepared / 'dialogue.wav').write_bytes(b'dialogue')
            (prepared / 'timeline.wav').write_bytes(b'timeline')
            (prepared / 'manifest.json').write_text('{}', encoding='utf-8')
            (prepared / 'timeline.script.json').write_text('{}', encoding='utf-8')
            sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
            timeline = {'n_frames': 30, 'audio_sha256': sha(prepared / 'timeline.wav'), 'manifest_sha256': sha(prepared / 'manifest.json'), 'segments': [{'audio_sha256': sha(prepared / 'dialogue.wav')}], 'script': {}}
            (prepared / 'timeline.json').write_text(json.dumps(timeline), encoding='utf-8')
            notes = root / 'notes.json'
            notes.write_text('{"hz":30,"n_frames":30,"state":[],"event":[]}', encoding='utf-8')
            doc = root / '编排.md'
            doc.write_text('演出安排', encoding='utf-8')
            frozen = root / 'frozen'
            cmd = [sys.executable, '-m', 'aidirector', 'perform']
            result = subprocess.run(cmd + ['freeze', '--prepared', str(prepared), '--notes', str(notes), '--actor-asset', str(root / 'scene'), '--document', str(doc), '--out', str(frozen), '--seeds', '17', '23', '42'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            plan = json.loads((frozen / 'plan.json').read_text(encoding='utf-8'))
            self.assertEqual(plan['seeds'], [17, 23, 42])
            self.assertEqual(plan['documents']['document-00.md'], '编排.md')
            self.assertEqual(plan['actor_asset']['sha256'], sha(root / 'scene'))
            retry = subprocess.run(cmd + ['freeze', '--prepared', str(prepared), '--notes', str(notes), '--actor-asset', str(root / 'scene'), '--out', str(frozen), '--seeds', '17', '23', '42'], capture_output=True, text=True)
            self.assertNotEqual(retry.returncode, 0)
            self.assertEqual(json.loads((frozen / 'plan.json').read_text(encoding='utf-8')), plan)
            self.assertEqual(plan['speech_resources']['gpt_weights']['sha256'], sha(root / 'gpt'))
            (frozen / 'timeline.wav').write_bytes(b'tampered')
            output = root / 'replay'
            result = subprocess.run(cmd + ['replay', '--plan', str(frozen / 'plan.json'), '--out', str(output), '--seed', '17'], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('changed', json.loads(result.stdout)['error'])
            self.assertFalse(output.exists())
            self.assertEqual(json.loads((frozen / 'plan.json').read_text(encoding='utf-8')), plan)
