import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

class AlignCLI(unittest.TestCase):
    def test_missing_manifest_fails_without_creating_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'out.json'
            result = subprocess.run([sys.executable, '-m', 'aidirector.align', '--manifest', str(Path(tmp) / 'missing.json'), '--model', 'missing', '--ldn-source', 'missing', '--output', str(output)], capture_output=True, text=True, encoding='utf-8')
            self.assertNotEqual(result.returncode, 0)
            self.assertTrue(json.loads(result.stderr)['error'])
            self.assertFalse(output.exists())
    def test_two_segments_keep_audio_and_insert_pauses(self):
        import os
        import wave
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake = root / 'fake'
            (fake / 'funasr').mkdir(parents=True)
            (fake / 'funasr' / '__init__.py').write_text('''class AutoModel:\n def __init__(self, **kw): pass\n def generate(self, **kw):\n  return [{"text": "你 好", "timestamp": [[100,300],[300,500]]}]\n''', encoding='utf-8')
            (fake / 'strata').mkdir()
            (fake / 'strata' / '__init__.py').write_text('')
            (fake / 'strata' / 'script.py').write_text('''def derive_marks(words): return []\ndef features(track, n_frames, lexical): return None\n''')
            for name in ('a.wav','b.wav'):
                with wave.open(str(root / name), 'wb') as w:
                    w.setparams((1, 2, 30000, 0, 'NONE', 'not compressed'))
                    w.writeframes(b'\x01\x00' * 18000)
            (root / 'model').mkdir()
            manifest = root / 'input.json'
            manifest.write_text(json.dumps({'before_frames': 30, 'between_frames': [15], 'after_frames': 30, 'segments': [{'audio':'a.wav','text':'你好。'}, {'audio':'b.wav','text':'你好。'}]}, ensure_ascii=False), encoding='utf-8')
            out = root / 'result.json'
            env = {**os.environ, 'PYTHONPATH': str(fake)}
            result = subprocess.run([sys.executable, '-m', 'aidirector.align', '--manifest', str(manifest), '--model', str(root / 'model'), '--ldn-source', str(fake), '--output', str(out)], capture_output=True, text=True, encoding='utf-8', env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            record = json.loads(out.read_text(encoding='utf-8'))
            self.assertEqual(json.loads((root / 'result.script.json').read_text(encoding='utf-8')), record['script'])
            self.assertEqual([(w['start_frame'], w['end_frame']) for w in record['script']['words']], [(33,38),(39,44),(66,71),(72,77)])
            self.assertEqual(record['n_frames'], 111)
            with wave.open(str(root / 'result.wav'), 'rb') as wav:
                self.assertEqual(wav.getnframes(), 111000)
                data = wav.readframes(111000)
            self.assertEqual(data[60000:96000], b'\x01\x00' * 18000)
    def test_unalignable_audio_stops_without_any_output(self):
        import os
        import wave
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake = root / 'fake'
            (fake / 'funasr').mkdir(parents=True)
            (fake / 'funasr' / '__init__.py').write_text('''class AutoModel:\n def __init__(self, **kw): pass\n def generate(self, **kw): return [{"text":"你", "timestamp":[[100,200]]}]\n''', encoding="utf-8")
            (fake / 'strata').mkdir()
            (fake / 'strata' / '__init__.py').write_text('')
            (fake / 'strata' / 'script.py').write_text('')
            with wave.open(str(root / 'a.wav'), 'wb') as w:
                w.setparams((1, 2, 30000, 0, 'NONE', 'not compressed'))
                w.writeframes(b'\x01\x00' * 18000)
            (root / 'model').mkdir()
            manifest = root / 'input.json'
            manifest.write_text(json.dumps({'before_frames': 0, 'between_frames': [], 'after_frames': 0, 'segments': [{'audio':'a.wav','text':'你好'}]}, ensure_ascii=False), encoding='utf-8')
            out = root / 'result.json'
            result = subprocess.run([sys.executable, '-m', 'aidirector.align', '--manifest', str(manifest), '--model', str(root / 'model'), '--ldn-source', str(fake), '--output', str(out)], capture_output=True, text=True, encoding='utf-8', env={**os.environ, 'PYTHONPATH': str(fake)})
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('do not match', json.loads(result.stderr)['error'])
            self.assertFalse(out.exists())
            self.assertFalse((root / 'result.wav').exists())
