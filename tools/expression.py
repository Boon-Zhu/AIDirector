"""Continuous PMX styling on v3 brows and B2 lids. All times are source frames."""
from tools.director_cues import smooth

# Recommended fraction, then actor-specific full-strength targets.
PRESETS = {
    'brows': {
        'level': (.85, {'上': .28, '困る': .17}),
        'worried': (.95, {'上': .40, '困る': 1., '恥ずかしい': .32}),
        'sharp': (.9, {'上': .6, '怒り': .56}),
    },
    'eyes': {
        'drooping': (.85, {'眼角下': 1., '悲しむ': .15}),
        'upswept': (.85, {'眼角上': 1., '怒り目': .12}),
        'half': (.85, {'じと目': .40, '眼角下': .18}),
    },
    'mouth': {
        'short': (.85, {'口横狭め': .61}),
        'short_downturned': (.85, {'口横狭め': .55, '口角下げ': .58}),
        'smile': (.85, {'口角上げ': .68, '口横広げ': .15}),
        'parted': (.85, {'あ': .115, '口横狭め': .43, '口角下げ': .18}),
    },
}
SPEECH_KEYS = {'あ', 'お', '口角上げ', '口角下げ'}


def resolve(style):
    result = {}
    for region, choice in style.items():
        if (region not in PRESETS or not isinstance(choice, dict)
                or choice.keys() - {'preset', 'strength'}
                or choice.get('preset') not in PRESETS[region]):
            raise ValueError(f'invalid director preset for {region}')
        default, target = PRESETS[region][choice['preset']]
        strength = choice.get('strength', default)
        if type(strength) not in (int, float) or not 0 <= strength <= 1:
            raise ValueError(f'invalid strength for {region}')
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


def shape_brows(w, target, strength):
    # The bilateral and unilateral keys act on the same vertices.
    # Reserve travel on both sides, even for an asymmetric input.
    for key, value in target.items():
        used = w.get(key, 0.) + max(w.get(key + side, 0.) for side in '左右')
        extra = min(value * strength, max(0., 1 - used))
        if extra:
            w[key] = w.get(key, 0.) + extra


def shape_eyes(w, target, strength):
    # The outer corner has little effect on centre aperture. Relieve the
    # upper lid earlier, especially when B2 already expresses a squint.
    blink = w['まばたき'] + max(w['ウィンク２'], w['ウィンク２右'])
    squint = max(w['ウィンク'], w['ウィンク右'])
    corner = smooth((.68 - blink - .55 * squint) / .36)
    lid = smooth((.50 - blink - 1.15 * squint - .6 * w['びっくり']) / .27)
    for key, value in target.items():
        amount = strength * value * (corner if key.startswith('眼角') else lid)
        if amount:
            w[key] = amount


def apply(poses, words, style):
    settings = resolve(style)
    for pose in poses:
        w = pose['weights'].copy()
        for region, (strength, target) in settings.items():
            if region == 'brows':
                shape_brows(w, target, strength)
            elif region == 'eyes':
                shape_eyes(w, target, strength)
            else:
                mix = silence(pose['frame'], words)
                if mix:
                    for key in SPEECH_KEYS | target.keys():
                        w[key] = (1 - mix) * w.get(key, 0.) + mix * strength * target.get(key, 0.)
        yield dict(pose, weights=w)
