"""Issue #20. Export two actor-specific native morph tracks without editing PMX."""
import argparse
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
    args = parser.parse_args()
    names, motion = load_motion(args.names, args.motion)
    data = {'fps': 30, 'frames': len(motion),
            'direct': tracks(names, motion, False),
            'adjusted': tracks(names, motion, True)}
    args.output.mkdir()
    with (args.output / 'curves.json').open('x', encoding='utf-8') as stream:
        json.dump(data, stream, ensure_ascii=False)
    for key in ('direct', 'adjusted'):
        with (args.output / f'{key}.vmd').open('xb') as stream:
            write_vmd(stream, data[key]['weights'])


if __name__ == '__main__':
    main()
