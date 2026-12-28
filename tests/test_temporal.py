import unittest

import numpy as np

from aidirector.temporal import rotation_axes, smooth


class TemporalTests(unittest.TestCase):
    def test_symmetric_impulse_and_fixed_endpoints(self):
        np.testing.assert_allclose(smooth([0., 0., 1., 0., 0.]), [0, .2, .6, .2, 0])
        np.testing.assert_allclose(smooth([1.]), [1.])

    def test_collinear_rotation_rejected(self):
        with self.assertRaisesRegex(ValueError, 'frame 0'):
            rotation_axes(np.array([[1., 0, 0, 2., 0, 0]]))
