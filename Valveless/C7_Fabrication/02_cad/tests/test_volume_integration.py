"""Regression for R0 non-adaptive trimmed-cylinder volume integration."""
from pathlib import Path
import sys
import unittest

CAD = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CAD))


def test_adaptive_trimmed_volume_keeps_original_strict_absolute_gate():
    import geometry
    assert hasattr(geometry, 'solid_volume'), 'Explicit adaptive B-rep volume integration is missing'
    from test_geometry import model
    result = model()
    assert abs(geometry.solid_volume(result['fluid']) - result['analytic_fluid_volume_mm3']) < 1e-5
    assert result['volume_integration']['relative_integration_epsilon'] == 1e-12


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(unittest.FunctionTestCase(value) for name, value in sorted(globals().items()) if name.startswith('test_') and callable(value))
