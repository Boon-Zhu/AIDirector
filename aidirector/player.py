"""Offline anonymous comparison from verified experiment samples."""
import argparse
import hashlib
import json
from pathlib import Path
import secrets
import subprocess
import tomllib

from . import experiment, quality
from .perform import digest, write


def compose(ffmpeg, clips, output):
    if not 1 <= len(clips) <= 3:
        raise ValueError('choose one to three clips')
    cmd = [ffmpeg, '-v', 'error', '-n']
    filters = []
    for i, path in enumerate(clips):
        cmd += ['-i', path]
        filters.append(f'[{i}:v]scale=960:540,setsar=1[v{i}]')
    if len(clips) > 1:
        filters.append(''.join(f'[v{i}]' for i in range(len(clips))) + f'hstack=inputs={len(clips)}[all]')
    subprocess.run(cmd + ['-filter_complex', ';'.join(filters), '-map', '[all]' if len(clips)>1 else '[v0]',
                          '-map', '0:a:0', '-map_metadata', '-1', '-map_chapters', '-1',
                          '-c:v', 'libvpx', '-deadline', 'realtime', '-cpu-used', '4', '-threads', '8',
                          '-g', '15', '-crf', '10', '-b:v', f'{len(clips)*3}M',
                          '-c:a', 'libopus', output], check=True, stderr=subprocess.PIPE)


def export(root, indices, out, private, captions, context):
    if out == private or out in private.parents or private in out.parents or out.exists() or private.exists():
        raise ValueError('use new and disjoint output folders')
    samples = experiment.process(root)['samples']
    _, matrix, plans = experiment.load(root)
    if not 1 <= len(indices) <= 3 or len(set(indices)) != len(indices) or not all(0 <= i < len(samples) for i in indices):
        raise ValueError('choose one to three distinct sample indices')
    order = [samples[i] for i in indices]
    secrets.SystemRandom().shuffle(order)
    clips, checks, common, motions = [], [], set(), {}
    for sample in order:
        i = next(i for i, s in enumerate(matrix['source']) if s['name'] == sample['source'])
        src = matrix['source'][i]
        variant = next(v for v in matrix['variant'] if v['name'] == sample['variant'])
        cfg = plans[i]['config']
        render = Path(variant.get('render_config', cfg['render_config']))
        settings = tomllib.loads(render.read_text(encoding='utf8'))
        base = Path(src['plan']).parent
        folder = root / sample['directory']
        clip = folder / 'performance.mp4'
        ffmpeg = settings['render']['ffmpeg']
        n = sample['frames']
        report = experiment.read(folder / 'render/report.json')
        result = quality.check(clip, report, settings, True, n)
        if result['failures'] or result['video_sha256'] != sample['video_sha256']:
            raise ValueError(f'quality check failed: {result["failures"]}')
        checks.append(result)
        track = subprocess.check_output([ffmpeg, '-v', 'error', '-i', clip, '-map', '0:a:0',
                                         '-f', 's16le', '-'], stderr=subprocess.PIPE)
        timeline = experiment.read(base / 'timeline.json')
        common.add((digest(base / 'timeline.wav'), digest(base / 'timeline.json'),
                    hashlib.sha256(track).hexdigest(), n, src['seed']))
        if motions.setdefault(src['condition'], sample['motion_sha256']) != sample['motion_sha256']:
            raise ValueError('different motion for the same condition')
        clips.append(clip)
    if len(common) != 1:
        raise ValueError('audio, timeline or seed mismatch')
    words = [[w['start_frame'], w['end_frame'], w['w']] for w in timeline['script']['words']] if captions else []
    info = dict(frames=n, labels=list('ABC'[:len(order)]), words=words, context=context)
    private.mkdir(parents=True)
    write(private / 'mapping.json', dict(samples=order, quality=checks))
    out.mkdir(parents=True)
    compose(ffmpeg, clips, out / 'comparison.webm')
    page = Path(__file__).with_name('player.html').read_text(encoding='utf8')
    (out / 'index.html').write_text(page.replace('__DATA__', json.dumps(info).replace('<', r'\u003c')), encoding='utf8')
    return dict(status='ok', count=len(order), frames=n, review=sum(len(c['review']) for c in checks))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('experiment', 'out', 'private'):
        p.add_argument('--' + name, required=True, type=Path)
    p.add_argument('--samples', nargs='+', type=int, required=True)
    p.add_argument('--captions', action='store_true')
    p.add_argument('--context', type=Path)
    a = p.parse_args(argv)
    try:
        result = export(a.experiment.resolve(), a.samples, a.out.resolve(), a.private.resolve(),
                        a.captions, a.context.read_text(encoding='utf8') if a.context else '')
        print(json.dumps(result))
        return 0
    except (ValueError, OSError, TypeError, KeyError, RuntimeError, subprocess.SubprocessError) as exc:
        print(json.dumps(dict(status='error', error=str(exc))))
        return 1
