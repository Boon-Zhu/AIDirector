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
    temp = path.with_name(path.name + '.tmp')
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    temp.replace(path)


def invoke(root, stage, command):
    result = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', errors='replace')
    (root / (stage + '.stdout.log')).write_text(result.stdout, encoding='utf-8')
    (root / (stage + '.stderr.log')).write_text(result.stderr, encoding='utf-8')
    if result.returncode:
        raise RuntimeError(f'{stage} failed (exit {result.returncode}); see {root / (stage + ".stderr.log")} and stdout log')



def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def source_digest(source):
    h = hashlib.sha256()
    if not (Path(source) / 'strata' / 'generate.py').is_file():
        raise ValueError('LDN source missing generate.py')
    for file in sorted((Path(source) / 'strata').rglob('*')):
        if file.is_file() and file.suffix in ('.py', '.json'):
            h.update(file.relative_to(source).as_posix().encode('utf-8') + b'\0')
            h.update(file.read_bytes())
    return h.hexdigest()


def freeze(root, notes_path, seeds, documents=(), actor_asset=None):
    config = json.loads((root / 'config.json').read_text(encoding='utf-8'))
    timeline = json.loads((root / 'timeline.json').read_text(encoding='utf-8'))
    if digest(root / 'timeline.wav') != timeline['audio_sha256']:
        raise ValueError('timeline audio does not match alignment')
    if digest(root / 'manifest.json') != timeline['manifest_sha256']:
        raise ValueError('manifest does not match alignment')
    if digest(root / 'dialogue.wav') != timeline['segments'][0]['audio_sha256']:
        raise ValueError('dialogue audio does not match alignment')
    if json.loads((root / 'timeline.script.json').read_text(encoding='utf-8')) != timeline['script']:
        raise ValueError('timeline script does not match alignment')
    notes = json.loads(Path(notes_path).read_text(encoding='utf-8'))
    if notes.get('n_frames') != timeline['n_frames'] or notes.get('hz') != 30:
        raise ValueError('notes n_frames must match the aligned timeline at 30 FPS')
    if len(seeds) != 3 or len(set(seeds)) != 3:
        raise ValueError('exactly three distinct paired seeds are required')
    if (root / 'plan.json').exists():
        raise ValueError('plan already exists; use a new output directory')
    from .ldn import check_track
    check_track(Path(config['ldn_source']).resolve(), notes)
    shutil.copyfile(notes_path, root / 'notes.json')
    assets = [root / x for x in ('input.json', 'config.json', 'manifest.json', 'dialogue.wav', 'dialogue.json', 'timeline.json', 'timeline.wav', 'timeline.script.json', 'notes.json')]
    document_names = {}
    for i, document in enumerate(documents):
        dest = root / ('document-%02d%s' % (i, Path(document).suffix))
        shutil.copyfile(document, dest)
        assets.append(dest)
        document_names[dest.name] = Path(document).name
    external = [Path(config[k]) for k in ('speech_config', 'ldn_config', 'checkpoint', 'render_config', 'names')]
    render_path = Path(config['render_config'])
    render_config = tomllib.loads(render_path.read_text(encoding='utf-8'))['render']
    external.append((render_path.parent / render_config['scene']).resolve())
    ldn_path = Path(config['ldn_config'])
    ldn_settings = tomllib.loads(ldn_path.read_text(encoding='utf-8'))['ldn']
    if (ldn_path.parent / ldn_settings['source']).resolve() != Path(config['ldn_source']).resolve():
        raise ValueError('LDN source differs between configurations')
    speech_path = Path(config['speech_config'])
    speech_settings = tomllib.loads(speech_path.read_text(encoding='utf-8'))['speech']
    speech_resources = {}
    for key in ('gpt_weights', 'sovits_weights', 'ref_audio'):
        path = (speech_path.parent / speech_settings[key]).resolve()
        speech_resources[key] = {'path': str(path), 'sha256': digest(path)}
    actor = Path(actor_asset).resolve()
    plan = {'version': 1, 'seeds': seeds, 'documents': document_names, 'actor_asset': {'path': str(actor), 'sha256': digest(actor)}, 'python': sys.version,
            'ldn_source_sha256': source_digest(config['ldn_source']), 'speech_resources': speech_resources,
            'files_sha256': {x.name: digest(x) for x in assets},
            'external_sha256': {str(x): digest(x) for x in external}, 'config': config}
    write(root / 'plan.json', plan)
    return plan


def verify(root):
    plan = json.loads((root / 'plan.json').read_text(encoding='utf-8'))
    if plan.get('version') != 1 or len(plan.get('seeds', [])) != 3:
        raise ValueError('unsupported frozen plan')
    for name, expected in plan['files_sha256'].items():
        if Path(name).name != name or digest(root / name) != expected:
            raise ValueError('frozen input changed: ' + name)
    for name, expected in plan['external_sha256'].items():
        if digest(name) != expected:
            raise ValueError('external resource changed: ' + name)
    if source_digest(plan['config']['ldn_source']) != plan['ldn_source_sha256']:
        raise ValueError('LDN source changed')
    return plan


def generate_motion(root, inputs, config, seed, condition):
    write(root / 'stage.json', {'stage': 'ldn'})
    invoke(root, 'ldn', [sys.executable, '-m', 'aidirector', 'ldn', 'generate',
                         '--config', config['ldn_config'], '--checkpoint', config['checkpoint'],
                         '--notes', str(inputs / 'notes.json'), '--script', str(inputs / 'timeline.script.json'),
                         '--out', str(root / 'motion.npz'), '--seed', str(seed), '--condition', condition])


def mux(root, inputs, config):
    timeline = json.loads((inputs / 'timeline.json').read_text(encoding='utf-8'))
    video = root / 'performance.mp4'
    write(root / 'stage.json', {'stage': 'mux'})
    invoke(root, 'mux', [config['ffmpeg'], '-n', '-i', str(root / 'render' / 'performance.mp4'), '-i', str(inputs / 'timeline.wav'), '-map', '0:v:0', '-map', '1:a:0', '-c:v', 'copy', '-c:a', 'aac', '-t', str(timeline['n_frames'] / 30), str(video)])
    return video


def execute(root, inputs, config, seed, condition='directed', reuse_motion=False):
    if not reuse_motion:
        generate_motion(root, inputs, config, seed, condition)
    write(root / 'stage.json', {'stage': 'render'})
    invoke(root, 'render', [sys.executable, '-m', 'aidirector', 'render', '--config', config['render_config'], '--motion', str(root / 'motion.npz'), '--names', config['names'], '--out', str(root / 'render')])
    return mux(root, inputs, config)


def load_pairs(root):
    manifest = json.loads((root / 'pairs.json').read_text(encoding='utf-8'))
    plan_path = Path(manifest['plan']).resolve()
    if plan_path.name != 'plan.json' or digest(plan_path) != manifest['plan_sha256']:
        raise ValueError('frozen plan changed')
    plan = verify(plan_path.parent)
    allowed = {(seed, condition) for seed in plan['seeds'] for condition in ('baseline', 'directed')}
    seen = set()
    for record in manifest['samples']:
        key = (record['seed'], record['condition'])
        if key not in allowed or key in seen or record['directory'] != f'{key[1]}-{key[0]}':
            raise ValueError('invalid sample record')
        seen.add(key)
    return manifest, plan, plan_path.parent


def sample_valid(root, record):
    try:
        sample = root / record['directory']
        return (digest(sample / 'motion.npz') == record['motion_sha256'] and
                digest(sample / 'performance.mp4') == record['video_sha256'])
    except (OSError, KeyError):
        return False


def pair_status(root, manifest, plan):
    records = {(r['seed'], r['condition']): r for r in manifest['samples']}
    samples = []
    for seed in plan['seeds']:
        for condition in ('baseline', 'directed'):
            name = f'{condition}-{seed}'
            record = records.get((seed, condition))
            directory = root / name
            state = 'complete' if record and sample_valid(root, record) else ('invalid' if record else ('incomplete' if directory.exists() else 'pending'))
            stage = 'complete' if state == 'complete' else 'pending'
            if state != 'complete' and directory.exists() and (directory / 'stage.json').is_file():
                stage = json.loads((directory / 'stage.json').read_text(encoding='utf-8'))['stage']
            samples.append({'seed': seed, 'condition': condition, 'directory': name, 'status': state, 'stage': stage})
    return samples


def archive_sample(root, name):
    source = root / name
    if source.exists():
        history = root / 'history'
        history.mkdir(exist_ok=True)
        index = 1
        while (history / f'{name}-{index}').exists():
            index += 1
        archived = history / f'{name}-{index}'
        source.rename(archived)
        return archived


def resume_pairs(root, selected=None):
    manifest, plan, inputs = load_pairs(root)
    states = pair_status(root, manifest, plan)
    if selected and selected not in {(s['seed'], s['condition']) for s in states}:
        raise ValueError('sample is not in frozen plan')
    for sample in states:
        key = (sample['seed'], sample['condition'])
        if selected and key != selected:
            continue
        if not selected and sample['status'] == 'complete':
            continue
        name = sample['directory']
        record = next((r for r in manifest['samples'] if (r['seed'], r['condition']) == key), None)
        if selected:
            try:
                motion_valid = record is not None and digest(root / name / 'motion.npz') == record['motion_sha256']
            except OSError:
                motion_valid = False
            if not motion_valid:
                raise ValueError('sample motion is missing or does not match its recorded hash')
        archived = archive_sample(root, name)
        manifest['samples'] = [r for r in manifest['samples'] if (r['seed'], r['condition']) != key]
        write(root / 'pairs.json', manifest)
        target = root / name
        target.mkdir()
        if selected:
            shutil.copy2(archived / 'motion.npz', target / 'motion.npz')
            metadata = archived / 'motion.npz.json'
            if metadata.is_file():
                shutil.copy2(metadata, target / metadata.name)
        video = execute(target, inputs, plan['config'], *key, reuse_motion=bool(selected))
        manifest['samples'].append({'seed': key[0], 'condition': key[1], 'directory': name,
                                    'motion_sha256': digest(target / 'motion.npz'), 'video_sha256': digest(video)})
        write(root / 'pairs.json', manifest)
    return pair_status(root, manifest, plan)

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
            p.add_argument('--actor-asset', required=True)
            p.add_argument('--document', action='append', default=[])
            p.add_argument('--seed', type=int, default=17)
            p.add_argument('--seeds', type=int, nargs=3, default=[17, 23, 42])
    p = sub.add_parser('finish')
    p.add_argument('--out', required=True)
    p.add_argument('--notes', required=True)
    p.add_argument('--actor-asset', required=True)
    p.add_argument('--document', action='append', default=[])
    p.add_argument('--seed', type=int, default=17)
    p.add_argument('--seeds', type=int, nargs=3, default=[17, 23, 42])
    p = sub.add_parser('freeze')
    p.add_argument('--prepared', required=True)
    p.add_argument('--notes', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--seeds', type=int, nargs=3, required=True)
    p.add_argument('--document', action='append', default=[])
    p.add_argument('--actor-asset', required=True)
    p = sub.add_parser('replay')
    p.add_argument('--plan', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--seed', type=int, required=True)
    p = sub.add_parser('pairs')
    p.add_argument('--plan', required=True)
    p.add_argument('--out', required=True)
    for name in ('status', 'resume', 'rerender'):
        p = sub.add_parser(name)
        p.add_argument('--out', required=True)
        if name == 'rerender':
            p.add_argument('--seed', type=int, required=True)
            p.add_argument('--condition', choices=('baseline', 'directed'), required=True)
    args = parser.parse_args(argv)
    stage = 'configuration'
    try:
        root = Path(args.out).resolve()
        if args.command in ('status', 'resume', 'rerender'):
            stage = args.command
            if args.command == 'status':
                manifest, plan, _ = load_pairs(root)
                samples = pair_status(root, manifest, plan)
            else:
                selected = (args.seed, args.condition) if args.command == 'rerender' else None
                samples = resume_pairs(root, selected)
            print(json.dumps({'status': 'ok', 'stage': args.command, 'samples': samples}, ensure_ascii=False))
            return 0
        if args.command == 'pairs':
            stage = 'verify'
            inputs = Path(args.plan).resolve().parent
            if Path(args.plan).name != 'plan.json' or root == inputs or inputs in root.parents:
                raise ValueError('expected plan.json and an output outside the frozen plan')
            plan = verify(inputs)
            root.mkdir(parents=True, exist_ok=False)
            records = []
            write(root / 'pairs.json', {'plan': str(inputs / 'plan.json'), 'plan_sha256': digest(inputs / 'plan.json'), 'samples': records})
            for seed in plan['seeds']:
                for condition in ('baseline', 'directed'):
                    stage = f'{condition}-{seed}'
                    sample = root / stage
                    sample.mkdir()
                    video = execute(sample, inputs, plan['config'], seed, condition)
                    records.append({'seed': seed, 'condition': condition, 'directory': stage, 'motion_sha256': digest(sample / 'motion.npz'), 'video_sha256': digest(video)})
                    write(root / 'pairs.json', {'plan': str(inputs / 'plan.json'), 'plan_sha256': digest(inputs / 'plan.json'), 'samples': records})
            print(json.dumps({'status': 'ok', 'stage': 'complete', 'manifest': str(root / 'pairs.json')}))
            return 0
        if args.command == 'replay':
            stage = 'verify'
            inputs = Path(args.plan).resolve().parent
            if Path(args.plan).name != 'plan.json':
                raise ValueError('expected plan.json')
            if root == inputs or inputs in root.parents:
                raise ValueError('replay output must be outside the frozen plan')
            plan = verify(inputs)
            if args.seed not in plan['seeds']:
                raise ValueError('seed is not in frozen plan')
            root.mkdir(parents=True, exist_ok=False)
            write(root / 'replay.json', {'plan': str(inputs / 'plan.json'), 'plan_sha256': digest(inputs / 'plan.json'), 'seed': args.seed})
            stage = 'replay'
            video = execute(root, inputs, plan['config'], args.seed)
            print(json.dumps({'status': 'ok', 'stage': 'complete', 'video': str(video), 'plan': str(inputs / 'plan.json')}, ensure_ascii=False))
            return 0
        if args.command == 'freeze':
            stage = 'freeze'
            prepared = Path(args.prepared).resolve()
            root.mkdir(parents=True, exist_ok=False)
            for name in ('input.json', 'config.json', 'manifest.json', 'dialogue.wav', 'dialogue.json', 'timeline.json', 'timeline.wav', 'timeline.script.json'):
                shutil.copyfile(prepared / name, root / name)
            freeze(root, args.notes, args.seeds, args.document, args.actor_asset)
            print(json.dumps({'status': 'ok', 'stage': 'freeze', 'plan': str(root / 'plan.json')}, ensure_ascii=False))
            return 0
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
        if args.seed not in args.seeds:
            raise ValueError('seed is not in the three paired seeds')
        freeze(root, args.notes, args.seeds, args.document, args.actor_asset)
        stage = 'performance'
        video = execute(root, root, config, args.seed)
        print(json.dumps({'status': 'ok', 'stage': 'complete', 'video': str(video), 'plan': str(root / 'plan.json')}, ensure_ascii=False))
        return 0
    except Exception as exc:
        print(json.dumps({'status': 'error', 'stage': stage, 'error': str(exc), **getattr(exc, "detail", {})}))
        return 1
