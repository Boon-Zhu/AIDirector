"""Reproduce issue #17 measurements at 30 fps. See docs/experiments/retention.md."""
import argparse
import json
from pathlib import Path

import numpy as np

from aidirector.finish import rotation_axes, stabilize_motion
from aidirector.render import load_motion, validate_motion

# inclusive search interval, cue onset, minimum positive excursion
WINDOWS = {
    'gaze': (14, 31, 18, .01),
    'head': (18, 62, 22, 2),
    'brow': (30, 53, 34, .05),
    'blink': (61, 82, 65, .1),
    'wide': (32, 104, 36, .05),
}
SHAPES = {
    'brow': ['browInnerUp', 'browOuterUpLeft', 'browOuterUpRight'],
    'blink': ['eyeBlinkLeft', 'eyeBlinkRight'],
    'wide': ['eyeWideLeft', 'eyeWideRight'],
}


def signals(x, names):
    axes = rotation_axes(x[:, 55:61])
    forward = np.cross(axes[:, :3], axes[:, 3:])
    result = {key: x[:, [names.index(n) for n in group]].mean(axis=1)
              for key, group in SHAPES.items()}
    result['gaze'] = x[:, 62]
    result['head'] = np.degrees(np.arctan2(forward[:, 0], forward[:, 2]))
    return result


def event(raw, filtered, window):
    start, end, cue, floor = window
    reference = float(np.median(raw[cue-8:cue]))
    peak = float(max(raw[start:end+1]) - reference)

    def describe(values):
        y = values[start:end+1] - reference
        i = int(y.argmax())
        result = dict(max=float(y[i]), min=float(y.min()), peak=start+i,
                      boundary=i in (0, len(y)-1), detected=bool(y[i] >= floor))
        if peak >= floor and y[i] >= peak / 2:
            a = b = i
            while a and y[a-1] >= peak / 2:
                a -= 1
            while b+1 < len(y) and y[b+1] >= peak / 2:
                b += 1
            result.update(first=start+a, last=start+b, duration=b-a+1,
                          truncated=a == 0 or b == len(y)-1)
        return result

    before, after = describe(raw), describe(filtered)
    return dict(reference=reference, before=before, after=after,
                retention=after['max']/peak if peak >= floor else None,
                shift=after['peak']-before['peak'] if peak >= floor and after['detected'] else None)


def known(names, ramp, hold):
    x = np.zeros((150, 63))
    t = np.arange(len(x))
    pulse = np.clip(np.minimum(t-39, 39+2*ramp+hold-1-t)/ramp, 0, 1)
    for group in SHAPES.values():
        for name in group:
            x[:, names.index(name)] = .8*pulse
    x[:, 62] = .08*pulse
    angle = np.radians(18*pulse)
    x[:, 55], x[:, 57], x[:, 59] = np.cos(angle), -np.sin(angle), 1
    return x


def compare(x, names, windows):
    before = signals(x, names)
    after = signals(stabilize_motion(x, names, smooth_brows=True), names)
    return {k: event(before[k], after[k], w) for k, w in windows.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('names', type=Path)
    parser.add_argument('--motion', type=Path, help='150-frame #17 source NPZ')
    args = parser.parse_args()
    if args.motion:
        names, x = load_motion(args.names, args.motion)
        if len(x) != 150:
            parser.error('expected 150 frames')
        result = compare(x, names, WINDOWS)
    else:
        info = json.loads(args.names.read_text(encoding='utf8'))
        names, _ = validate_motion(info, np.zeros((1, 63)))
        windows = {k: (20, 130, 40, w[-1]) for k, w in WINDOWS.items()}
        result = {label: compare(known(names, ramp, hold), names, windows)
                  for label, ramp, hold in [('pulse', 1, 1), ('fast', 3, 2), ('held', 3, 45)]}
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
