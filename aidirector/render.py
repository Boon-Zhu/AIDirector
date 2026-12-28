"""Render an LDN motion through an independently installed Blender."""
import argparse
import hashlib
import wave
import zipfile
import json
import math
import subprocess
import sys
import tomllib
from pathlib import Path


def load_motion(names_path, motion_path):
    import numpy as np
    names_info = json.loads(Path(names_path).read_text(encoding='utf-8'))
    with np.load(motion_path, allow_pickle=False) as data:
        return validate_motion(names_info, data['x'])


def validate_motion(names_info, motion):
    import numpy as np
    names = names_info['names']
    if (not isinstance(names, list) or len(names) != 52 or names[0] != '_neutral'
            or not all(isinstance(n, str) and n for n in names)
            or len(set(names)) != 52 or names_info['hz'] != 30):
        raise ValueError('expected 52 unique names beginning with _neutral at 30 FPS')
    motion = np.asarray(motion)
    if (motion.dtype.kind not in 'iuf' or motion.ndim != 2 or motion.shape[1] != 63
            or not len(motion) or not np.isfinite(motion).all()):
        raise ValueError('motion x must be nonempty finite (frames, 63)')
    motion = motion.astype(float)
    return names, motion


def render_video(config, output, payload):
    first, last = payload.get('preview', {}).get('range', [0, len(payload['motion']) - 1])
    (output / 'input.json').write_text(json.dumps(payload), encoding='utf-8')
    command = [config['blender'], '-b', config['scene'], '--python-exit-code', '1', '--python', str(Path(__file__).with_name('render_blender.py')), '--', str(output)]
    result = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', errors='replace')
    (output / 'blender.log').write_text(result.stdout + result.stderr, encoding='utf-8')
    if result.returncode:
        raise ValueError(f'Blender failed; see {output / "blender.log"}')
    video = output / 'performance.mp4'
    result = subprocess.run([config['ffmpeg'], '-y', '-framerate', '30', '-start_number', str(first + 1), '-i', str(output / 'frame-%06d.png'), '-frames:v', str(last - first + 1), '-c:v', 'mpeg4', '-q:v', '3', '-pix_fmt', 'yuv420p', str(video)], capture_output=True, text=True, encoding='utf-8', errors='replace')
    if result.returncode or not video.is_file():
        raise ValueError(f'ffmpeg failed: {result.stderr[-2000:]}')
    return video


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config', required=True)
    p.add_argument('--motion', required=True)
    p.add_argument('--names', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--visemes', help='enable actor finishing using a JSON array of LDN viseme names')
    p.add_argument('--audio', help='mono PCM16 timeline for actor finishing')
    p.add_argument('--stabilize', action='store_true', help='smooth eyes and share rotation with the neck')
    p.add_argument('--smooth-brows', action='store_true', help='also smooth the five brow channels with --stabilize')
    p.add_argument('--brow-gain', type=float, default=1., help='brow display gain after --smooth-brows (>=1)')
    p.add_argument('--squint-gain', type=float, default=1., help='squint display gain after --smooth-brows (>=1)')
    a = p.parse_args(argv)
    try:
        config = tomllib.loads(Path(a.config).read_text(encoding='utf-8'))['render']
        for key in ('blender', 'ffmpeg', 'scene'):
            if not Path(config[key]).is_file():
                raise ValueError(f'render.{key} file not found: {config[key]}')
        names, motion = load_motion(a.names, a.motion)
        enhance = a.brow_gain != 1 or a.squint_gain != 1
        if enhance and not a.smooth_brows:
            raise ValueError('expression gain requires --smooth-brows')
        if a.smooth_brows and not a.stabilize:
            raise ValueError('--smooth-brows requires --stabilize')
        if a.stabilize and not a.visemes:
            raise ValueError('--stabilize requires --visemes and --audio')
        if bool(a.visemes) != bool(a.audio):
            raise ValueError('finishing requires both --visemes and --audio')
        if a.visemes:
            from aidirector.finish import finish_motion, stabilize_motion
            visemes = json.loads(Path(a.visemes).read_text(encoding='utf-8'))
            motion = finish_motion(motion, names, visemes, a.audio)
            if a.stabilize:
                motion = stabilize_motion(motion, names, smooth_brows=a.smooth_brows)
            if enhance:
                from aidirector.finish import expression_gain
                motion, gain = expression_gain(motion, names, brow=a.brow_gain, squint=a.squint_gain)
        motion = motion.tolist()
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
        if a.visemes:
            hashes.update({k: hashlib.sha256(Path(v).read_bytes()).hexdigest()
                           for k, v in [('visemes', a.visemes), ('audio', a.audio)]})
            payload['finish'] = 'vrm-v2' if a.stabilize else 'vrm-v1'
            if a.stabilize:
                payload['neck_share'] = .28
            if a.smooth_brows:
                payload['finish'] = 'vrm-v3'
            if enhance:
                payload['expression_gain'] = gain
            payload['cuda'] = config.get('cuda', False)
        video = render_video(config, output, payload)
        print(json.dumps({'status': 'ok', 'frames': len(motion), 'fps': 30, 'video': str(video), 'scene': str(output / 'performance.blend'), 'report': str(output / 'report.json')}, ensure_ascii=False))
        return 0
    except (wave.Error, EOFError, OSError, ValueError, KeyError, ImportError, zipfile.BadZipFile, json.JSONDecodeError) as exc:
        print(json.dumps({'status': 'error', 'error': str(exc)}, ensure_ascii=False))
        return 1


if __name__ == '__main__':
    sys.exit(main())
