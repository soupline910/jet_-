"""Analytic all-points facet-bound contracts, independent of sampled gate."""
import importlib.util
import math
from pathlib import Path
import sys
import unittest

import numpy as np

CAD = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CAD))


def module():
    assert importlib.util.find_spec('verify_chord_bounds') is not None, 'Global analytic chord-bound validator is missing'
    import verify_chord_bounds
    return verify_chord_bounds


def test_minimal_cyclic_cover_unwraps_seam():
    m = module()
    angles = np.radians([[350, 0, 10], [-1, 1, 0]])
    result = m.angular_spans(angles)
    assert np.allclose(result, np.radians([20, 2]), atol=1e-14)


def test_cylinder_bound_covers_exact_midpoint_sag():
    m = module()
    angle, radius = 0.04, 57.5
    bound = float(m.conservative_bound('CYLINDER', radius, angle))
    chord_midpoint = np.array([radius * math.cos(angle / 2), 0, 1234])
    actual = radius - np.linalg.norm(chord_midpoint[:2])
    assert math.isclose(bound, actual, abs_tol=1e-14)


def test_torus_bound_covers_dense_barycentric_triangle():
    m = module()
    major, minor = 90, 31
    u, v = np.array([0, 0.02, 0.01]), np.array([0, 0, 0.03])
    points = np.column_stack(((major + minor * np.cos(v)) * np.cos(u),
                              (major + minor * np.cos(v)) * np.sin(u), minor * np.sin(v)))
    bound = float(m.conservative_bound('TORUS', minor, 0.02, 0.03, major))
    actual = []
    for a in range(31):
        for b in range(31 - a):
            q = points[0] * (a / 30) + points[1] * (b / 30) + points[2] * (1 - (a + b) / 30)
            actual.append(abs(math.hypot(math.hypot(q[0], q[1]) - major, q[2]) - minor))
    assert max(actual) <= bound
    assert 0 < bound < 0.025


def test_wide_angle_and_spindle_torus_are_rejected():
    m = module()
    with unittest.TestCase().assertRaisesRegex(ValueError, 'span'):
        m.conservative_bound('CYLINDER', 10, math.pi + 0.1)
    with unittest.TestCase().assertRaisesRegex(ValueError, 'major'):
        m.conservative_bound('TORUS', 31, 0.02, 0.02, 30)


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(unittest.FunctionTestCase(value) for name, value in sorted(globals().items()) if name.startswith('test_') and callable(value))
