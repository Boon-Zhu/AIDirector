"""Continuous PMX styling on v3 brows and B2 lids. All times are source frames."""
from tools.director_cues import smooth

# Values at 0.7 and 1.0. The second interval leaves room for emphasis
# even when an individual morph is near its limit at the reference pose.
PRESETS = {
    'brows': {
        'level': ({'上': .238, '困る': .1445}, {'上': .48, '困る': .24}),
        'worried': ({'上': .38, '困る': .95, '恥ずかしい': .304},
                    {'上': .65, '困る': 1., '恥ずかしい': .85}),
        'sharp': ({'上': .54, '怒り': .504}, {'上': .79, '怒り': .74}),
    },
    'eyes': {
        'drooping': ({'眼角下': .85, '悲しむ': .1275}, {'眼角下': 1., '悲しむ': .32}),
        'upswept': ({'眼角上': .85, '怒り目': .102}, {'眼角上': 1., '怒り目': .26}),
        'half': ({'じと目': .65, '眼角下': .12}, {'じと目': .79, '眼角下': .18}),
    },
    'mouth': {
        'short': ({'口横狭め': .5185}, {'口横狭め': .74}),
        'short_downturned': ({'口横狭め': .4, 'ん': .8}, {'口横狭め': .44, 'ん': 1.}),
        'smile': ({'口角上げ': .578, '口横広げ': .1275}, {'口角上げ': .85, '口横広げ': .22}),
        'parted': ({'あ': .09775, '口横狭め': .3655, '口角下げ': .153},
                   {'あ': .15, '口横狭め': .50, '口角下げ': .28}),
    },
}
SPEECH_KEYS = {'あ', 'お', '口角上げ', '口角下げ'}
DEFAULT = .7


def resolve(style):
    result = {}
    for region, choice in style.items():
        if (region not in PRESETS or not isinstance(choice, dict)
                or choice.keys() - {'preset', 'strength'}
                or choice.get('preset') not in PRESETS[region]):
            raise ValueError(f'invalid director preset for {region}')
        reference, maximum = PRESETS[region][choice['preset']]
        strength = choice.get('strength', DEFAULT)
        if type(strength) not in (int, float) or not 0 <= strength <= 1:
            raise ValueError(f'invalid strength for {region}')
        t = max(0., (strength - DEFAULT) / (1 - DEFAULT))
        target = {k: v * min(1., strength / DEFAULT) + (maximum[k] - v) * t
                  for k, v in reference.items()}
        result[region] = strength, target
    return result


def silence(frame, words):
    """Keep gaps under ten frames in speech mode. End frames are inclusive."""
    previous = None
    for word in words:
        start, end = word['start_frame'], word['end_frame']
        if frame < start:
            if previous is None:
                return smooth((start - frame) / 5)
            if start - previous - 1 < 10:
                return 0.
            return smooth(min(start - frame, frame - previous) / 5)
        if frame <= end:
            return 0.
        previous = end
    return 1. if previous is None else smooth((frame - previous) / 5)


def shape_brows(w, target):
    # The bilateral and unilateral keys act on the same vertices.
    # Reserve travel on both sides, even for an asymmetric input.
    for key, value in target.items():
        used = w.get(key, 0.) + max(w.get(key + side, 0.) for side in '左右')
        extra = min(value, max(0., 1 - used))
        if extra:
            w[key] = w.get(key, 0.) + extra


def shape_eyes(w, target, strength):
    # The outer corner has little effect on centre aperture. Relieve the
    # upper lid earlier, especially when B2 already expresses a squint.
    blink = w['まばたき'] + max(w['ウィンク２'], w['ウィンク２右'])
    squint = max(w['ウィンク'], w['ウィンク右'])
    corner = smooth((.68 - blink - .55 * squint) / .36)
    lid = smooth((.50 - blink - 1.15 * squint - .6 * w['びっくり']) / .27)
    if 'じと目' in target:
        # A flat upper lid needs room below the pupil. Redistribute only
        # the curved squint, leaving the actual bilateral/wink tracks alone.
        relax = lid * strength
        for key in ('ウィンク', 'ウィンク右', '下眼上'):
            w[key] *= 1 - .7 * relax
    for key, value in target.items():
        amount = value * (corner if key.startswith('眼角') else lid)
        if amount:
            w[key] = amount


def apply(poses, words, style):
    settings = resolve(style)
    for pose in poses:
        w = pose['weights'].copy()
        for region, (strength, target) in settings.items():
            if region == 'brows':
                shape_brows(w, target)
            elif region == 'eyes':
                shape_eyes(w, target, strength)
            else:
                mix = silence(pose['frame'], words)
                if mix:
                    for key in SPEECH_KEYS | target.keys():
                        w[key] = (1 - mix) * w.get(key, 0.) + mix * target.get(key, 0.)
        yield dict(pose, weights=w)
