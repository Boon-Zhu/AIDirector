"""Local director layer over PMX v3 brows and B2 eyelids, at 30 fps."""

BROWS = {k + side for k in ('上', '下', '困る', '怒り', 'にこり') for side in ('', '左', '右')}
BLINK = {'まばたき', 'ウィンク２', 'ウィンク２右'}
EYES = BLINK | {'ウィンク', 'ウィンク右', 'びっくり', '下眼上'}
REGIONS = {'brows': BROWS, 'eyes': EYES, 'mouth': {'口角上げ', '口角下げ'}}
PRESETS = {
    'brows': {'level': {'下': .15}, 'worried': {'困る': 1.}},
    'eyes': {'half': {'じと目': .98}, 'smile': {'笑い': .58}, 'squeeze': {'笑い': 1.}},
    'mouth': {'short': {'口横狭め': .50}, 'down': {'口角下げ': .50}},
}
MODES = ('base', 'together', 'staggered', 'accent')


def bias_pose(pose, *, tail_drop, narrow):
    """Add a persistent tendency to a v3/B2 pose without replacing its tracks."""
    if not (0 <= tail_drop <= 1 and 0 <= narrow <= 1):
        raise ValueError('bias outside [0, 1]')
    w = pose['weights'].copy()
    if tail_drop:
        w['困る'] = min(1., w['困る'] + tail_drop)
    if narrow:
        # A shared upper-lid morph must fit the more closed eye. Leave
        # extra room for the curved lid and fade out completely at closure.
        used = max(w['ウィンク２' + side] + .7 * w['ウィンク' + side] for side in ('', '右'))
        room = max(0., 1 - w['まばたき'] - used)
        w['じと目'] = narrow * room
    return dict(pose, weights=w)


def smooth(t):
    t = min(1., max(0., t))
    return t * t * (3 - 2 * t)


def schedule(config, mode, length):
    if mode not in MODES:
        raise ValueError('unknown mode')
    windows = {}
    for event in config['events']:
        region, shape = event['region'], event['shape']
        strength = event['strength']
        timing = config['timings'][event['timing']]
        start, enter, hold, exit_frames = (timing[k] for k in ('start', 'enter', 'hold', 'exit'))
        delay = event['delay']
        if (shape not in PRESETS[region] or type(event['enabled']) is not bool
                or type(strength) not in (int, float) or not 0 <= strength <= 1
                or any(type(x) is not int or x < 0 for x in (start, enter, hold, exit_frames, delay))
                or not enter or not exit_frames or timing['curve'] not in ('linear', 'smooth')):
            raise ValueError(f'invalid cue: {event}')
        if (mode == 'base' or not event['enabled'] or not strength
                or (mode == 'accent' and shape != 'squeeze')
                or (mode != 'accent' and shape == 'squeeze')):
            continue
        if mode == 'staggered':
            start += delay
        end = start + enter + hold + exit_frames
        if end >= length:
            raise ValueError(f'cue exceeds clip: {event}')
        for frame in range(start + 1, end):
            active = windows.setdefault(frame, {})
            if region in active:
                raise ValueError(f'overlap at {frame}: {region}')
            t = min(1., (frame - start) / enter, (end - frame) / exit_frames)
            active[region] = (shape, strength * (smooth(t) if timing['curve'] == 'smooth' else t))
    return windows


def compose(poses, config, mode, words):
    windows = schedule(config, mode, len(poses))
    result = []
    for pose in poses:
        frame = pose['frame']
        w = pose['weights'].copy()
        events = {}
        for region, (shape, amount) in windows.get(frame, {}).items():
            keys = REGIONS[region]
            room = 1.
            if region == 'eyes' and shape != 'squeeze':
                # Keep B2 blink exactly, including unilateral closure. Only the
                # common open fraction is available to a bilateral morph.
                room = max(0., 1 - w['まばたき'] - max(w['ウィンク２'], w['ウィンク２右']))
                keys = keys - BLINK
            elif region == 'mouth':
                distance = min((max(word['start_frame'] - frame, frame - word['end_frame'])
                                for word in words), default=5)
                amount *= smooth(distance / 5) * smooth(1 - (w['あ'] + w['お']) / .15)
            events[region] = dict(shape=shape, effective=amount * room)
            if not amount or not room:
                continue
            target = PRESETS[region][shape]
            for key in keys | target.keys():
                w[key] = (1 - amount) * w.get(key, 0.) + amount * room * target.get(key, 0.)
        result.append(dict(pose, weights=w, events=events))
    return result
