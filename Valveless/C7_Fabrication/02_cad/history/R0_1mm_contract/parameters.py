"""Read-only dimensional adapter from the frozen C7 master to CAD contracts."""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

FROZEN_MASTER_SHA256 = '5adbf2ca6ae907b9981a5b7ec6bb808f1223be3f0bb75e996c4f7e158dfb1447'


def load_master(path: Path | str, expected_sha: str | None = FROZEN_MASTER_SHA256) -> dict:
    raw = Path(path).read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    if expected_sha is not None and sha != expected_sha:
        raise ValueError(f'Master SHA256 mismatch: {sha} != {expected_sha}')
    data = json.loads(raw)
    if data['units']['geometry'] != 'mm':
        raise ValueError('Master geometry must be in mm')
    if not data['fabrication']['wall_convention'].startswith('NORMAL_TO_SHEET'):
        raise ValueError('This revision requires explicit normal wall thickness')
    if data['fabrication']['bend_parts'] != 1 or data['gaspath']['return_bend']['angle_deg'] != 180:
        raise ValueError('This generator implements the frozen single 180 degree return')
    if data['fabrication']['wall_nominal_mm'] <= 0:
        raise ValueError('Wall thickness must be positive')
    service = data['service_interface']
    if service['enabled'] and service['nominal_chamber_hole_diameter_mm'] != service['outer_diameter_mm']:
        raise ValueError('Service fit differs from the frozen zero-gap geometry')
    return data


def transform(origin: list[float]) -> list[list[float]]:
    return [[1, 0, 0, origin[0]], [0, 1, 0, origin[1]], [0, 0, 1, origin[2]], [0, 0, 0, 1]]


def frustum_volume(length: float, r0: float, r1: float) -> float:
    return math.pi * length * (r0 * r0 + r0 * r1 + r1 * r1) / 3


def part_specs(master: dict) -> list[dict]:
    """Return part-local analytic geometry; every physical dimension is from master."""
    wall = master['fabrication']['wall_nominal_mm']
    names = {p['id']: p['name'] for p in master['parts']}
    specs = []
    for name, g in master['gaspath'].items():
        if name == 'return_bend':
            radius = g['inner_diameter_mm'] / 2
            outer = radius + wall
            major = g['centerline_radius_mm']
            spec = {
                'part_id': g['part_id'], 'kind': 'torus_return',
                'origin_mm': [g['junction_x_mm'], g['center_y_mm'], g['center_z_mm']],
                'axis': [0, 0, 1], 'centerline_radius_mm': major,
                'angle_deg': g['angle_deg'], 'half_space_local': 'X<=0',
                'inner_radii_mm': [radius, radius], 'outer_radii_mm': [outer, outer],
                'normal_wall_mm': wall, 'radial_wall_mm': wall,
                'centerline_length_mm': math.radians(g['angle_deg']) * major,
                'analytic_base_volume_mm3': math.pi * (outer**2 - radius**2) * major * math.radians(g['angle_deg']),
                'analytic_local_bounds_mm': [[-major - outer, -major - outer, -outer], [0, major + outer, outer]],
                'process': master['fabrication']['bend_process'],
            }
        else:
            length = g['x1_mm'] - g['x0_mm']
            if 'inner_diameter_mm' in g:
                radii = [g['inner_diameter_mm'] / 2] * 2
                kind = 'cylinder'
            else:
                radii = [g['inner_diameter_x0_mm'] / 2, g['inner_diameter_x1_mm'] / 2]
                kind = 'cone'
            radial = wall * math.sqrt(1 + ((radii[1] - radii[0]) / length) ** 2)
            outer = [r + radial for r in radii]
            maximum = max(outer)
            spec = {
                'part_id': g['part_id'], 'kind': kind,
                'origin_mm': [g['x0_mm'], g['y_mm'], g['z_mm']], 'axis': [1, 0, 0],
                'length_mm': length, 'inner_radii_mm': radii, 'outer_radii_mm': outer,
                'normal_wall_mm': wall, 'radial_wall_mm': radial,
                'cone_half_angle_deg': math.degrees(math.atan2(radii[1] - radii[0], length)),
                'outer_rim_step_vs_cylinder_mm': radial - wall,
                'analytic_base_volume_mm3': frustum_volume(length, *outer) - frustum_volume(length, *radii),
                'analytic_local_bounds_mm': [[0, -maximum, -maximum], [length, maximum, maximum]],
            }
        spec.update({'name': names[spec['part_id']], 'quantity': 1,
                     'master_reference': f'gaspath.{name}', 'role': 'physical_full360',
                     'material_candidate': master['fabrication']['material_candidate']})
        spec['local_to_assembly_mm'] = transform(spec['origin_mm'])
        specs.append(spec)
    s = master['service_interface']
    if s['enabled']:
        r, ri = s['outer_diameter_mm'] / 2, s['inner_diameter_mm'] / 2
        length = s['end_z_mm'] - s['tip_z_mm']
        stub = {
            'part_id': s['stub_part_id'], 'name': names[s['stub_part_id']], 'quantity': 1,
            'kind': 'cylinder', 'axis': [0, 0, 1],
            'origin_mm': [s['axis_x_mm'], s['axis_y_mm'], s['tip_z_mm']],
            'length_mm': length, 'inner_radii_mm': [ri, ri], 'outer_radii_mm': [r, r],
            'normal_wall_mm': r - ri, 'radial_wall_mm': r - ri,
            'analytic_base_volume_mm3': math.pi * (r * r - ri * ri) * length,
            'analytic_local_bounds_mm': [[-r, -r, 0], [r, r, length]],
            'master_reference': 'service_interface', 'working_fuel_injector': s['working_fuel_injector'],
            'role': 'physical_cold_service_stub',
        }
        capr = s['cap_diameter_mm'] / 2
        capl = s['cap_z1_mm'] - s['cap_z0_mm']
        cap = {
            'part_id': s['cap_part_id'], 'name': names[s['cap_part_id']], 'quantity': 1,
            'kind': 'cylinder', 'solid_cap': True, 'axis': [0, 0, 1],
            'origin_mm': [s['axis_x_mm'], s['axis_y_mm'], s['cap_z0_mm']],
            'length_mm': capl, 'inner_radii_mm': [0, 0], 'outer_radii_mm': [capr, capr],
            'analytic_base_volume_mm3': math.pi * capr * capr * capl,
            'analytic_local_bounds_mm': [[-capr, -capr, 0], [capr, capr, capl]],
            'master_reference': 'service_interface', 'working_fuel_injector': False,
            'role': 'physical_cold_service_cap',
        }
        for part in [stub, cap]:
            part['material_candidate'] = master['fabrication']['material_candidate']
            part['local_to_assembly_mm'] = transform(part['origin_mm'])
            specs.append(part)
    if {s['part_id'] for s in specs} != set(names):
        raise ValueError('Master BOM and generated part IDs differ')
    return specs


def analytic_main_gas_volumes(master: dict) -> dict[str, float]:
    volumes = {}
    for name, g in master['gaspath'].items():
        if name == 'return_bend':
            volumes[name] = math.pi * (g['inner_diameter_mm'] / 2) ** 2 * g['centerline_radius_mm'] * math.radians(g['angle_deg'])
        else:
            radii = [g['inner_diameter_mm'] / 2] * 2 if 'inner_diameter_mm' in g else [g['inner_diameter_x0_mm'] / 2, g['inner_diameter_x1_mm'] / 2]
            volumes[name] = frustum_volume(g['x1_mm'] - g['x0_mm'], *radii)
    return volumes


def drawing_features(master: dict) -> dict:
    g, s = master['gaspath'], master['service_interface']
    chamber, bend = g['chamber'], g['return_bend']
    points = {}
    parts = {}
    for part in part_specs(master):
        pid, o = part['part_id'], part['origin_mm']
        parts[pid] = part
        points[f'{pid}_DATUM'] = o
        if part['kind'] == 'torus_return':
            points[f'{pid}_LOWER_TANGENT'] = [o[0], o[1] - part['centerline_radius_mm'], o[2]]
            points[f'{pid}_UPPER_TANGENT'] = [o[0], o[1] + part['centerline_radius_mm'], o[2]]
        else:
            points[f'{pid}_END'] = [o[j] + part['axis'][j] * part['length_mm'] for j in range(3)]
    joints = {}
    connections = [('W01', 'P003', 'P002', g['rear_transition']['x0_mm'], chamber['y_mm']),
                   ('W02', 'P002', 'P001', chamber['x0_mm'], chamber['y_mm']),
                   ('W03', 'P001', 'P005', chamber['x1_mm'], chamber['y_mm']),
                   ('W04', 'P005', 'P006', g['intake_straight']['x0_mm'], chamber['y_mm']),
                   ('W05', 'P003', 'P004', g['tail']['x0_mm'], g['tail']['y_mm'])]
    for jid, a, b, x, y in connections:
        joints[jid] = {'part_ids': [a, b], 'kind': 'nominal_butt_interface',
                       'center_mm': [x, y, chamber['z_mm']], 'plane_normal': [1, 0, 0],
                       'plane_equation': [1, 0, 0, -x], 'modeled_gap_mm': 0,
                       'production_root_gap_mm': master['fabrication']['weld_root_gap_mm'],
                       'status': 'finished_nominal_geometry_not_weld_procedure'}
    if s['enabled']:
        chamber_ro = chamber['inner_diameter_mm'] / 2 + master['fabrication']['wall_nominal_mm']
        joints['W06'] = {'part_ids': ['P001', s['stub_part_id']], 'kind': 'curved_service_socket_intersection',
                         'axis_point_mm': [s['axis_x_mm'], s['axis_y_mm'], chamber['z_mm'] + chamber_ro],
                         'axis_normal': [0, 0, 1], 'hole_diameter_mm': s['nominal_chamber_hole_diameter_mm'],
                         'surface_curve_definition': 'X=axisX+r*cos(phi);Y=axisY+r*sin(phi);Z=chamberZ+sqrt(Router^2-(Y-chamberY)^2)',
                         'not_planar_circle_in_developed_sheet': True,
                         'status': s['hole_and_joint_status']}
        joints['W07'] = {'part_ids': [s['stub_part_id'], s['cap_part_id']],
                         'kind': 'physical_cold_cap_contact_not_weld_release',
                         'center_mm': [s['axis_x_mm'], s['axis_y_mm'], s['cap_z0_mm']],
                         'plane_normal': [0, 0, 1], 'plane_equation': [0, 0, 1, -s['cap_z0_mm']],
                         'status': 'nominal_physical_seal_geometry_attachment_method_not_qualified'}
    mouths = {}
    for name, key, fid in [('inlet_mouth', 'intake_straight', 'F002'), ('tail_mouth', 'tail', 'F003')]:
        part = g[key]
        radius = part['inner_diameter_mm'] / 2
        mouths[name] = {'id': fid, 'center_mm': [part['x1_mm'], part['y_mm'], part['z_mm']],
                        'radius_mm': radius, 'diameter_mm': radius * 2, 'area_mm2': math.pi * radius**2,
                        'outward_normal': [1, 0, 0], 'role': 'computational_face_not_physical_metal'}
    return {
        'schema': 'c7_drawing_features_v1', 'revision': master['revision'], 'units': 'mm',
        'source': '01_parameters/master.json; dimensions are source or analytic derivatives',
        'datums': {'A': {'point_mm': [0, 0, chamber['z_mm']], 'normal': [0, 0, 1]},
                   'B': {'point_mm': [0, chamber['y_mm'], 0], 'normal': [0, 1, 0]},
                   'C': {'point_mm': [bend['junction_x_mm'], 0, 0], 'normal': [1, 0, 0]}},
        'views': {'top_XY': {'look': [0, 0, -1], 'right': [1, 0, 0], 'up': [0, 1, 0]},
                  'side_XZ': {'look': [0, 1, 0], 'right': [1, 0, 0], 'up': [0, 0, 1]},
                  'end_YZ': {'look': [-1, 0, 0], 'right': [0, 1, 0], 'up': [0, 0, 1]}},
        'parts': parts, 'points_mm': points, 'joints': joints, 'mouths': mouths,
        'analytic_main_gas_volumes_mm3': analytic_main_gas_volumes(master),
        'support': master['support'],
        'support_geometry_generated': False,
    }
