"""Experimental #27 brow mappings for 沃雅妮莎. VMD is unchanged."""
from math import isfinite


def candidate(values):
    """Original v1, with only per-side keys."""
    return {k: min(1., v) for k, v in _targets(values, .18).items()}


def stronger(values):
    """V2. On this actor each bilateral delta equals the sum of both side deltas."""
    return _share(_targets(values, .32))


def linear(values):
    """V3. Scale height contributions independently of the tilt signal."""
    return _share(_targets(values, .32, down_height=2.1, outer_height=1.6, tilt=1.08))


def _share(weights):
    for key in ('怒り', '困る', 'にこり', '上', '下'):
        # Only allocate shared travel when a side would otherwise clip.
        left, right = weights[key + '左'], weights[key + '右']
        shared = min(1., left, right, max(0., max(left, right) - 1.))
        weights[key] = shared
        weights[key + '左'] = min(1., left - shared)
        weights[key + '右'] = min(1., right - shared)
    return weights


def _targets(values, gain, *, down_height=1., outer_height=1., tilt=1.):
    """Fit tail minus head first, then mean height, in % of neutral eye width."""
    def channel(key):
        value = values.get(key, 0.)
        if not isfinite(value) or not 0 <= value <= 1:
            raise ValueError(key)
        return value

    weights = {}
    inner = channel('browInnerUp')
    for side, suffix in [('Left', '左'), ('Right', '右')]:
        down = channel('browDown' + side)
        outer = channel('browOuterUp' + side)
        head = gain * (41.526 * inner - 50.777 * down - 13.357 * outer)
        tail = gain * (33.521 * outer - 35.126 * down)
        mean = (head + tail) / 2
        # Extra translation only. Preserve the original inner-up contribution.
        mean += gain * ((outer_height - 1) * 10.082 * outer
                        - (down_height - 1) * 42.9515 * down)
        steep = max(0., (tail - head) * tilt / 12.522)
        droop = max(0., (head - tail) * tilt / 7.537)
        lift = mean + 5.610 * steep + 2.5635 * droop
        weights['怒り' + suffix] = steep
        weights['困る' + suffix] = droop
        weights['にこり' + suffix] = droop
        weights['上' + suffix] = max(0., lift / 7.248)
        weights['下' + suffix] = max(0., -lift / 15.447)
    return weights


def inputs():
    inner = 'browInnerUp'
    dl, dr = 'browDownLeft', 'browDownRight'
    ol, oright = 'browOuterUpLeft', 'browOuterUpRight'
    poses = {'neutral': {}}
    for key in (inner, dl, dr, ol, oright):
        for value in (.5, 1):
            poses[key + str(value)] = {key: value}
    for name, keys in [('down', [dl, dr]), ('outer', [ol, oright]),
                       ('allup', [inner, ol, oright]), ('cross', [dl, oright]),
                       ('cancel', [inner, dl]), ('stack', [dl, ol]),
                       ('triple', [inner, dl, ol])]:
        poses[name] = dict.fromkeys(keys, 1)
    return poses


def comparison():
    """Build a pose manifest for pmx render, alternating baseline and candidate."""
    poses = {}
    for name, values in inputs().items():
        old = {}
        for side, suffix in [('Left', '左'), ('Right', '右')]:
            lift = (values.get('browInnerUp', 0) + values.get('browOuterUp' + side, 0)) / 2
            lift -= values.get('browDown' + side, 0)
            old['上' + suffix] = max(0, lift)
            old['下' + suffix] = max(0, -lift)
        poses[name + 'old'] = old
        poses[name + 'new'] = candidate(values)
    return poses
