"""Exact B-rep integration checks; run only on the root serial CAD queue."""
import importlib.util
import math
import sys
import unittest
from pathlib import Path

CAD = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CAD))
import parameters


def model():
    assert importlib.util.find_spec('geometry') is not None, 'Exact C7 geometry builder is missing'
    import geometry
    if not hasattr(model, 'value'):
        model.value = geometry.build_geometry(parameters.load_master(CAD.parent / '01_parameters/master.json'))
    return model.value


def test_eight_separate_valid_positive_solids():
    result = model()
    assert len(result['world']) == 8
    for pid, shape in result['world'].items():
        assert shape.isValid(), pid
        assert len(shape.Solids()) == 1, pid
        assert shape.Volume() > 0, pid


def test_exact_main_volume_matches_independent_analytic_total():
    shape = model()['main_bore']
    assert shape.isValid()
    assert len(shape.Solids()) == 1
    assert math.isclose(shape.Volume(), 8033902.919583098, rel_tol=1e-9)


def test_service_has_no_duplicate_metal_and_no_lower_wall_hole():
    import cadquery as cq
    result = model()
    chamber, stub = result['world']['P001'], result['world']['P007']
    assert chamber.intersect(stub).Volume() < 1e-5
    assert chamber.isInside(cq.Vector(245, -90, 143.5), 1e-7)
    assert not chamber.isInside(cq.Vector(245, -90, 256.5), 1e-7)
    assert stub.isInside(cq.Vector(247.5, -90, 255), 1e-7)


def test_fluid_is_single_domain_and_cap_is_physical():
    import cadquery as cq
    result = model()
    fluid = result['fluid']
    assert fluid.isValid()
    assert len(fluid.Solids()) == 1
    assert fluid.isInside(cq.Vector(245, -90, 279), 1e-7)
    assert not fluid.isInside(cq.Vector(247.5, -90, 255), 1e-7)
    assert not fluid.isInside(cq.Vector(245, -90, 280.5), 1e-7)
    assert result['world']['P008'].isInside(cq.Vector(245, -90, 280.5), 1e-7)
    assert abs(result['fluid_volume_mm3'] - result['analytic_fluid_volume_mm3']) < 1e-5


def test_separate_mouth_caps_are_faces_and_wall_is_open_shell():
    result = model()
    assert set(result['mouth_faces']) == {'F002', 'F003'}
    for pid, diameter in [('F002', 39), ('F003', 59)]:
        face = result['mouth_faces'][pid]
        assert not face.Solids()
        assert math.isclose(face.Area(), math.pi * (diameter / 2) ** 2, rel_tol=1e-10)
        assert face.normalAt().x > 0.999999
    assert result['wall_shell'].isValid()
    assert not result['wall_shell'].Solids()
    assert not result['wall_shell'].Closed()


def test_return_is_exact_half_torus_with_leftmost_x_four_point_five():
    result = model()
    bend = result['world']['P003']
    bounds = bend.BoundingBox()
    assert math.isclose(bounds.xmin, 4.5, abs_tol=1e-6)
    assert math.isclose(bounds.xmax, 125, abs_tol=1e-6)
    assert math.isclose(bounds.ymin, -120.5, abs_tol=1e-6)
    assert math.isclose(bounds.ymax, 120.5, abs_tol=1e-6)
    surfaces = {face.geomType() for face in bend.Faces()}
    assert surfaces == {'TORUS', 'PLANE'}


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(unittest.FunctionTestCase(value) for name, value in sorted(globals().items()) if name.startswith('test_') and callable(value))


if __name__ == '__main__':
    unittest.main()
