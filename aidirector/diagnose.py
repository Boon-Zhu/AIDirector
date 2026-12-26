"""Review 30 fps motion changes and optionally render a source interval."""
import argparse
import hashlib
import json
import tomllib
import zipfile
from pathlib import Path

import numpy as np

from aidirector.finish import rotation_axes
from aidirector.render import load_motion, render_video, validate_motion


def digest(path):
    with open(path, 'rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def analyze(label, payload, candidates):
    x = np.asarray(payload['motion'])
    axes = rotation_axes(x[:, 55:61])
    a, b = axes[:, :3], axes[:, 3:]
    rotations = np.stack((a, b, np.cross(a, b)), axis=2)
    relative = rotations[:-1].transpose(0, 2, 1) @ rotations[1:]
    cosine = (np.trace(relative, axis1=1, axis2=2) - 1) / 2
    sine = np.linalg.norm(relative - relative.transpose(0, 2, 1), axis=(1, 2)) / np.sqrt(8)
    degrees = np.degrees(np.arctan2(sine, cosine))

    units = dict.fromkeys(payload['names'][1:], 'coefficient')
    units.update(dict.fromkeys(['head.x', 'head.y', 'head.z'], 'clip-relative'))
    units.update({'gaze.pitch': 'proxy', 'gaze.yaw': 'proxy', 'head.rotation': 'deg'})
    if len(units) != 57:
        raise ValueError('shape name conflicts with a reserved diagnostic channel')
    values = np.column_stack((x[:, 1:55], x[:, 61:63]))
    changes = np.column_stack((np.diff(values, axis=0), degrees))
    frames = []
    for i, row in enumerate(values):
        frames.append(dict(frame=i, seconds=i / 30, blender_frame=i + 1,
                           values=dict(zip(units, row.tolist())),
                           delta=dict(zip(units, changes[i-1].tolist())) if i else None))
    for channel, series in zip(units, changes.T):
        if len(series) and np.any(series):
            peak = int(np.argmax(abs(series))) + 1
            candidates.append(dict(track=label, channel=channel, unit=units[channel],
                                   change=float(series[peak-1]), frame=peak,
                                   range=[max(0, peak-3), min(len(x)-1, peak+3)]))
    report = dict(version=payload.get('finish', 'raw'), sha256=payload['sha256'],
                  units=units, frames=frames)
    if 'expression_gain' in payload:
        report['expression_gain'] = payload['expression_gain']
    return report


def saved_input(path):
    data = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data, dict):
        raise ValueError('expected render input object')
    _, data['motion'] = validate_motion(dict(names=data['names'], hz=data.get('fps', 30)), data['motion'])
    if data.get('finish', 'raw') not in ('raw', 'vrm-v1', 'vrm-v2', 'vrm-v3'):
        raise ValueError('unsupported finish version')
    if data.get('finish') == 'raw':
        del data['finish']
    for key in ('motion', 'names'):
        if len(bytes.fromhex(data['sha256'][key])) != 32:
            raise ValueError(f'invalid source hash: {key}')
    data['sha256']['input'] = digest(path)
    return data


def preview(config_path, tracks, bounds, out):
    settings = tomllib.loads(config_path.read_text(encoding='utf-8'))
    config = settings['render']
    samples = config.get('samples', 24)
    if type(samples) is not int or samples < 1:
        raise ValueError('render.samples must be a positive integer')
    scene = digest(config['scene'])
    regions = settings.get('regions', {})
    if not isinstance(regions, dict) or any(not isinstance(v, str) or not v for v in regions.values()):
        raise ValueError('regions must contain nonempty material substrings')
    prepared = {}
    for label, track in tracks.items():
        hashes = dict(track['sha256'])
        if 'input' in hashes and 'scene' not in hashes:
            raise ValueError('missing scene hash in saved render input')
        if hashes.setdefault('scene', scene) != scene:
            raise ValueError('scene hash mismatch')
        payload = dict(names=track['names'], motion=track['motion'].tolist(), samples=samples,
                       sha256=hashes, preview=dict(range=bounds, regions=regions))
        for key in ('translation_scale', 'gaze_scale'):
            value = float(config[key])
            if not 0 < value < float('inf') or track.get(key, value) != value:
                raise ValueError(f'invalid or mismatched {key}')
            payload[key] = value
        if 'finish' in track:
            payload.update(finish=track['finish'], cuda=config.get('cuda', False))
        if 'expression_gain' in track:
            payload['expression_gain'] = track['expression_gain']
        if track.get('finish') in ('vrm-v2', 'vrm-v3') and 'neck_share' not in track:
            raise ValueError('missing neck_share in stabilized input')
        if not 0 <= track.get('neck_share', 0) <= 1:
            raise ValueError('invalid neck_share')
        if track.get('neck_share'):
            payload['neck_share'] = track['neck_share']
        prepared[label] = payload
    rows = {}
    for label, payload in prepared.items():
        folder = out / label
        folder.mkdir()
        render_video(config, folder, payload)
        rows[label] = json.loads((folder / 'projection.json').read_text(encoding='utf-8'))
    return rows


def run(args):
    if args.names:
        names, x = load_motion(args.names, args.motion)
        before = dict(names=names, motion=x, sha256=dict(
            motion=digest(args.motion), names=digest(args.names)))
    else:
        before = saved_input(args.before)
    tracks = {'before': before}
    if args.after:
        after = saved_input(args.after)
        if (before['names'] != after['names'] or len(before['motion']) != len(after['motion'])
                or any(before['sha256'][k] != after['sha256'][k] for k in ('motion', 'names'))):
            raise ValueError('expected same source motion, names and frame count')
        tracks['after'] = after
    candidates = []
    reports = {label: analyze(label, data, candidates) for label, data in tracks.items()}
    report = dict(fps=30, tracks=reports, candidates=candidates)
    out = args.out.resolve()
    if args.candidate is not None:
        if not 0 <= args.candidate < len(candidates):
            raise ValueError('candidate index out of range')
        args.frames = candidates[args.candidate]['range']
    if args.frames and not 0 <= args.frames[0] <= args.frames[1] < len(before['motion']):
        raise ValueError('invalid inclusive source frame range')
    if bool(args.frames) != bool(args.config):
        raise ValueError('preview requires --config and either --frames or --candidate')
    if out.exists():
        raise ValueError('output already exists')
    out.mkdir(parents=True)
    if args.frames:
        report['range'] = args.frames
        report['preview'] = preview(args.config, tracks, args.frames, out)
    path = out / 'diagnostics.json'
    path.write_text(json.dumps(report, allow_nan=False), encoding='utf-8')
    return dict(status='ok', report=str(path), candidates=len(candidates))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--motion', type=Path)
    source.add_argument('--before', type=Path, help='saved render/input.json')
    parser.add_argument('--names', type=Path)
    parser.add_argument('--after', type=Path, help='paired render/input.json')
    interval = parser.add_mutually_exclusive_group()
    interval.add_argument('--frames', type=int, nargs=2, metavar=('FIRST', 'LAST'))
    interval.add_argument('--candidate', type=int, help='zero-based index in candidates')
    parser.add_argument('--config', type=Path, help='local render TOML for preview')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if bool(args.motion) != bool(args.names):
            raise ValueError('--motion and --names must be supplied together')
        print(json.dumps(run(args)))
        return 0
    except KeyError as exc:
        print(json.dumps(dict(status='error', error=f'missing input: {exc}')))
        return 1
    except (OSError, ValueError, OverflowError, TypeError, EOFError, zipfile.BadZipFile) as exc:
        print(json.dumps(dict(status='error', error=str(exc))))
        return 1
