"""Freeze and replay a matrix of LDN sources and rendering variants."""
import argparse
from functools import partial
import json
import math
from pathlib import Path
import secrets
import shutil
import sys
import tomllib
import zipfile

from . import perform
from .perform import digest, invoke, write
from .render import load_motion

FINISH = ('raw', 'vrm-v1', 'vrm-v2', 'vrm-v3')
MOTION_FILES = ('motion.npz', 'motion.npz.json')
VIDEO_FILES = ('performance.mp4', 'render/input.json', 'render/report.json', 'render/performance.mp4')


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def fields(data, required, optional=()):
    if not isinstance(data, dict) or not set(required) <= data.keys() <= set(required).union(optional):
        raise ValueError(f'expected fields {required}, optional {optional}')


def check_motion(path, source, plan):
    inputs = Path(source['plan']).parent
    config = plan['config']
    _, x = load_motion(config['names'], path)
    meta = read(path.with_suffix('.npz.json'))
    expected = dict(status='ok', seed=source['seed'], condition=source['condition'],
                    frames=source['frames'], channels=63, output_sha256=digest(path),
                    notes_sha256=digest(inputs / 'notes.json'),
                    script_sha256=digest(inputs / 'timeline.script.json'),
                    source_sha256=plan['ldn_source_sha256'],
                    checkpoint_sha256=digest(config['checkpoint']),
                    config_sha256=digest(config['ldn_config']))
    if not isinstance(meta, dict):
        raise ValueError('invalid motion metadata')
    if len(x) != source['frames']:
        raise ValueError('motion length differs from timeline')
    for key, value in expected.items():
        if meta.get(key) != value:
            raise ValueError(f'motion metadata mismatch: {key}')


def freeze(spec, root):
    data = tomllib.loads(spec.read_text(encoding='utf-8'))
    fields(data, ('source', 'variant'))
    hashes = {}
    for group in data.values():
        if not isinstance(group, list) or not group:
            raise ValueError('expected nonempty [[source]] and [[variant]] arrays')
        names = [entry['name'] for entry in group]
        if any(not isinstance(n, str) or not n.strip() for n in names) or len(set(names)) != len(names):
            raise ValueError('use unique, nonempty names within each group')

    def pin(path):
        path = path.resolve()
        hashes[str(path)] = digest(path)
        return str(path)

    seen = set()
    for source in data['source']:
        fields(source, ('name', 'plan', 'seed', 'condition'), ('motion',))
        path = (spec.parent / source['plan']).resolve()
        if path.name != 'plan.json':
            raise ValueError('source requires a perform plan.json')
        plan = perform.verify(path.parent)
        source['plan'] = pin(path)
        if type(source['seed']) is not int or source['seed'] not in plan['seeds']:
            raise ValueError('seed not in frozen plan')
        if source['condition'] not in ('baseline', 'directed'):
            raise ValueError('expected baseline or directed')
        key = (hashes[str(path)], source['seed'], source['condition'])
        if key in seen:
            raise ValueError('duplicate plan, seed and condition; use variants for the same motion')
        seen.add(key)
        timeline = read(path.parent / 'timeline.json')
        if timeline['hz'] != 30 or type(timeline['n_frames']) is not int or timeline['n_frames'] < 1:
            raise ValueError('expected 30 FPS timeline')
        source['frames'] = timeline['n_frames']
        if 'motion' in source:
            motion = (spec.parent / source['motion']).resolve()
            if motion.suffix != '.npz':
                raise ValueError('expected .npz motion')
            check_motion(motion, source, plan)
            source['motion'] = pin(motion)
            pin(motion.with_suffix('.npz.json'))

    for variant in data['variant']:
        fields(variant, ('name', 'finish'), ('render_config', 'brow_gain', 'squint_gain'))
        if variant['finish'] not in FINISH:
            raise ValueError('unsupported finish')
        for key in ('brow_gain', 'squint_gain'):
            value = variant.setdefault(key, 1.)
            if type(value) not in (int, float) or not math.isfinite(value) or value < 1:
                raise ValueError(f'invalid {key}')
            if value != 1 and variant['finish'] != 'vrm-v3':
                raise ValueError('gain requires vrm-v3')
        if 'render_config' in variant:
            config = (spec.parent / variant['render_config']).resolve()
            variant['render_config'] = pin(config)
            settings = tomllib.loads(config.read_text(encoding='utf-8'))['render']
            if not Path(settings['scene']).is_absolute():
                raise ValueError('use an absolute scene path in variant render_config')
            pin(Path(settings['scene']))

    root.mkdir(parents=True, exist_ok=False)
    write(root / 'experiment.json', dict(version=1, hashes=hashes, **data))
    write(root / 'lock.json', {'sha256': digest(root / 'experiment.json')})
    return dict(sources=len(data['source']), variants=len(data['variant']), experiment=str(root))


def load(root):
    path = root / 'experiment.json'
    stamp = digest(path)
    if stamp != read(root / 'lock.json')['sha256']:
        raise ValueError('experiment changed')
    data = read(path)
    if data['version'] != 1:
        raise ValueError('unsupported experiment')
    for file, expected in data['hashes'].items():
        if digest(file) != expected:
            raise ValueError(f'frozen dependency changed: {file}')
    plans = [perform.verify(Path(s['plan']).parent) for s in data['source']]
    return stamp, data, plans


def artifact(folder, files, binding, run, build):
    """Reuse only complete matching stages. Archive failed attempts on explicit run."""
    record = folder / 'record.json'
    if record.exists():
        try:
            saved = read(record)
            if (saved['binding'] == binding and
                    saved['files'] == {key: digest(folder / key) for key in files}):
                return saved['files']
        except (OSError, KeyError, TypeError, ValueError):
            pass
    if not run:
        raise ValueError(f'incomplete or invalid stage: {folder}')
    perform.archive_sample(folder.parent, folder.name)
    folder.mkdir(parents=True)
    build(folder)
    hashes = {key: digest(folder / key) for key in files}
    write(record, dict(binding=binding, files=hashes))
    return hashes


def prepare_motion(source, plan, need_visemes, folder):
    config = plan['config']
    inputs = Path(source['plan']).parent
    if 'motion' in source:
        for name, suffix in zip(MOTION_FILES, ('', '.json')):
            shutil.copyfile(source['motion'] + suffix, folder / name)
    else:
        perform.generate_motion(folder, inputs, config, source['seed'], source['condition'])
    check_motion(folder / 'motion.npz', source, plan)
    if need_visemes:
        invoke(folder, 'visemes', [sys.executable, '-m', 'aidirector', 'ldn', 'visemes',
                                   '--source', config['ldn_source'], '--timeline', inputs / 'timeline.json',
                                   '--out', folder / 'visemes.json'])


def render_sample(inputs, config, motion, variant, folder):
    settings = variant.get('render_config', config['render_config'])
    command = [sys.executable, '-m', 'aidirector', 'render', '--config', settings,
               '--motion', motion / 'motion.npz', '--names', config['names'], '--out', folder / 'render']
    finish = variant['finish']
    if finish != 'raw':
        command += ['--visemes', motion / 'visemes.json', '--audio', inputs / 'timeline.wav']
    if finish in ('vrm-v2', 'vrm-v3'):
        command.append('--stabilize')
    if finish == 'vrm-v3':
        command += ['--smooth-brows', '--brow-gain', str(variant['brow_gain']),
                    '--squint-gain', str(variant['squint_gain'])]
    invoke(folder, 'render', command)
    perform.mux(folder, inputs, config)


def check_render(folder, variant, source, config, hashes):
    report = read(folder / 'render/report.json')
    settings = Path(variant.get('render_config', config['render_config']))
    renderer = tomllib.loads(settings.read_text(encoding='utf-8'))['render']
    expected = dict(motion=hashes['motion.npz'], names=digest(config['names']),
                    scene=digest(settings.parent / renderer['scene']))
    if variant['finish'] != 'raw':
        expected.update(visemes=hashes['visemes.json'],
                        audio=digest(Path(source['plan']).parent / 'timeline.wav'))
    gain = report.get('expression_gain', {})
    if (report['frames'] != source['frames'] or report['fps'] != 30
            or report['input_sha256'] != expected
            or report.get('finish', 'raw') != variant['finish']
            or gain.get('brow', 1) != variant['brow_gain']
            or gain.get('squint', 1) != variant['squint_gain']):
        raise ValueError(f'render report mismatch: {folder}')


def process(root, run=False):
    stamp, data, plans = load(root)
    need_visemes = any(v['finish'] != 'raw' for v in data['variant'])
    files = MOTION_FILES + (('visemes.json',) if need_visemes else ())
    samples = []
    for i, (source, plan) in enumerate(zip(data['source'], plans)):
        inputs = Path(source['plan']).parent
        config = plan['config']
        group = root / f'source-{i:03}'
        motion = group / 'motion'
        binding = dict(experiment=stamp, source=i)
        hashes = artifact(motion, files, binding, run, partial(prepare_motion, source, plan, need_visemes))
        check_motion(motion / 'motion.npz', source, plan)
        for j, variant in enumerate(data['variant']):
            folder = group / f'variant-{j:03}'
            job = dict(binding, variant=j, inputs=hashes)
            outputs = artifact(folder, VIDEO_FILES, job, run,
                               partial(render_sample, inputs, config, motion, variant))
            check_render(folder, variant, source, config, hashes)
            samples.append(dict(source=source['name'], variant=variant['name'], frames=source['frames'],
                                condition=source['condition'], seed=source['seed'],
                                directory=folder.relative_to(root).as_posix(), motion_sha256=hashes['motion.npz'],
                                video_sha256=outputs['performance.mp4']))
    manifest = dict(experiment_sha256=stamp, samples=samples)
    if run:
        if load(root)[0] != stamp:
            raise ValueError('experiment changed during run')
        write(root / 'results.json', manifest)
    elif read(root / 'results.json') != manifest:
        raise ValueError('results manifest changed')
    return manifest


def export_review(root, out, private):
    manifest = process(root)
    if out == private or out.is_relative_to(private) or private.is_relative_to(out):
        raise ValueError('review and private directories must be separate')
    if out.exists() or private.exists():
        raise ValueError('review and private outputs must be new')
    samples = manifest['samples'].copy()
    secrets.SystemRandom().shuffle(samples)
    private.mkdir(parents=True)
    out.mkdir(parents=True)
    mapping = {}
    for i, sample in enumerate(samples, 1):
        name = f'{i:03}.mp4'
        source = root / sample['directory'] / 'performance.mp4'
        shutil.copyfile(source, out / name)
        if digest(out / name) != sample['video_sha256']:
            raise ValueError('exported video hash mismatch')
        mapping[name] = sample
    write(private / 'mapping.json', dict(experiment=str(root), sha256=manifest['experiment_sha256'],
                                         samples=mapping))
    return dict(count=len(mapping), review=str(out), mapping=str(private / 'mapping.json'))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    freeze_cmd = commands.add_parser('freeze', help='freeze a local TOML matrix against perform plans')
    freeze_cmd.add_argument('--spec', type=Path, required=True)
    freeze_cmd.add_argument('--out', type=Path, required=True)
    for action in ('run', 'verify', 'review'):
        cmd = commands.add_parser(action)
        cmd.add_argument('--experiment', type=Path, required=True)
        if action == 'review':
            cmd.add_argument('--out', type=Path, required=True)
            cmd.add_argument('--private', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.action == 'freeze':
            result = freeze(args.spec.resolve(), args.out.resolve())
        elif args.action == 'review':
            result = export_review(args.experiment.resolve(), args.out.resolve(), args.private.resolve())
        else:
            result = process(args.experiment.resolve(), run=args.action == 'run')
        print(json.dumps(dict(status='ok', **result), ensure_ascii=False))
        return 0
    except (OSError, ValueError, TypeError, KeyError, RuntimeError, EOFError, zipfile.BadZipFile) as exc:
        print(json.dumps(dict(status='error', stage=args.action, error=str(exc)), ensure_ascii=False))
        return 1
