import unittest
from types import SimpleNamespace

from aidirector.ldn import DirectionError, check_directions


class DirectionTests(unittest.TestCase):
    def check(self, layer, **entry):
        track = {"state": [], "event": []}
        track[layer].append(entry)
        vocab = SimpleNamespace(
            VOCABULARY={"families": {"eyelid": {}, "gaze": {"axes": ["pitch", "yaw"]},
                                     "head_rot": {"axes": ["x", "y", "z"]}}},
            entry_timeline=lambda e, v: {"gaze": "gaze.yaw", "head_rot": "head_rot.x",
                                         "eyelid": "eyelid"}[e["family"]],
            _entry_sign=lambda e, spec, axis: 1 if e["dir"] == "lowered" else -1)
        check_directions(track, vocab)

    def test_state(self):
        self.check("state", family="eyelid", dir="widened")
        for value in (0, -0.24):
            self.check("state", family="eyelid", dir="widened", value=value)
        self.check("state", family="eyelid", dir="lowered", value=0.24)
        self.check("event", family="eyelid", kind="blink", value=0.3)
        with self.assertRaises(DirectionError) as error:
            self.check("state", family="eyelid", dir="widened", value=0.24)
        self.assertEqual(error.exception.detail["expected_sign"], "-")

    def test_only_named_axis_controls_sign(self):
        for value in (-0.1, [0.8, -0.1], [-0.8, 0]):
            self.check("event", family="gaze", dir="image_left", value=value)
        with self.assertRaises(DirectionError):
            self.check("event", family="gaze", dir="image_left", value=[-0.9, 0.1])
        for layer in ("state", "event"):
            with self.assertRaises(DirectionError):
                self.check(layer, family="head_rot", dir="up", value=0.1)
