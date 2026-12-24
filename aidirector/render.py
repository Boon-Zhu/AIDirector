"""Render an LDN motion through an independently installed Blender."""
import argparse
import hashlib
import zipfile
import json
import math
import subprocess
import sys
import tomllib
from pathlib import Path


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config', required=True)
    p.add_argument('--motion', required=True)
    p.add_argument('--names', required=True)
    p.add_argument('--out', required=True)
    a = p.parse_args(argv)
    try:
        import numpy as np
        config = tomllib.loads(Path(a.config).read_text(encoding='utf-8'))['render']
        for key in ('blender', 'ffmpeg', 'scene'):
            if not Path(config[key]).is_file():
                raise ValueError(f'render.{key} file not found: {config[key]}')
        names_info = json.loads(Path(a.names).read_text(encoding='utf-8'))
        names = names_info['names']
        if len(names) != 52 or names[0] != '_neutral' or len(set(names)) != 52 or names_info['hz'] != 30:
            raise ValueError('expected 52 unique names beginning with _neutral at 30 FPS')
        with np.load(a.motion, allow_pickle=False) as data:
            motion = data['x']
            if motion.ndim != 2 or motion.shape[1] != 63 or not len(motion) or not np.isfinite(motion).all():
                raise ValueError('motion x must be nonempty finite (frames, 63)')
            motion = motion.astype(float).tolist()
        translation_scale = float(config['translation_scale'])
        gaze_scale = float(config['gaze_scale'])
        if not math.isfinite(translation_scale) or not math.isfinite(gaze_scale) or translation_scale <= 0 or gaze_scale <= 0:
            raise ValueError('mapping scales must be finite and positive')
        output = Path(a.out).resolve()
        if output.exists() and any(output.iterdir()):
            raise ValueError('output directory must be empty to preserve existing artifacts')
        output.mkdir(parents=True, exist_ok=True)
        samples = int(config.get('samples', 8))
        if samples < 1:
            raise ValueError('render.samples must be positive')
        hashes = {key: hashlib.sha256(Path(path).read_bytes()).hexdigest() for key, path in [('motion', a.motion), ('names', a.names), ('scene', config['scene'])]}
        payload = {'names': names, 'motion': motion, 'translation_scale': translation_scale, 'gaze_scale': gaze_scale, 'samples': samples, 'sha256': hashes}
        (output / 'input.json').write_text(json.dumps(payload), encoding='utf-8')
        command = [config['blender'], '-b', config['scene'], '--python-exit-code', '1', '--python', str(Path(__file__).with_name('render_blender.py')), '--', str(output)]
        result = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', errors='replace')
        (output / 'blender.log').write_text(result.stdout + result.stderr, encoding='utf-8')
        if result.returncode:
            raise ValueError(f'Blender failed; see {output / "blender.log"}')
        video = output / 'performance.mp4'
        result = subprocess.run([config['ffmpeg'], '-y', '-framerate', '30', '-i', str(output / 'frame-%06d.png'), '-frames:v', str(len(motion)), '-c:v', 'mpeg4', '-q:v', '3', '-pix_fmt', 'yuv420p', str(video)], capture_output=True, text=True, encoding='utf-8', errors='replace')
        if result.returncode or not video.is_file():
            raise ValueError(f'ffmpeg failed: {result.stderr[-2000:]}')
        print(json.dumps({'status': 'ok', 'frames': len(motion), 'fps': 30, 'video': str(video), 'scene': str(output / 'performance.blend'), 'report': str(output / 'report.json')}, ensure_ascii=False))
        return 0
    except (OSError, ValueError, KeyError, ImportError, zipfile.BadZipFile, json.JSONDecodeError) as exc:
        print(json.dumps({'status': 'error', 'error': str(exc)}, ensure_ascii=False))
        return 1


if __name__ == '__main__':
    sys.exit(main())
