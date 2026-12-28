import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from aidirector import player
from aidirector.perform import digest, write
from integration import integration


class PlayerTests(unittest.TestCase):
    def test_mapping_inside_package_rejected_before_creation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(ValueError):
                player.export(root, [0], root/'out', root/'out/key', False, '')
            self.assertFalse((root/'out').exists())

    @integration('media')
    def test_three_synthetic_versions(self):
        ffmpeg = os.getenv('AIDIRECTOR_REVIEW_TEST_FFMPEG')
        if not ffmpeg:
            self.skipTest('requires FFmpeg')
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / 'render.toml'
            config.write_text(f"[render]\nffmpeg='{ffmpeg}'\n[quality]\nsize=[96,64]", encoding='utf8')
            (root/'timeline.wav').write_bytes(b'audio')
            write(root/'timeline.json', dict(script=dict(words=[dict(w='test', start_frame=0, end_frame=2)])))
            samples, variants = [], []
            for i, color in enumerate(('red', 'blue', 'green')):
                folder = root / str(i)
                (folder / 'render').mkdir(parents=True)
                path = folder/'performance.mp4'
                subprocess.run([ffmpeg, '-v', 'error', '-f', 'lavfi', '-i', f'color={color}:s=96x64:r=30',
                                '-f', 'lavfi', '-i', 'anullsrc=r=48000', '-t', '0.4',
                                '-c:a', 'aac', '-c:v', 'mpeg4', path], check=True)
                write(folder/'render/report.json', dict(frames=12, fps=30))
                variants.append(dict(name='SECRET'+str(i)))
                samples.append(dict(source='input', directory=str(i), frames=12, condition='directed',
                                    variant=variants[-1]['name'], motion_sha256='same', video_sha256=digest(path)))
            matrix = dict(source=[dict(name='input', condition='directed', seed=3, plan=str(root/'plan.json'))], variant=variants)
            plans = [dict(config=dict(render_config=str(config)))]
            with patch.object(player.experiment, 'process', return_value=dict(samples=samples)), \
                    patch.object(player.experiment, 'load', return_value=(None, matrix, plans)):
                for n in (1, 3):
                    out, key = root/f'public{n}', root/f'key{n}'
                    player.export(root, list(range(n)), out, key, True, '')
                    page = (out/'index.html').read_text(encoding='utf8')
                    self.assertNotIn('SECRET', page)
                    self.assertNotIn(str(root), page)
                    self.assertEqual({p.name for p in out.iterdir()}, {'index.html', 'comparison.webm'})
                    self.assertEqual(len(json.loads((key/'mapping.json').read_bytes())['samples']), n)
                    data = subprocess.check_output([ffmpeg, '-v', 'error', '-i', out/'comparison.webm',
                                                    '-vsync', '0', '-vf', f'scale={n*12}:8',
                                                    '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'])
                    self.assertEqual(len(data), 12*n*12*8*3)
                samples[1]['motion_sha256'] = 'wrong'
                with self.assertRaisesRegex(ValueError, 'motion'):
                    player.export(root, [0, 1], root/'bad', root/'hidden', False, '')
                samples[0]['video_sha256'] = 'wrong'
                with self.assertRaisesRegex(ValueError, 'quality'):
                    player.export(root, [0], root/'bad', root/'hidden', False, '')
