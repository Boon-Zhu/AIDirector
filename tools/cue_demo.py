"""Freeze and render a local four-way PMX director comparison."""
import argparse
import json
import tomllib
from pathlib import Path

from aidirector.perform import digest, write
from aidirector.pmx import prepare, render, replay
from tools.director_cues import MODES, PRESETS, compose


def read(path):
    return json.loads(path.read_bytes())


def aligned_words(timeline):
    words = timeline['script']['words']
    previous = -1
    for word in words:
        first, last = word['start_frame'], word['end_frame']
        if (type(first) is not int or type(last) is not int
                or not previous < first <= last < timeline['n_frames']):
            raise ValueError('invalid word alignment')
        previous = last
    if not words:
        raise ValueError('missing word alignment')
    return words


def inputs(base, source, plan):
    frozen = read(plan / 'plan.json')['files_sha256']
    for name in ('timeline.wav', 'timeline.json', 'timeline.script.json'):
        if digest(plan / name) != frozen[name]:
            raise ValueError(f'frozen input changed: {name}')
    timeline = read(plan / 'timeline.json')
    motion = base / source['motion']
    meta = read(motion.with_suffix('.npz.json'))
    if (timeline['status'] != 'ok' or timeline['hz'] != 30 or meta['status'] != 'ok'
            or timeline['audio_sha256'] != frozen['timeline.wav']
            or meta['script_sha256'] != frozen['timeline.script.json']
            or meta['output_sha256'] != digest(motion)
            or timeline['script'] != read(plan / 'timeline.script.json')
            or timeline['n_frames'] != meta['frames']):
        raise ValueError('alignment or motion mismatch')
    words = aligned_words(timeline)
    poses = replay(base, source, (0, meta['frames'] - 1), brows='v3', eyes='b2')
    return poses, words, frozen


def build(poses, words, cues):
    unique, tracks = [], {}
    cache = {}
    for mode in MODES:
        tracks[mode] = []
        for pose in compose(poses, cues, mode, words):
            key = pose['frame'], tuple(sorted(pose['weights'].items()))
            if key not in cache:
                cache[key] = len(unique)
                unique.append({k: v for k, v in pose.items() if k != 'events'})
            tracks[mode].append(dict(index=cache[key], events=pose['events']))
    return unique, tracks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('config', 'plan', 'cues', 'out'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--actor', required=True)
    parser.add_argument('--framing', choices=('head-shoulders', 'face'), default='head-shoulders')
    args = parser.parse_args()
    base = args.config.resolve().parent
    data = read(args.config)
    actor, = [a for a in data['actors'] if a['id'] == args.actor]
    cfg = tomllib.loads((base / data['render']).read_text(encoding='utf8'))['render']
    poses, words, frozen = inputs(base, data['source'], args.plan)
    cues = read(args.cues)
    unique, tracks = build(poses, words, cues)
    job, eye = prepare(actor, (base / actor['file']).resolve(), unique)
    if set(job['empty']).intersection(job['keys']):
        raise ValueError('empty morph in use')
    job.update(mapping='pmx-family-v1+brows-v3+eyes-b2+cues-1', source_sha256=data['source']['sha256'],
               framing=args.framing)
    root = args.out.resolve()
    root.mkdir(parents=True)
    write(root / 'comparison.json', dict(actor=args.actor, actor_sha256=job['sha256'],
          scene_sha256=digest(cfg['scene']), source=data['source'], frozen=frozen,
          mapping=job['mapping'], framing=args.framing, fps=30, cues=cues, presets=PRESETS, tracks=tracks,
          controller_sha256=digest(Path(__file__).with_name('director_cues.py')),
          fallback='native squeeze only; no graphic eye replacement'))
    render(root, job, eye, cfg)
    from tools.cue_media import export
    export(root, args.plan / 'timeline.wav', cfg['ffmpeg'])


if __name__ == '__main__':
    main()
