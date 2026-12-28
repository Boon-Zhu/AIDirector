from integration import integration
import json
import hashlib
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class ReviewCLI(unittest.TestCase):
    def test_missing_manifest_is_reported_without_creating_outputs(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            p = subprocess.run([sys.executable, '-m', 'aidirector', 'review', '--pairs', str(root / 'missing.json'), '--background', str(root / 'background.txt'), '--font', str(root / 'font.ttf'), '--out', str(root / 'review'), '--private', str(root / 'private')], capture_output=True, text=True)
            self.assertNotEqual(p.returncode, 0)
            self.assertEqual(json.loads(p.stdout)['status'], 'error')
            self.assertFalse((root / 'review').exists())
            self.assertFalse((root / 'private').exists())

    @integration('media')
    def test_synthetic_pairs_produce_review_and_separate_recoverable_mapping(self):
        ffmpeg = os.environ.get('AIDIRECTOR_REVIEW_TEST_FFMPEG')
        font = os.environ.get('AIDIRECTOR_REVIEW_TEST_FONT')
        if not ffmpeg or not font:
            self.skipTest('set AIDIRECTOR_REVIEW_TEST_FFMPEG and AIDIRECTOR_REVIEW_TEST_FONT')
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            def sha(path):
                return hashlib.sha256(path.read_bytes()).hexdigest()
            plan = root / 'plan.json'
            plan.write_text(json.dumps({'seeds': [7, 8, 9], 'config': {'ffmpeg': ffmpeg}}), encoding='utf-8')
            samples = []
            for seed in (7, 8, 9):
                for condition in ('baseline', 'directed'):
                    directory = f'{condition}-{seed}'
                    sample = root / directory
                    sample.mkdir()
                    video = sample / 'performance.mp4'
                    subprocess.run([ffmpeg, '-v', 'error', '-f', 'lavfi', '-i', 'color=s=1920x1080:r=30:d=0.2', '-f', 'lavfi', '-i', 'sine=duration=0.2', '-c:v', 'mpeg4', '-c:a', 'aac', '-shortest', str(video)], check=True)
                    motion = sample / 'motion.npz'
                    motion.write_bytes(directory.encode())
                    samples.append({'seed': seed, 'condition': condition, 'directory': directory, 'motion_sha256': sha(motion), 'video_sha256': sha(video)})
            manifest = root / 'pairs.json'
            manifest.write_text(json.dumps({'plan': str(plan), 'plan_sha256': sha(plan), 'samples': samples}), encoding='utf-8')
            background = root / 'background.txt'
            background.write_text('一段背景', encoding='utf-8')
            out, private = root / 'review', root / 'private'
            p = subprocess.run([sys.executable, '-m', 'aidirector', 'review', '--pairs', str(manifest), '--background', str(background), '--font', font, '--out', str(out), '--private', str(private)], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            self.assertEqual(len(list((out / 'videos').glob('*.mp4'))), 12)
            text = (out / '评审表.md').read_text(encoding='utf-8')
            mapping = json.loads((private / 'mapping.json').read_text(encoding='utf-8'))['samples']
            self.assertEqual({(x['seed'], x['condition']) for x in mapping}, {(s, c) for s in (7, 8, 9) for c in ('baseline', 'directed')})
            for item in mapping:
                number = item['number']
                self.assertIn(f'videos/{number}-pure.mp4', text)
                self.assertIn(f'videos/{number}-context.mp4', text)
                self.assertEqual(sha(Path(item['source'])), item['video_sha256'])
            self.assertNotIn('baseline', text)
            self.assertNotIn('directed', text)
