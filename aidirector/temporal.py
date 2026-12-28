"""Actor-independent 30 FPS signals in LDN channel space."""
import wave
import numpy as np

BROWS = ('browDownLeft', 'browDownRight', 'browInnerUp', 'browOuterUpLeft', 'browOuterUpRight')


def audio_level(audio, frames):
    with wave.open(str(audio), 'rb') as wav:
        if wav.getnchannels() != 1 or wav.getsampwidth() != 2:
            raise ValueError('expected mono PCM16 timeline')
        rate = wav.getframerate()
        samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype='<i2').astype(float)
    if len(samples) < frames or abs(len(samples) - frames * rate / 30) >= rate / 30:
        raise ValueError('timeline length disagrees with motion')
    rms = np.array([np.mean(chunk**2)**.5 for chunk in np.array_split(samples, frames)])
    return np.minimum(1, rms / max(1, np.percentile(rms, 95)))


def smooth(x):
    return np.convolve(np.pad(x, 1, mode='edge'), [.2, .6, .2], mode='valid')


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
        brows = [names.index(name) for name in BROWS]
        result[:, brows] = _low_pass(result[:, brows], 2.1)
    axes = rotation_axes(result[:, 55:61])
    result[:, 55:61] = rotation_axes(_low_pass(axes, 3.5))
    return result
