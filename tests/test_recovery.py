import json, subprocess, sys, tempfile, unittest
from pathlib import Path

class RecoveryTests(unittest.TestCase):
    def test_status_reports_missing_manifest_as_json(self):
        with tempfile.TemporaryDirectory() as d:
            p = subprocess.run([sys.executable, '-m', 'aidirector', 'perform', 'status', '--out', d], capture_output=True, text=True)
            self.assertNotEqual(p.returncode, 0)
            self.assertEqual(json.loads(p.stdout)['status'], 'error')

    def test_status_detects_changed_sample_and_resume_rejects_changed_plan(self):
        import hashlib
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            source = root / 'source' / 'strata'
            source.mkdir(parents=True)
            (source / 'generate.py').write_text('# source', encoding='utf-8')
            h = hashlib.sha256()
            h.update(b'strata/generate.py\0# source')
            plan = {'version': 1, 'seeds': [1, 2, 3], 'files_sha256': {},
                    'external_sha256': {}, 'ldn_source_sha256': h.hexdigest(),
                    'config': {'ldn_source': str(source.parent)}}
            plan_file = root / 'plan.json'
            plan_file.write_text(json.dumps(plan), encoding='utf-8')
            output = root / 'pairs'
            sample = output / 'baseline-1'
            sample.mkdir(parents=True)
            (sample / 'motion.npz').write_bytes(b'motion')
            (sample / 'performance.mp4').write_bytes(b'video')
            sha = lambda data: hashlib.sha256(data).hexdigest()
            manifest = {'plan': str(plan_file), 'plan_sha256': sha(plan_file.read_bytes()),
                        'samples': [{'seed': 1, 'condition': 'baseline', 'directory': 'baseline-1',
                                     'motion_sha256': sha(b'motion'), 'video_sha256': sha(b'video')}]}
            (output / 'pairs.json').write_text(json.dumps(manifest), encoding='utf-8')
            cmd = [sys.executable, '-m', 'aidirector', 'perform']
            def run(command):
                return subprocess.run(cmd + [command, '--out', str(output)], capture_output=True, text=True)
            incomplete = output / 'directed-1'
            incomplete.mkdir()
            (incomplete / 'stage.json').write_text('{\"stage\":\"render\"}', encoding='utf-8')
            states = json.loads(run('status').stdout)['samples']
            self.assertEqual(states[0]['status'], 'complete')
            self.assertEqual(states[1]['status'], 'incomplete')
            self.assertEqual(states[1]['stage'], 'render')
            (sample / 'performance.mp4').write_bytes(b'changed')
            self.assertEqual(json.loads(run('status').stdout)['samples'][0]['status'], 'invalid')
            plan_file.write_text('{}', encoding='utf-8')
            result = run('resume')
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('changed', json.loads(result.stdout)['error'])
            self.assertEqual((sample / 'performance.mp4').read_bytes(), b'changed')
            self.assertEqual(json.loads((output / 'pairs.json').read_text(encoding='utf-8')), manifest)

    def test_resume_skips_complete_samples_and_rejects_unknown_selection(self):
        import hashlib
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            source = root / 'source' / 'strata'
            source.mkdir(parents=True)
            (source / 'generate.py').write_text('# source', encoding='utf-8')
            sha = lambda data: hashlib.sha256(data).hexdigest()
            plan = {'version': 1, 'seeds': [1, 2, 3], 'files_sha256': {}, 'external_sha256': {},
                    'ldn_source_sha256': sha(b'strata/generate.py\0# source'),
                    'config': {'ldn_source': str(source.parent)}}
            plan_file = root / 'plan.json'
            plan_file.write_text(json.dumps(plan), encoding='utf-8')
            output = root / 'pairs'
            output.mkdir()
            records = []
            for seed in plan['seeds']:
                for condition in ('baseline', 'directed'):
                    name = f'{condition}-{seed}'
                    sample = output / name
                    sample.mkdir()
                    (sample / 'motion.npz').write_bytes(b'motion')
                    (sample / 'performance.mp4').write_bytes(b'video')
                    records.append({'seed': seed, 'condition': condition, 'directory': name,
                                    'motion_sha256': sha(b'motion'), 'video_sha256': sha(b'video')})
            manifest = {'plan': str(plan_file), 'plan_sha256': sha(plan_file.read_bytes()), 'samples': records}
            (output / 'pairs.json').write_text(json.dumps(manifest), encoding='utf-8')
            before = {str(p): p.stat().st_mtime_ns for p in output.rglob('*')}
            cmd = [sys.executable, '-m', 'aidirector', 'perform']
            result = subprocess.run(cmd + ['resume', '--out', str(output)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertTrue(all(s['status'] == 'complete' for s in json.loads(result.stdout)['samples']))
            self.assertEqual({str(p): p.stat().st_mtime_ns for p in output.rglob('*')}, before)
            result = subprocess.run(cmd + ['rerender', '--out', str(output), '--seed', '9', '--condition', 'baseline'], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse((output / 'history').exists())
            motion = output / 'baseline-1' / 'motion.npz'
            motion.write_bytes(b'corrupt')
            result = subprocess.run(cmd + ['rerender', '--out', str(output), '--seed', '1', '--condition', 'baseline'], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('motion', json.loads(result.stdout)['error'])
            self.assertEqual(motion.read_bytes(), b'corrupt')
            self.assertFalse((output / 'history').exists())
