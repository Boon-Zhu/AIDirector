"""Local PMX actor inspection and pose replay."""
import argparse
import json
import subprocess
import tomllib
from pathlib import Path

import numpy as np

from .perform import digest, write
from .pmx_model import parse, brow_change
from .render import load_motion


def replay(base, source, span, *, brows='lift', eyes='legacy'):
    from tools.pmx_curves import calibrated_tracks
    names, raw = load_motion(base / source['names'], base / source['motion'])
    path = base / source['input']
    data = json.loads(path.read_bytes())
    motion = np.array(data['motion'], float)
    if (digest(path) != source['sha256'] or data.get('finish') != 'vrm-v3' or data['names'] != names
            or motion.shape != raw.shape or not np.isfinite(motion).all()
            or any(data['sha256'][k] != digest(base / source[k]) for k in ('names', 'motion'))):
        raise ValueError('v3 source mismatch')
    first, last = span
    if not 0 <= first <= last < len(raw):
        raise ValueError('invalid source frame range')
    scale = data['gaze_scale']
    tracks = calibrated_tracks(names, motion, lower_lids=True, gaze_scale=scale)['weights']
    motion[:, 61:] *= scale
    poses = [dict(name=f'frame-{i}', frame=i, motion=motion[i].tolist(),
                  weights={k: seq[i] for k, seq in tracks.items()}) for i in range(first, last + 1)]
    if brows != 'lift':
        from tools.brow_study import candidate, linear, stronger
        mapping = {'v1': candidate, 'v2': stronger, 'v3': linear}[brows]
        for pose in poses:
            channels = dict(zip(names, np.clip(pose['motion'][:52], 0, 1)))
            # Replace all four lift keys, including zero weights.
            pose['weights'].update(mapping(channels))
    if eyes == 'b2':
        from tools.eye_study import eyelids
        for pose in poses:
            weights = pose['weights']
            # B2 replaces the other five legacy eye tracks and drops these two.
            del weights['笑い'], weights['ジト目']
            weights.update(eyelids(dict(zip(names, pose['motion'])), 'joint2'))
    elif eyes != 'legacy':
        raise ValueError('unknown eye mapping')
    return poses


def prepare(actor, path, poses):
    model = parse(path.read_bytes())
    textures = [(path.parent / t).resolve() for t in model.textures]
    layers = actor['layers']
    hide = set(actor.get('hide', [])) | set(layers[1:])
    eye = []
    for name, tex, _, alpha in model.materials:
        if name in layers or (alpha and name not in hide):
            if tex < 0 or not textures[tex].is_relative_to(path.parent) or not textures[tex].is_file():
                raise ValueError(f'missing or external texture for material {name}')
            if name in layers:
                eye.append(textures[tex])
    if not eye or not set(actor['pivots']) <= dict(model.bones).keys():
        raise ValueError('missing eye layer or rig pivot')
    keys = set().union(*(p['weights'] for p in poses)) - {'gaze'}
    missing = sorted(keys - model.deltas.keys())
    if missing:
        raise ValueError(f'missing vertex morphs: {missing}')
    brows = {side: model.deltas['上' + side][0] for side in '左右' if '上' + side in model.deltas}
    for i, pose in enumerate(poses):
        moved = model.points[:, :3].copy()
        for key, value in pose['weights'].items():
            if not np.isfinite(value) or (key != 'gaze' and not 0 <= value <= 1):
                raise ValueError(f'invalid weight: {key} in {pose["name"]}')
            if key != 'gaze':
                indices, delta = model.deltas[key]
                moved[indices] += delta * value
        pose.update(image=f'{i:04d}.png', brow={k: brow_change(model.points, moved, ids)
                                               for k, ids in brows.items()})
    return dict(actor, file=str(path), textures=list(map(str, textures)), keys=sorted(keys),
                hide=sorted(hide), poses=poses, sha256=digest(path), morphs=model.types,
                empty=[k for k, (_, d) in model.deltas.items() if not d.any()],
                units='PMX vertical displacement before bone rotation', mapping='pmx-family-v1',
                unavailable=['上' + k for k in '左右' if k not in brows]), eye


def render(root, job, eye, cfg):
    from PIL import Image
    with Image.open(eye[0]) as src:
        image = src.convert('RGBA')
    for layer in eye[1:]:
        with Image.open(layer) as src:
            image.alpha_composite(src.convert('RGBA').resize(image.size))
    image.save(root / 'eye.png')
    job['scene_sha256'] = digest(cfg['scene'])
    write(root / 'job.json', job)
    with (root / 'blender.log').open('wb') as log:
        result = subprocess.run([cfg['blender'], '-b', cfg['scene'], '--python-exit-code', '1',
                                 '--python', Path(__file__).with_name('pmx_blender.py'), '--', root],
                                stdout=log, stderr=subprocess.STDOUT)
    if result.returncode:
        raise ValueError(f'Blender failed: {root / "blender.log"}')
    job['camera'] = json.loads((root / 'camera.json').read_bytes())
    for pose in job['poses']:
        path = root / pose['image']
        with Image.open(path) as pic:
            pic.load()
            if pic.size != (512, 512) or not any(a != b for a, b in pic.convert('RGB').getextrema()):
                raise ValueError(f'invalid pose image {path}')
        pose['sha256'] = digest(path)
    write(root / 'report.json', job)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=['check', 'render'])
    p.add_argument('--config', type=Path, required=True)
    p.add_argument('--actor')
    p.add_argument('--frames', type=int, nargs=2)
    p.add_argument('--eyes', choices=('legacy', 'b2'), default='legacy',
                   help='Replay only. Use b2 for the approved eyelid baseline (#28).')
    p.add_argument('--brows', choices=('lift', 'v1', 'v2', 'v3'), default='lift',
                   help='Replay only. Experimental v1/v2/v3 for the selected actor (#27).')
    p.add_argument('--out', type=Path)
    args = p.parse_args(argv)
    current = None
    try:
        base = args.config.resolve().parent
        data = json.loads(args.config.read_bytes())
        if args.eyes != 'legacy' and not args.frames:
            raise ValueError('eye mapping requires --frames')
        if args.brows != 'lift' and not (args.frames and args.actor):
            raise ValueError('experimental brows require --frames and --actor')
        if args.frames:
            poses = replay(base, data['source'], args.frames, brows=args.brows, eyes=args.eyes)
            source = data['source']['sha256']
        else:
            manifest = base / data['poses']
            poses = [dict(name=k, weights=v, frame=None) for k, v in json.loads(manifest.read_bytes()).items()]
            source = digest(manifest)
        actors = [a for a in data['actors'] if args.actor is None or a['id'] == args.actor]
        if not poses or not actors or len({a['id'] for a in actors}) != len(actors):
            raise ValueError('expected poses and unique selected actors')
        if args.action == 'render':
            if not args.out:
                raise ValueError('render requires --out')
            cfg = tomllib.loads((base / data['render']).read_text(encoding='utf8'))['render']
            args.out.mkdir(parents=True)
        results = []
        for i, actor in enumerate(actors):
            current = actor['id']
            job, eye = prepare(actor, (base / actor['file']).resolve(), [dict(x) for x in poses])
            job['source_sha256'] = source
            if args.brows != 'lift':
                job['mapping'] = 'pmx-family-v1+brows-' + args.brows
            if args.eyes != 'legacy':
                job['mapping'] += '+eyes-' + args.eyes
            if args.action == 'render':
                root = args.out.resolve() / str(i)
                root.mkdir()
                render(root, job, eye, cfg)
            results.append({k: job[k] for k in ('id', 'sha256', 'source_sha256', 'mapping', 'empty',
                                                 'unavailable', 'units', 'poses', 'morphs')})
        print(json.dumps(dict(status='ok', actors=results)))
        return 0
    except (OSError, ImportError, ValueError, KeyError, TypeError, IndexError) as exc:
        print(json.dumps(dict(status='error', actor=current, error=str(exc))))
        return 1
