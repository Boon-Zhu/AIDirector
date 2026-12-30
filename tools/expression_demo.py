"""Render a frozen comparison of continuous director presets on a verified take."""
import argparse
import tomllib
from pathlib import Path

from aidirector.perform import digest, write
from aidirector.pmx import prepare, render
from tools.cue_demo import inputs, read
from tools.expression import DEFAULT, PRESETS, apply


def build(poses, words, groups):
    styles = {'base': {}}
    panels = {}
    if not groups or groups.keys() - {'brows', 'eyes', 'mouth', 'combined'}:
        raise ValueError('expected expression panels')
    for group, variants in groups.items():
        if not isinstance(variants, list) or not 1 <= len(variants) <= 5:
            raise ValueError('expected one to five variants per panel')
        panels[group] = ['base']
        for i, style in enumerate(variants, 1):
            if not isinstance(style, dict) or (group != 'combined' and set(style) != {group}):
                raise ValueError(f'invalid {group} comparison')
            name = f'{group}-{i}'
            panels[group].append(name)
            styles[name] = style

    # Only share renders with identical weights at the same source frame.
    unique, cache, tracks = [], {}, {}
    for name, style in styles.items():
        tracks[name] = []
        for pose in apply(poses, words, style):
            key = pose['frame'], tuple(sorted((k, v) for k, v in pose['weights'].items() if v))
            if key not in cache:
                cache[key] = len(unique)
                unique.append(pose)
            tracks[name].append({'index': cache[key]})
    return unique, tracks, panels


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('config', 'plan', 'styles', 'out'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--actor', required=True)
    args = parser.parse_args()
    data = read(args.config)
    base = args.config.resolve().parent
    actor, = [a for a in data['actors'] if a['id'] == args.actor]
    cfg = tomllib.loads((base / data['render']).read_text(encoding='utf8'))['render']
    poses, words, frozen = inputs(base, data['source'], args.plan)
    groups = read(args.styles)
    unique, tracks, panels = build(poses, words, groups)
    job, eye = prepare(actor, (base / actor['file']).resolve(), unique)
    if set(job['empty']).intersection(job['keys']):
        raise ValueError('empty morph in use')
    job.update(mapping='v3+b2+expression-2', framing='head-shoulders',
               expression_preview=True, source_sha256=data['source']['sha256'])
    root = args.out.resolve()
    root.mkdir(parents=True)
    write(root / 'comparison.json', dict(actor=args.actor, actor_sha256=job['sha256'],
          scene_sha256=digest(cfg['scene']), source=data['source'], frozen=frozen,
          mapping=job['mapping'], framing=job['framing'], fps=30, panels=panels,
          styles=groups, presets=PRESETS, default_strength=DEFAULT, tracks=tracks,
          controller_sha256=digest(Path(__file__).with_name('expression.py'))))
    render(root, job, eye, cfg)
    from tools.cue_media import export
    export(root, args.plan / 'timeline.wav', cfg['ffmpeg'])
    from tools.expression_player import publish
    publish(root)


if __name__ == '__main__':
    main()
