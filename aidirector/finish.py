"""Actor-specific finishing pass. Never modify the frozen LDN arrays."""
from .temporal import BROWS, audio_level, smooth, stabilize_motion, rotation_axes
import numpy as np

SQUINT = ('eyeSquintLeft', 'eyeSquintRight')

# Jaw opening and lip rounding for the LDN viseme_v2 vocabulary.
TARGET = {
    "sil": (0, 0), "PP": (0, 0), "FF": (.04, 0), "TH": (.07, 0),
    "DD": (.07, 0), "KK": (.09, 0), "CH": (.065, .12), "SS": (.055, 0),
    "RR": (.08, .10), "AA": (.32, 0), "EE": (.19, 0), "II": (.13, 0),
    "OO": (.23, .40), "UU": (.13, .50), "XX": (.11, 0),
}


def finish_motion(raw, names, visemes, audio):
    if (not isinstance(visemes, list) or len(visemes) != len(raw)
            or any(not isinstance(v, str) or v not in TARGET for v in visemes)):
        raise ValueError('expected one known LDN viseme per frame')
    level = audio_level(audio, len(raw))
    jaw, rounding = np.array([TARGET[v] for v in visemes], dtype=float).T
    jaw *= .55 + .65 * np.sqrt(level)

    result = raw.astype(float, copy=True)
    result[:, 52:55] = 0  # The fixed torso cannot follow clip-relative translation.
    closed = np.array(visemes) == 'PP'
    for i, name in enumerate(names):
        value = result[:, i]
        if name.startswith(('mouthSmile', 'mouthDimple')):
            value *= .36
        elif name == 'jawOpen':
            value[:] = smooth(jaw) + np.minimum(.045, np.maximum(value, 0) * .16)
        elif name == 'mouthPucker':
            value[:] = smooth(rounding) + .12 * value
        elif name.startswith(('mouth', 'jaw')):
            value *= .30
        if name.startswith(('mouth', 'jaw')):
            value[closed] = 0
    return result


def expression_gain(motion, names, *, brow=1.0, squint=1.0):
    """Scale deviations from each channel's full-clip median after stabilization."""
    result = motion.astype(float, copy=True)
    channels = {}
    for group, gain in ((BROWS, brow), (SQUINT, squint)):
        if not np.isfinite(gain) or gain < 1:
            raise ValueError('expression gains must be finite and at least 1')
        if gain == 1:
            continue
        for name in group:
            values = result[:, names.index(name)]
            median = float(np.median(values))
            with np.errstate(over='raise', invalid='raise'):
                try:
                    scaled = median + gain * (values - median)
                except FloatingPointError as exc:
                    raise ValueError('expression gain overflow') from exc
            channels[name] = dict(median=median, below_zero=int((scaled < 0).sum()),
                                  above_one=int((scaled > 1).sum()))
            values[:] = np.clip(scaled, 0, 1)
    return result, dict(reference='clip_median', brow=brow, squint=squint, channels=channels)
