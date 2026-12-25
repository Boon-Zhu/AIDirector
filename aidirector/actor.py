"""Validate a locally configured three-dimensional actor."""
import argparse
import json
import subprocess
import shutil
from pathlib import Path
import tomllib


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['validate'])
    parser.add_argument('--config', required=True)
    args = parser.parse_args(argv)
    try:
        with Path(args.config).open('rb') as source:
            config = tomllib.load(source)['actor']
        for key in ('blender', 'asset', 'output'):
            if not config.get(key):
                raise ValueError(f'missing actor.{key}')
        for key in ('blender', 'asset'):
            if not Path(config[key]).is_file():
                raise ValueError(f'actor.{key} file not found: {config[key]}')
        if not config.get('ffmpeg') or not Path(config['ffmpeg']).is_file():
            raise ValueError('actor.ffmpeg file not found')
        output = Path(config['output']).resolve()
        output.mkdir(parents=True, exist_ok=True)
        # glTF import recognizes the binary VRM container by its .glb extension.
        asset_copy = output / 'actor-input.glb'
        shutil.copyfile(config['asset'], asset_copy)
        report = output / 'report.json'
        report.unlink(missing_ok=True)
        for old in output.glob('pose-*.png'):
            old.unlink()
        command = [config['blender'], '-b', '--factory-startup', '-noaudio', '--python-exit-code', '1',
                   '--python', str(Path(__file__).with_name('actor_blender.py')),
                   '--', str(asset_copy), str(output)]
        run = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', errors='replace')
        (output / 'blender.log').write_text(run.stdout + run.stderr, encoding='utf-8')
        if run.returncode or not report.is_file():
            raise ValueError(f'Blender failed; see {output / "blender.log"}')
        data = json.loads(report.read_text(encoding='utf-8'))
        if data['missing'] or data['unchanged']:
            raise ValueError(f'actor channels missing or have no deformation; see {report}')
        video = output / 'actor-validation.mp4'
        video.unlink(missing_ok=True)
        encode = subprocess.run([config['ffmpeg'], '-y', '-framerate', '1', '-i',
            str(output / 'pose-%02d.png'), '-r', '30', '-c:v', 'mpeg4', '-q:v', '3',
            '-pix_fmt', 'yuv420p', str(video)], capture_output=True, text=True, encoding='utf-8', errors='replace')
        if encode.returncode or not video.is_file():
            raise ValueError(f'ffmpeg failed: {encode.stderr[-2000:]}')
        print(json.dumps({'status': 'ok', 'report': str(report), 'scene': str(output / 'actor-scene.blend'), 'video': str(video)}, ensure_ascii=False))
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(json.dumps({'status': 'error', 'error': str(exc)}, ensure_ascii=False))
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
