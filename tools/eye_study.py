"""B2 eyelid baseline (joint2), historical variants and static probes for #28."""


def eyelids(channels, variant="joint"):
    """Return a replacement eye layer. joint2 is shared by the three PMX actors."""
    if variant == "joint2":
        return _relieve_overlap(channels)
    blend = {"area": 0., "joint": .25, "lower": 1.}[variant]

    def pair(name):
        return [min(1., max(0., channels.get(name + side, 0.)))
                for side in ("Left", "Right")]

    left, right = blink = pair("eyeBlink")
    squint = pair("eyeSquint")
    # Both auxiliary PMX controls are bilateral. Keep them off a closed eye.
    wide = min(pair("eyeWide")) * (1 - max(blink))
    lift = min(1., 2 * min(squint)) * (1 - max(blink) - wide)
    weights = {"まばたき": min(blink), "ウィンク２": max(0., left - right),
               "ウィンク２右": max(0., right - left), "びっくり": wide,
               "下眼上": lift}
    for key, b, s in zip(("ウィンク", "ウィンク右"), blink, squint):
        # Half-strength and full-strength squint have different area loss.
        area = (.42 + .22 * s) * s - .08 * lift
        # Measured lower-edge travel per neutral aperture: 30/56 vs
        # 36/69 for the curved lid and 8/69 for the shared lower lid.
        lower = (30 / 56 * s - 8 / 69 * lift) / (36 / 69)
        room = 1 - b - wide
        # Fade the extra travel before strong squint turns into a blink.
        mix = blend * min(1., 3 * (1 - s), 2 * room) if variant == "joint" else blend
        weights[key] = max(0., min(room * (1 - .14 * lift),
                                   area + mix * (lower - area)))
    return weights


def _relieve_overlap(channels):
    """B2: reduce upper-lid travel when weak blink and squint overlap."""
    weights = eyelids(channels, "joint")
    shared = weights["まばたき"]
    residual = ("ウィンク２", "ウィンク２右")
    adjusted, relief = [], []
    for key, side in zip(residual, ("Left", "Right")):
        blink = shared + weights[key]
        squint = min(1., max(0., channels.get("eyeSquint" + side, 0.)))
        # Ease out between 0.2 and 0.5 so deliberate closures retain B's timing.
        t = min(1., max(0., (.5 - blink) / .3))
        amount = blink * (1 - blink) * squint * t * t * (3 - 2 * t)
        relief.append(amount)
        adjusted.append(blink - amount)
    weights["まばたき"] = min(adjusted)
    for key, value in zip(residual, adjusted):
        weights[key] = value - weights["まばたき"]
    # The lower-lid key is bilateral. Only restore travel lost on both sides.
    weights["下眼上"] = min(1., weights["下眼上"] + 2 * min(relief))
    return weights


def reference():
    poses = {"neutral": {}}
    for key in ("eyeBlink", "eyeSquint", "eyeWide", "cheekSquint",
                "eyeLookDown", "eyeLookUp", "eyeLookIn", "eyeLookOut"):
        for value in (.25, .5, .75, 1):
            poses[f"{key} {value}"] = {key + side: value for side in ("Left", "Right")}
    for left, right in ((1, 0), (0, 1), (.75, .25)):
        poses[f"blink {left}/{right}"] = dict(eyeBlinkLeft=left, eyeBlinkRight=right)
    for first, second in (("eyeBlink", "eyeSquint"), ("eyeSquint", "cheekSquint"),
                          ("eyeBlink", "eyeLookDown"), ("eyeWide", "eyeSquint"),
                          ("eyeSquint", "eyeLookDown")):
        for value in (.5, 1):
            poses[f"{first}+{second} {value}"] = {
                key + side: value for key in (first, second) for side in ("Left", "Right")
            }
    return poses


def native():
    poses = {"neutral": {}}
    for key in ("まばたき", "笑い", "なごみ", "びっくり", "じと目", "ジト目",
                "悲しむ", "怒り目", "眼角上", "眼角下", "下眼上", "睫下"):
        for value in (.25, .5, .75, 1):
            poses[f"{key} {value}"] = {key: value}
    for key in ("ウィンク２", "ウィンク", "なごみ"):
        for left, right in ((1, 0), (0, 1), (.75, .25), (1, 1)):
            poses[f"{key} {left}/{right}"] = {
                "なごみ左" if key == "なごみ" else key: left, key + "右": right
            }
    for first, second in (("まばたき", "笑い"), ("まばたき", "下眼上"),
                          ("笑い", "下眼上"), ("ジト目", "下眼上"),
                          ("じと目", "眼角上"), ("怒り目", "下眼上"),
                          ("びっくり", "下眼上"), ("ジト目", "睫下")):
        for value in (.5, 1):
            poses[f"{first}+{second} {value}"] = {first: value, second: value}
    return poses
