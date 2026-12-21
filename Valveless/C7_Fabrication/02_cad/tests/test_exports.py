"""Saved-artifact and mesh arithmetic contracts, authored before exporters."""
import importlib.util
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

CAD = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CAD))
import parameters


def exporter():
    assert importlib.util.find_spec('export_cad') is not None, 'C7 exact exporter is missing'
    import export_cad
    return export_cad


def test_tetrahedron_mesh_metrics_and_reversed_orientation():
    e = exporter()
    vertices = [[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]]
    triangles = [[0, 2, 1], [0, 1, 3], [0, 3, 2], [1, 2, 3]]
    result = e.mesh_metrics(vertices, triangles)
    assert math.isclose(result['signed_volume_mm3'], 1 / 6, rel_tol=1e-12)
    assert result['boundary_edge_count'] == 0
    assert result['nonmanifold_edge_count'] == 0
    assert e.mesh_metrics(vertices, [list(reversed(t)) for t in triangles])['signed_volume_mm3'] < 0


def test_step_roundtrip_preserves_eight_part_bodies_and_boundary_roles():
    e = exporter()
    from test_geometry import model
    master = parameters.load_master(CAD.parent / '01_parameters/master.json')
    with tempfile.TemporaryDirectory() as tmp:
        result = e.export_exact(master, model(), Path(tmp), parameters.FROZEN_MASTER_SHA256)
        assert result['step_readback']['all_pass']
        assert result['step_readback']['named_assembly']['solid_count'] == 8
        assert len(result['catalog']['parts']) == 8
        assert result['catalog']['parts']['P007']['normal_wall_mm'] == 1.5
        assert result['catalog']['gas_domains']['F002']['role'] == 'computational_face_not_physical_metal'
        assert (Path(tmp) / 'STEP/C7_named_physical_assembly.step').is_file()
        saved = json.loads((Path(tmp) / 'part_catalog.json').read_text())
        assert saved['master_sha256'] == parameters.FROZEN_MASTER_SHA256
        assert math.isclose(saved['assembly']['nominal_mass_kg'], 5.3792347391469475, rel_tol=1e-9)


def test_absolute_tessellation_is_closed_and_below_chord_limit():
    e = exporter()
    from test_geometry import model
    shape = model()['local']['P003']
    result = e.tessellate_exact(shape, deflection_mm=0.008, angular_deflection_rad=0.035)
    assert result['metrics']['boundary_edge_count'] == 0
    assert result['metrics']['nonmanifold_edge_count'] == 0
    assert result['comparison']['maximum_sampled_surface_deviation_mm'] <= 0.025
    assert abs(result['metrics']['signed_volume_mm3'] / shape.Volume() - 1) < 0.002


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(unittest.FunctionTestCase(value) for name, value in sorted(globals().items()) if name.startswith('test_') and callable(value))


if __name__ == '__main__':
    unittest.main()
