"""Run a single dialogue performance through local production stages."""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def invoke(root, stage, command):
    result = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', errors='replace')
    (root / (stage + '.stdout.log')).write_text(result.stdout, encoding='utf-8')
    (root / (stage + '.stderr.log')).write_text(result.stderr, encoding='utf-8')
    if result.returncode:
        raise RuntimeError(f'{stage} failed (exit {result.returncode}); see {root / (stage + ".stderr.log")} and stdout log')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    for name in ('prepare', 'run'):
        p = sub.add_parser(name)
        p.add_argument('--config', required=True)
        p.add_argument('--text', required=True)
        p.add_argument('--out', required=True)
        p.add_argument('--before', type=int, default=30)
        p.add_argument('--after', type=int, default=30)
        if name == 'run':
            p.add_argument('--notes', required=True)
            p.add_argument('--seed', type=int, default=0)
    p = sub.add_parser('finish')
    p.add_argument('--out', required=True)
    p.add_argument('--notes', required=True)
    p.add_argument('--seed', type=int, default=0)
    args = parser.parse_args(argv)
    stage = 'configuration'
    try:
        root = Path(args.out).resolve()
        if args.command != 'finish':
            config_path = Path(args.config).resolve()
            config = tomllib.loads(config_path.read_text(encoding='utf-8'))['perform']
            required = ('speech_config', 'align_python', 'align_model', 'ldn_source', 'ldn_config', 'checkpoint', 'render_config', 'names', 'ffmpeg')
            config = {k: str((config_path.parent / config[k]).resolve()) for k in required}
            if args.before < 0 or args.after < 0:
                raise ValueError('pause frames must be nonnegative')
            root.mkdir(parents=True, exist_ok=False)
            write(root / 'config.json', config)
            write(root / 'input.json', {'text': args.text, 'before_frames': args.before, 'after_frames': args.after})
            stage = 'speech'
            invoke(root, stage, [sys.executable, '-m', 'aidirector', 'speech', '--config', config['speech_config'], '--text', args.text, '--output', str(root / 'dialogue.wav')])
            write(root / 'manifest.json', {'before_frames': args.before, 'between_frames': [], 'after_frames': args.after, 'segments': [{'audio': str(root / 'dialogue.wav'), 'text': args.text}]})
            stage = 'align'
            invoke(root, stage, [config['align_python'], '-m', 'aidirector', 'align', '--manifest', str(root / 'manifest.json'), '--model', config['align_model'], '--ldn-source', config['ldn_source'], '--output', str(root / 'timeline.json')])
            if args.command == 'prepare':
                print(json.dumps({'status': 'ok', 'stage': 'align', 'timeline': str(root / 'timeline.json'), 'script': str(root / 'timeline.script.json')}, ensure_ascii=False))
                return 0
        else:
            config = json.loads((root / 'config.json').read_text(encoding='utf-8'))
        stage = 'freeze'
        timeline = json.loads((root / 'timeline.json').read_text(encoding='utf-8'))
        if hashlib.sha256((root / 'timeline.wav').read_bytes()).hexdigest() != timeline['audio_sha256']:
            raise ValueError('timeline audio does not match alignment')
        if hashlib.sha256((root / 'manifest.json').read_bytes()).hexdigest() != timeline['manifest_sha256']:
            raise ValueError('manifest does not match alignment')
        if hashlib.sha256((root / 'dialogue.wav').read_bytes()).hexdigest() != timeline['segments'][0]['audio_sha256']:
            raise ValueError('dialogue audio does not match alignment')
        if json.loads((root / 'timeline.script.json').read_text(encoding='utf-8')) != timeline['script']:
            raise ValueError('timeline script does not match alignment')
        notes_path = Path(args.notes).resolve()
        notes = json.loads(notes_path.read_text(encoding='utf-8'))
        if notes.get('n_frames') != timeline['n_frames'] or notes.get('hz') != 30:
            raise ValueError('notes n_frames must match the aligned timeline at 30 FPS')
        if (root / 'plan.json').exists():
            raise ValueError('plan already exists; use a new output directory')
        shutil.copyfile(notes_path, root / 'notes.json')
        assets = [root / x for x in ('input.json', 'config.json', 'manifest.json', 'dialogue.wav', 'dialogue.json', 'timeline.json', 'timeline.wav', 'timeline.script.json', 'notes.json')]
        external = [Path(config[k]) for k in ('speech_config', 'ldn_config', 'checkpoint', 'render_config', 'names')]
        render_config = tomllib.loads(Path(config['render_config']).read_text(encoding='utf-8'))['render']
        external.append(Path(render_config['scene']))
        source = Path(config['ldn_source']) / 'strata'
        source_hash = hashlib.sha256()
        for file in sorted(source.rglob('*')):
            if file.is_file() and file.suffix in ('.py', '.json'):
                source_hash.update(file.relative_to(source.parent).as_posix().encode('utf-8') + b'\0')
                source_hash.update(file.read_bytes())
        write(root / 'plan.json', {'seed': args.seed, 'python': sys.version, 'ldn_source_sha256': source_hash.hexdigest(), 'files_sha256': {x.name: hashlib.sha256(x.read_bytes()).hexdigest() for x in assets}, 'external_sha256': {str(x): hashlib.sha256(x.read_bytes()).hexdigest() for x in external}, 'config': config})
        stage = 'ldn'
        invoke(root, stage, [sys.executable, '-m', 'aidirector', 'ldn', 'generate', '--config', config['ldn_config'], '--checkpoint', config['checkpoint'], '--notes', str(root / 'notes.json'), '--script', str(root / 'timeline.script.json'), '--out', str(root / 'motion.npz'), '--seed', str(args.seed)])
        stage = 'render'
        invoke(root, stage, [sys.executable, '-m', 'aidirector', 'render', '--config', config['render_config'], '--motion', str(root / 'motion.npz'), '--names', config['names'], '--out', str(root / 'render')])
        stage = 'mux'
        video = root / 'performance.mp4'
        invoke(root, stage, [config['ffmpeg'], '-n', '-i', str(root / 'render' / 'performance.mp4'), '-i', str(root / 'timeline.wav'), '-map', '0:v:0', '-map', '1:a:0', '-c:v', 'copy', '-c:a', 'aac', '-t', str(timeline['n_frames'] / 30), str(video)])
        print(json.dumps({'status': 'ok', 'stage': 'complete', 'video': str(video), 'plan': str(root / 'plan.json')}, ensure_ascii=False))
        return 0
    except Exception as exc:
        print(json.dumps({'status': 'error', 'stage': stage, 'error': str(exc)}, ensure_ascii=False))
        return 1
