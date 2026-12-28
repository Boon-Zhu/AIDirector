import os
from pathlib import Path
import subprocess
import tempfile
import unittest

import numpy as np

from integration import integration
from aidirector.quality import check, inspect_frame


class QualityTests(unittest.TestCase):
    def test_dark_room_and_closed_eyes(self):
        frame = np.zeros((32, 32), dtype=np.uint8)
        self.assertIn('black', inspect_frame(frame, {}))
        frame[8:24, 8:24] = 180
        frame[16, 8:24] = 30
        settings = dict(face=[8, 8, 16, 16], delta=80, spots=2, contrast=8)
        self.assertEqual(inspect_frame(frame, settings), [])
        frame[10:15:2, 10:15:2] = 0
        self.assertIn('face noise', inspect_frame(frame, settings))
        frame[8:24, 8:24] = 180
        self.assertIn('framing', inspect_frame(frame, settings)[0])

    @integration('media')
    def test_sound_and_silent(self):
        ffmpeg = os.getenv('AIDIRECTOR_REVIEW_TEST_FFMPEG')
        if not ffmpeg:
            self.skipTest('requires FFmpeg and ffprobe')
        cfg = dict(render=dict(ffmpeg=ffmpeg, samples=4), quality=dict(size=[96, 64], repeat=3))
        report = dict(frames=6, fps=30, samples=4)
        with tempfile.TemporaryDirectory() as tmp:
            for sound in (False, True):
                path = Path(tmp) / f'{sound}.mp4'
                cmd = [ffmpeg, '-v', 'error', '-f', 'lavfi', '-i', 'color=gray:s=96x64:r=30:d=0.2']
                if sound:
                    cmd += ['-f', 'lavfi', '-i', 'anullsrc=r=48000', '-t', '0.2', '-c:a', 'aac']
                subprocess.run(cmd + ['-c:v', 'mpeg4', path], check=True)
                result = check(path, report, cfg, sound)
                self.assertFalse(result['failures'])
                self.assertIn('repeated frames', result['review'][3]['flags'])
                if sound:
                    delayed = Path(tmp) / 'delay.mp4'
                    subprocess.run([ffmpeg, '-v', 'error', '-i', path, '-itsoffset', '0.1',
                                    '-i', path, '-map', '0:v', '-map', '1:a', '-c', 'copy', delayed], check=True)
                    self.assertIn('audio timing', check(delayed, report, cfg, True)['failures'])
                bad = check(path, dict(report, samples=1, frames=7), cfg, not sound)
                for reason in ('sample count', 'frame count', 'audio stream count'):
                    self.assertIn(reason, bad['failures'])
