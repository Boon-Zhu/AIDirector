"""Actor-specific finishing pass. Never modify the frozen LDN arrays."""
import wave
import numpy as np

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
    with wave.open(str(audio), 'rb') as wav:
        if wav.getnchannels() != 1 or wav.getsampwidth() != 2:
            raise ValueError('expected mono PCM16 timeline')
        rate = wav.getframerate()
        samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype='<i2').astype(float)
    if len(samples) < len(raw) or abs(len(samples) - len(raw) * rate / 30) >= rate / 30:
        raise ValueError('timeline length disagrees with motion')
    rms = np.array([np.mean(chunk**2)**.5 for chunk in np.array_split(samples, len(raw))])
    level = np.minimum(1, rms / max(1, np.percentile(rms, 95)))
    jaw, rounding = np.array([TARGET[v] for v in visemes], dtype=float).T
    jaw *= .55 + .65 * np.sqrt(level)

    def smooth(x):
        return np.convolve(np.pad(x, 1, mode='edge'), [.2, .6, .2], mode='valid')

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


def _low_pass(values, sigma):
    """Symmetric Gaussian at 30 fps, extending the first and last poses."""
    radius = int(np.ceil(3 * sigma))
    kernel = np.exp(-.5 * (np.arange(-radius, radius + 1) / sigma)**2)
    padded = np.pad(values, ((radius, radius), (0, 0)), mode='edge')
    return np.stack([np.convolve(col, kernel / kernel.sum(), mode='valid')
                     for col in padded.T], axis=1)


def rotation_axes(axes):
    # Project the two 6D columns back onto an orthonormal camera basis.
    def unit(v):
        norm = np.linalg.norm(v, axis=1, keepdims=True)
        if np.any(norm < 1e-8):
            raise ValueError(f'degenerate head rotation at frame {np.flatnonzero(norm < 1e-8)[0]}')
        return v / norm

    x = unit(axes[:, :3])
    y = axes[:, 3:]
    return np.column_stack((x, unit(y - x * (x * y).sum(axis=1, keepdims=True))))


def stabilize_motion(motion, names, *, smooth_brows=False):
    """Smooth the current actor's gaze, lids and head without shifting cue times."""
    result = motion.astype(float, copy=True)
    result[:, 61:63] = _low_pass(result[:, 61:63], 1.6)
    for stem in ('eyeBlink', 'eyeLookDown', 'eyeLookUp', 'eyeLookIn', 'eyeLookOut',
                 'eyeSquint', 'eyeWide', 'cheekSquint'):
        pair = [names.index(stem + side) for side in ('Left', 'Right')]
        values = _low_pass(result[:, pair], .95 if stem == 'eyeBlink' else 1.5)
        if stem == 'eyeBlink':
            # Reduce one-sided flutter while retaining sustained asymmetry.
            values = .65 * values + .35 * values.mean(axis=1, keepdims=True)
        result[:, pair] = values
    if smooth_brows:
        # Filter each brow independently so intentional asymmetry survives.
        brows = [names.index(name) for name in (
            'browDownLeft', 'browDownRight', 'browInnerUp', 'browOuterUpLeft', 'browOuterUpRight')]
        result[:, brows] = _low_pass(result[:, brows], 2.1)
    axes = rotation_axes(result[:, 55:61])
    result[:, 55:61] = rotation_axes(_low_pass(axes, 3.5))
    return result
