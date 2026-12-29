"""Static mouth probes. The two dictionaries use actor-native weights, not a retargeter."""

PMX = "あ い う え お にやり ワ ん い１ い２ あ２ にやり２ にやり３ ω てへぺろ ぺろっ 口角上げ 口角下げ 口横広げ 口横狭め 舌広げ 下顎調整".split()
SINGLE = "jawForward jawLeft jawOpen jawRight mouthClose mouthFunnel mouthLeft mouthPucker mouthRight mouthRollLower mouthRollUpper mouthShrugLower mouthShrugUpper cheekPuff".split()
PAIRED = "mouthDimple mouthFrown mouthLowerDown mouthPress mouthSmile mouthStretch mouthUpperUp".split()


def _sweep(keys):
    poses = {"neutral": {}}
    for key in keys:
        for level in (.25, .5, 1):
            poses[f"{key} {level}"] = {key: level}
    return poses


def native(extra=False):
    poses = _sweep(PMX + (["口横狭め２"] if extra else []))
    for level in (.25, .5, 1):
        for label, weights in {
            "narrow down": {"口横狭め": .5, "口角下げ": level},
            "wide down": {"口横広げ": .5, "口角下げ": level},
            "narrow up": {"口横狭め": .5, "口角上げ": level},
            "wide up": {"口横広げ": .5, "口角上げ": level},
            "n down": {"ん": level, "口角下げ": .5},
            "n open": {"ん": level, "あ": .2},
            "open down": {"あ": .12, "口角下げ": level},
            "round down": {"お": .2, "口角下げ": level},
            "grin narrow": {"にやり": level, "口横狭め": .5},
            "omega down": {"ω": level, "口角下げ": .5},
            "jaw open": {"あ": .5, "下顎調整": level},
            "tongue wide": {"ぺろっ": .7, "舌広げ": level},
        }.items():
            poses[f"{label} {level}"] = weights
    return poses


def bilateral(**weights):
    return {name + side: value for name, value in weights.items()
            for side in (("Left", "Right") if name in PAIRED else ("",))}


def reference():
    poses = _sweep(SINGLE + [name + side for name in PAIRED for side in ("Left", "Right")])
    for level in (.25, .5, 1):
        for name in PAIRED:
            poses[f"{name} {level}"] = bilateral(**{name: level})
        for label, weights in {
            "narrow down": dict(mouthPucker=.5, mouthFrown=level),
            "wide down": dict(mouthStretch=.5, mouthFrown=level),
            "narrow up": dict(mouthPucker=.5, mouthSmile=level),
            "wide up": dict(mouthStretch=.5, mouthSmile=level),
            "press down": dict(mouthPress=level, mouthFrown=.5),
            "press open": dict(mouthPress=level, jawOpen=.2),
            "open down": dict(jawOpen=.12, mouthFrown=level),
            "round down": dict(mouthFunnel=.2, mouthFrown=level),
            "jaw close": dict(jawOpen=.5, mouthClose=level),
            "roll": dict(mouthRollLower=level, mouthRollUpper=level),
            "uneven": dict(mouthSmileLeft=level, mouthFrownRight=.5),
            "dimple press": dict(mouthDimple=level, mouthPress=.5),
        }.items():
            poses[f"{label} {level}"] = bilateral(**weights)
    return poses


def closure(default_actor):
    """Compare residual aperture at fixed jaw input, including overdrive."""
    poses = {"neutral": {}}
    for gap in (.05, .1, .2):
        if default_actor:
            for ratio in (0, .5, 1, 1.5):
                poses[f"gap {gap} close x{ratio}"] = dict(jawOpen=gap, mouthClose=gap*ratio)
        else:
            for value in (0, .25, .5, 1):
                poses[f"gap {gap} n {value}"] = {"あ": gap, "ん": value}
    return poses


def fit_morph(model, target, basis):
    """Return least-squares multiplier and largest absolute XYZ residual in PMX units."""
    import numpy as np

    def field(name):
        indices, offsets = model.deltas[name]
        result = np.zeros((len(model.points), 3))
        result[indices] = offsets
        return result

    x, y = field(target), field(basis)
    energy = (y*y).sum()
    if not energy:
        raise ValueError(f"Empty basis: {basis}")
    scale = (x*y).sum() / energy
    return float(scale), float(np.abs(x - scale*y).max())
