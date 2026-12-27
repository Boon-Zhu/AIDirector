"""Issue #20. Export two actor-specific native morph tracks without editing PMX."""
import argparse
import hashlib
import json
import struct
from pathlib import Path

import numpy as np

from aidirector.render import load_motion


def tracks(names, motion, adjusted):
    used = set()

    def channel(name):
        used.add(name)
        return np.clip(motion[:, names.index(name)], 0, 1)

    def mean(name):
        return (channel(name + 'Left') + channel(name + 'Right')) / 2

    left = channel('eyeBlinkLeft')
    right = channel('eyeBlinkRight')
    jaw = channel('jawOpen')
    if adjusted:
        left = np.minimum(1, left * 1.45)
        right = np.minimum(1, right * 1.45)
        jaw = np.clip(3 * (jaw - channel('mouthClose')), 0, 1)
    blink = np.minimum(left, right)
    brow = channel('browInnerUp')
    corner = mean('mouthSmile') - mean('mouthFrown')
    rounded = np.maximum(channel('mouthFunnel'), channel('mouthPucker'))
    result = {
        'まばたき': blink,
        'ウィンク': left - blink,
        'ウィンク右': right - blink,
        'びっくり': mean('eyeWide') * (1 - np.maximum(left, right)),
        'あ': jaw * (1 - rounded),
        'お': jaw * rounded,
        '口角上げ': np.maximum(corner, 0),
        '口角下げ': np.maximum(-corner, 0),
    }
    for side, suffix in [('Left', '左'), ('Right', '右')]:
        lift = (brow + channel('browOuterUp' + side)) / 2 - channel('browDown' + side)
        result['上' + suffix] = np.maximum(lift, 0)
        result['下' + suffix] = np.maximum(-lift, 0)
    return {
        'weights': {k: v.tolist() for k, v in result.items()},
        'unused_shapes': sorted(set(names[1:]) - used),
    }


def calibrated_tracks(names, motion, *, lower_lids=False, gaze_scale=1.0):
    """Keep v3 timing. Share the remaining lid travel between two native poses."""
    result = tracks(names, motion, True)
    weights = result['weights']
    squint = ['eyeSquintLeft', 'eyeSquintRight']
    amount = np.clip(motion[:, [names.index(k) for k in squint]], 0, 1).mean(axis=1)
    result['unused_shapes'] = sorted(set(result['unused_shapes']) - set(squint))
    blink = np.asarray(weights['まばたき'])
    wink = np.maximum(weights['ウィンク'], weights['ウィンク右'])
    room = np.maximum(0, 1 - blink - wink - weights['びっくり'])
    narrow = room * np.minimum(1, 1.55 * amount)
    if lower_lids:
        # On this PMX, 笑い lifts the lower lid without moving the mouth.
        # Keep full closure on the two closed poses; 下眼上 fades with room.
        # Positive X rotation looks up in the calibrated Blender eye basis.
        up = np.clip(motion[:, 61] * gaze_scale / .10, 0, 1)
        weights['まばたき'] = (.85 * blink).tolist()
        weights['笑い'] = (.15 * blink + (.45 - .25 * up) * narrow).tolist()
        weights['ジト目'] = (.09 * (1 - up) * narrow).tolist()
        weights['下眼上'] = ((.89 + .11 * up) * narrow).tolist()
    else:
        weights['まばたき'] = (blink + .36 * narrow).tolist()
        weights['ジト目'] = (.64 * narrow).tolist()
    for key in ('あ', 'お'):
        weights[key] = (.8 * np.asarray(weights[key])).tolist()
    return result


def write_vmd(stream, weights):
    """VMD 0002, morph frames only. No model binding or bone keys."""
    count = sum(len(values) for values in weights.values())
    stream.write(struct.pack('<30s20sII', b'Vocaloid Motion Data 0002', b'', 0, count))
    for name, values in weights.items():
        encoded = name.encode('cp932')
        if len(encoded) > 15:
            raise ValueError(f'VMD morph name too long: {name}')
        for frame, weight in enumerate(values):
            stream.write(struct.pack('<15sIf', encoded, frame, weight))
    stream.write(bytes(16))  # No camera, light, shadow or visibility/IK frames.


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('names', type=Path)
    parser.add_argument('motion', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--v3', type=Path, help='matching vrm-v3 render input.json')
    args = parser.parse_args()
    names, motion = load_motion(args.names, args.motion)
    if args.v3:
        payload = json.loads(args.v3.read_bytes())
        hashes = {k: hashlib.sha256(p.read_bytes()).hexdigest()
                  for k, p in [('names', args.names), ('motion', args.motion)]}
        finished = np.asarray(payload['motion'], dtype=float)
        if (payload.get('finish') != 'vrm-v3' or payload['names'] != names
                or any(payload['sha256'].get(k) != v for k, v in hashes.items())
                or finished.shape != motion.shape or not np.isfinite(finished).all()):
            parser.error('expected a matching vrm-v3 render input')
        versions = {'adjusted': tracks(names, finished, True),
                    'calibrated': calibrated_tracks(names, finished),
                    'lower_lids': calibrated_tracks(names, finished, lower_lids=True,
                                                    gaze_scale=payload['gaze_scale'])}
    else:
        versions = {'direct': tracks(names, motion, False),
                    'adjusted': tracks(names, motion, True)}
    data = {'fps': 30, 'frames': len(motion), **versions}
    if args.v3:
        data.update(finish='vrm-v3', sha256=payload['sha256'])
    args.output.mkdir()
    with (args.output / 'curves.json').open('x', encoding='utf-8') as stream:
        json.dump(data, stream, ensure_ascii=False)
    for key in versions:
        with (args.output / f'{key}.vmd').open('xb') as stream:
            write_vmd(stream, data[key]['weights'])


if __name__ == '__main__':
    main()
