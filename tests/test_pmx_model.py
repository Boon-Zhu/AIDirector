import struct
import unittest

import numpy as np

from aidirector.pmx_model import parse, brow_change


def fixture(index):
    header = struct.pack('<4sf9B', b'PMX ', 2., 8, 1, 0, 1, 1, 1, 1, 1, 1)
    point = bytes(32) + bytes([0, 0]) + bytes(4)
    bone = bytes(20) + b'\xff' + bytes(18)
    morph = bytes(8) + struct.pack('<BBiB3f', 1, 1, 1, index, 0., 1., 0.)
    one = struct.pack('<i', 1)
    return header + bytes(16) + one + point + bytes(12) + one + bone + one + morph


class ModelTests(unittest.TestCase):
    def test_checked_indices_and_lengths(self):
        model = parse(fixture(0))
        self.assertEqual(model.deltas[''][1][0, 1], 1)
        for data in (fixture(1), fixture(0)[:-1], b''):
            with self.assertRaises(ValueError):
                parse(data)

    def test_brow_uses_distance_from_center_on_both_sides(self):
        points = np.array([[-2., 0, 0], [-1., 0, 0], [1., 0, 0], [2., 0, 0]])
        moved = points.copy()
        moved[:, 1] = [-1, 2, 3, 4]
        self.assertEqual(brow_change(points, moved, [0, 1])['inner'], 2)
        self.assertEqual(brow_change(points, moved, [2, 3])['outer'], 4)
        self.assertIsNone(brow_change(points, moved, []))
