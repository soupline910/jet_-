"""Public contract tests; exact CAD integration is queued separately."""
import copy
import hashlib
import importlib.util
import json
import math
import sys
from pathlib import Path

import tempfile
import unittest

CAD = Path(__file__).resolve().parents[1]
ROOT = CAD.parents[2]
MASTER = CAD.parent / '01_parameters/master.json'
sys.path.insert(0, str(CAD))


def module():
    assert importlib.util.find_spec('parameters') is not None, 'C7 parameter adapter is missing'
    import parameters
    return parameters


def test_frozen_master_hash_rejects_changed_geometry():
    p = module()
    data = p.load_master(MASTER, '8ca402aa73bad6076f3a043d9ae8d182d15407c93b94ac2c8b6397743f480146')
    assert data['revision'] == 'C7-VL-MC-S15-R1'
    altered = copy.deepcopy(data)
    altered['gaspath']['chamber']['inner_diameter_mm'] += 1
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'changed.json'
        path.write_text(json.dumps(altered))
        with unittest.TestCase().assertRaisesRegex(ValueError, 'SHA256'):
            p.load_master(path, hashlib.sha256(MASTER.read_bytes()).hexdigest())


def test_gaspath_part_specs_preserve_c5_nominal_sections():
    p = module()
    master = p.load_master(MASTER)
    specs = {x['part_id']: x for x in p.part_specs(master)}
    source = json.loads((ROOT / master['source']['parameters_path']).read_text())['geometry']['variants']['minimum_change']
    assert set(specs) == {f'P00{i}' for i in range(1, 9)}
    assert specs['P001']['inner_radii_mm'] == [source['chamber']['inner_radius_m'] * 1000] * 2
    assert specs['P001']['origin_mm'] == [170, -90, 200]
    assert specs['P001']['length_mm'] == 300
    assert specs['P002']['inner_radii_mm'] == [29.5, 56]
    assert specs['P004']['length_mm'] == 1275
    assert specs['P005']['inner_radii_mm'] == [56, 19.5]
    assert specs['P006']['length_mm'] == 180
    assert specs['P003']['origin_mm'] == [125, 0, 200]
    assert specs['P003']['centerline_radius_mm'] == 90
    assert specs['P003']['half_space_local'] == 'X<=0'


def test_cones_have_frozen_true_normal_wall_and_retained_rim_steps():
    p = module()
    specs = {x['part_id']: x for x in p.part_specs(p.load_master(MASTER))}
    for pid, length, dr in [('P002', 45, 26.5), ('P005', 70, -36.5)]:
        q = specs[pid]
        delta = q['outer_radii_mm'][0] - q['inner_radii_mm'][0]
        assert math.isclose(delta / math.sqrt(1 + (dr / length) ** 2), 1.5, abs_tol=1e-12)
        assert q['normal_wall_mm'] == 1.5
        assert math.isclose(q['radial_wall_mm'], delta, abs_tol=1e-12)
        assert delta > 1.5


def test_service_stub_absolute_positions_and_separate_physical_cap():
    p = module()
    specs = {x['part_id']: x for x in p.part_specs(p.load_master(MASTER))}
    stub, cap = specs['P007'], specs['P008']
    assert stub['origin_mm'] == [245, -90, 254]
    assert stub['axis'] == [0, 0, 1]
    assert stub['length_mm'] == 26
    assert stub['inner_radii_mm'] == [1.5, 1.5]
    assert cap['origin_mm'] == [245, -90, 280]
    assert cap['length_mm'] == 1
    assert cap['solid_cap'] is True
    assert stub['working_fuel_injector'] is False


def test_drawing_interfaces_and_analytic_main_gas_volume():
    p = module()
    master = p.load_master(MASTER)
    features = p.drawing_features(master)
    assert features['units'] == 'mm'
    assert features['mouths']['inlet_mouth']['center_mm'] == [720, -90, 200]
    assert features['mouths']['tail_mouth']['center_mm'] == [1400, 90, 200]
    assert features['joints']['W01']['part_ids'] == ['P003', 'P002']
    assert features['joints']['W02']['part_ids'] == ['P002', 'P001']
    assert all(m['outward_normal'] == [1, 0, 0] for m in features['mouths'].values())
    assert math.isclose(sum(p.analytic_main_gas_volumes(master).values()), 8033902.919583098, rel_tol=1e-13)


def test_incomplete_fixture_concept_is_not_generated_as_hardware():
    p = module()
    master = p.load_master(MASTER)
    assert len(p.part_specs(master)) == 8
    assert master['support']['mount_loads_N'] is None


def test_wall_parameter_changes_body_without_moving_internal_path_or_service():
    p = module()
    master = p.load_master(MASTER)
    gas_volume = sum(p.analytic_main_gas_volumes(master).values())
    for wall in [1, 1.5, 2]:
        scenario = copy.deepcopy(master)
        scenario['fabrication']['wall_nominal_mm'] = wall
        specs = {part['part_id']: part for part in p.part_specs(scenario)}
        assert specs['P001']['outer_radii_mm'] == [56 + wall] * 2
        assert specs['P003']['outer_radii_mm'] == [29.5 + wall] * 2
        assert math.isclose(specs['P002']['radial_wall_mm'], wall * math.sqrt(1 + (26.5 / 45) ** 2), rel_tol=1e-13)
        assert specs['P007']['normal_wall_mm'] == 1.5
        assert specs['P007']['origin_mm'] == [245, -90, 254]
        assert specs['P008']['origin_mm'] == [245, -90, 280]
        assert sum(p.analytic_main_gas_volumes(scenario).values()) == gas_volume


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(unittest.FunctionTestCase(value) for name, value in sorted(globals().items()) if name.startswith('test_') and callable(value))


if __name__ == '__main__':
    unittest.main()
