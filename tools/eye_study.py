"""Independent static eye probes for #28. No retargeting or time curves."""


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
