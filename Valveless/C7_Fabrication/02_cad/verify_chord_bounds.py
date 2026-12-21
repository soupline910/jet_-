"""Conservative analytic facet/supporting-surface and socket-edge chord bounds.

Reads existing payloads without modifying them. This supplements the producer's
sampled deviations; it does not claim a full trimmed-face Hausdorff proof.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Surface

from export_cad import surface_deviations
from geometry import build_geometry
from parameters import load_master


def angular_spans(angles):
    ordered = np.sort(np.mod(np.asarray(angles), 2 * math.pi), axis=-1)
    gaps = np.diff(np.concatenate([ordered, ordered[..., :1] + 2 * math.pi], axis=-1), axis=-1)
    return 2 * math.pi - gaps.max(axis=-1)


def conservative_bound(kind, radius, u_span, v_span=0, major_radius=0, vertex_error=0):
    u_span, v_span = np.asarray(u_span), np.asarray(v_span)
    if np.any(u_span < -1e-12) or np.any(v_span < -1e-12) or np.any(u_span > math.pi + 1e-12) or np.any(v_span > math.pi + 1e-12):
        raise ValueError('Analytic chord bound requires angular span <= pi')
    if kind == 'PLANE':
        return np.asarray(vertex_error)
    if np.any(np.asarray(radius) <= 0):
        raise ValueError('Positive analytic radius is required')
    if kind in ['CYLINDER', 'CONE']:
        return np.asarray(radius) * (1 - np.cos(u_span / 2)) + vertex_error
    if kind == 'TORUS':
        if major_radius <= radius:
            raise ValueError('Torus major radius must exceed minor radius')
        return ((major_radius + radius) * (1 - np.cos(u_span / 2))
                + radius * (1 - np.cos(v_span / 2)) + vertex_error)
    raise ValueError(f'Unsupported analytic surface {kind}')


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def face_bounds(face, points):
    """Bound every barycentric point in each triangle, not only samples."""
    kind = face.geomType()
    errors = surface_deviations(face, points.reshape((-1, 3))).reshape((-1, 3)).max(axis=1)
    if errors.max(initial=0) > 1e-4:
        raise ValueError(f'{kind}: payload face association fails analytic vertex check, max {errors.max()}mm')
    if kind == 'PLANE':
        bounds = errors
        u = v = np.zeros(len(points))
        radius = 0
        major = None
    else:
        adaptor = BRepAdaptor_Surface(face.wrapped)
        geometry = {'CYLINDER': adaptor.Cylinder, 'CONE': adaptor.Cone, 'TORUS': adaptor.Torus}[kind]()
        position = geometry.Position()
        local = points - np.asarray(position.Location().Coord())
        x = local @ np.asarray(position.XDirection().Coord())
        y = local @ np.asarray(position.YDirection().Coord())
        z = local @ np.asarray(position.Direction().Coord())
        rho = np.hypot(x, y)
        u = angular_spans(np.arctan2(y, x))
        v = np.zeros(len(points))
        major = None
        if kind == 'CYLINDER':
            radius = geometry.Radius()
        elif kind == 'CONE':
            # Normal projection can alter radius by at most the vertex error.
            radius = rho.max(axis=1) + errors
        elif kind == 'TORUS':
            radius, major = geometry.MinorRadius(), geometry.MajorRadius()
            v = angular_spans(np.arctan2(z, rho - major))
        else:
            raise ValueError(f'Unsupported analytic surface {kind}')
        bounds = conservative_bound(kind, radius, u, v, major or 0, errors)
    return {
        'surface_type': kind, 'triangle_count': len(points),
        'maximum_vertex_to_supporting_surface_mm': float(errors.max(initial=0)),
        'maximum_circumferential_span_deg': float(np.degrees(u).max(initial=0)),
        'maximum_minor_span_deg': float(np.degrees(v).max(initial=0)),
        'maximum_radius_used_mm': float(np.asarray(radius).max(initial=0)),
        'major_radius_mm': major,
        'conservative_all_barycentric_surface_deviation_bound_mm': float(np.asarray(bounds).max(initial=0)),
        'formula': {'PLANE': 'max_vertex_plane_error',
                    'CYLINDER': 'r*(1-cos(delta_u/2))+vertex_error',
                    'CONE': 'max_projectable_vertex_radius*(1-cos(delta_u/2))+vertex_error',
                    'TORUS': '(R+r)*(1-cos(delta_u/2))+r*(1-cos(delta_v/2))+vertex_error'}[kind],
    }


def per_face_boundary_edges(triangles):
    edges = np.concatenate([triangles[:, [0, 1]], triangles[:, [1, 2]], triangles[:, [2, 0]]])
    edges.sort(axis=1)
    unique, counts = np.unique(edges, axis=0, return_counts=True)
    return unique[counts == 1]


def socket_edge_reports(master, vertices_world, boundary_edges, expected_radii):
    """Explicit 3D cylinder/cylinder intersection-curve chord bound."""
    service, chamber = master['service_interface'], master['gaspath']['chamber']
    a = service['outer_diameter_mm'] / 2
    axis_xy = np.array([service['axis_x_mm'], service['axis_y_mm']])
    reports = []
    for radius in expected_radii:
        chosen = set()
        endpoint_max = span_max = chord_max = 0.0
        total_span = 0.0
        zmin = math.sqrt(radius**2 - a**2)
        second_derivative = math.hypot(a, a*a/zmin + a**4/(4*zmin**3))
        for i, j in boundary_edges:
            points = vertices_world[[i, j]]
            angles = np.arctan2(points[:, 1] - axis_xy[1], points[:, 0] - axis_xy[0])
            ideal = np.column_stack((axis_xy[0] + a*np.cos(angles), axis_xy[1] + a*np.sin(angles),
                                     chamber['z_mm'] + np.sqrt(radius**2 - (a*np.sin(angles))**2)))
            error = float(np.linalg.norm(points - ideal, axis=1).max())
            if error > 1e-4:
                continue
            key = tuple(sorted((int(i), int(j))))
            if key in chosen:
                continue
            chosen.add(key)
            span = float(angular_spans(angles))
            if span > math.pi + 1e-12:
                raise ValueError('Socket boundary edge angular span exceeds pi')
            chord = second_derivative * span**2 / 8 + error
            endpoint_max, span_max, chord_max = max(endpoint_max, error), max(span_max, span), max(chord_max, chord)
            total_span += span
        adjacency = defaultdict(set)
        for i, j in chosen:
            adjacency[i].add(j)
            adjacency[j].add(i)
        visited = set()
        if adjacency:
            pending = [next(iter(adjacency))]
            while pending:
                current = pending.pop()
                if current not in visited:
                    visited.add(current)
                    pending.extend(adjacency[current] - visited)
        closed = (bool(chosen) and len(visited) == len(adjacency)
                  and all(len(neighbors) == 2 for neighbors in adjacency.values())
                  and abs(total_span - 2*math.pi) <= 1e-6)
        reports.append({'chamber_surface_radius_mm': radius, 'socket_radius_mm': a,
                        'actual_boundary_segment_count': len(chosen), 'single_closed_cycle': closed,
                        'sum_absolute_angular_spans_deg': math.degrees(total_span),
                        'maximum_actual_segment_span_deg': math.degrees(span_max),
                        'maximum_vertex_curve_error_mm': endpoint_max,
                        'curve_second_derivative_norm_bound_mm_per_rad2': second_derivative,
                        'conservative_boundary_chord_bound_mm': chord_max,
                        'formula': 'M*(delta_phi)^2/8+max_endpoint_curve_error',
                        'M_derivation': 'sqrt(a^2+(a^2/zmin+a^4/(4*zmin^3))^2), zmin=sqrt(Rc^2-a^2)'})
    return reports


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--index', required=True, type=Path)
    parser.add_argument('--gates', type=Path)
    args = parser.parse_args()
    base = args.index.resolve().parent
    index = json.loads(args.index.read_text())
    generation = json.loads((base / 'generation_manifest.json').read_text())
    for name in ['parameters.py', 'geometry.py', 'export_cad.py']:
        if sha256(base / name) != generation['generator_sources'][name]:
            raise ValueError(f'Executed generator source changed: {name}')
    master_path = base.parent / '01_parameters/master.json'
    master = load_master(master_path, index['master_sha256'])
    gate_path = args.gates or base.parent / '06_verification/predeclared_gates.json'
    gates = json.loads(gate_path.read_text())['limits']
    limit, export_budget = gates['mesh_chord_deviation_mm'], gates['mesh_export_coordinate_mm']
    sampled_path = base / 'exact_vs_faceted.json'
    sampled = json.loads(sampled_path.read_text())
    model = build_geometry(master)
    source_shapes = {'physical_full360': model['local'], 'presentation_cutaway': model['cutaway'],
                     'fluid_full360': {'F001': model['fluid']},
                     'fluid_boundary_roles': {'F001W': model['wall_shell'], **model['mouth_faces']}}
    results = {}
    chamber = master['gaspath']['chamber']
    inner = chamber['inner_diameter_mm'] / 2
    for role, shapes in source_shapes.items():
        record = index['roles'][role]
        payload_path = base / record['payload']
        if sha256(payload_path) != record['sha256']:
            raise ValueError(f'{role}: original payload SHA changed')
        payload = json.loads(payload_path.read_text())
        rows = {row['part_id']: row for row in payload['meshes']}
        results[role] = {}
        for pid, shape in shapes.items():
            row = rows[pid]
            vertices = np.asarray(row['vertices_m']) * 1000
            triangles = np.asarray(row['triangles'], dtype=np.int64)
            faces = shape.Faces()
            metadata = sampled['roles'][role][pid]['comparison']['faces']
            if len(faces) != len(metadata):
                raise ValueError(f'{role}/{pid}: face count differs from executed mesh record')
            face_reports, boundary_edges = [], []
            offset = 0
            for face_index, (face, previous) in enumerate(zip(faces, metadata)):
                if face.geomType() != previous['surface_type']:
                    raise ValueError(f'{role}/{pid}: face type/order differs at {face_index}')
                count = previous['triangles']
                subset = triangles[offset:offset+count]
                if len(subset) != count:
                    raise ValueError(f'{role}/{pid}: triangle/face range differs')
                item = face_bounds(face, vertices[subset])
                item['face_index'] = face_index
                face_reports.append(item)
                boundary_edges.extend(per_face_boundary_edges(subset).tolist())
                offset += count
            if offset != len(triangles):
                raise ValueError(f'{role}/{pid}: triangle count differs')
            surface_bound = max(report['conservative_all_barycentric_surface_deviation_bound_mm'] for report in face_reports)
            expected_radii = []
            if role == 'physical_full360' and pid == chamber['part_id']:
                expected_radii = [inner, inner + master['fabrication']['wall_nominal_mm']]
            elif role in ['fluid_full360', 'fluid_boundary_roles'] and pid in ['F001', 'F001W']:
                expected_radii = [inner]
            translation = np.asarray(row['object_translation_m']) * 1000
            sockets = socket_edge_reports(master, vertices + translation, boundary_edges, expected_radii)
            socket_bound = max((r['conservative_boundary_chord_bound_mm'] for r in sockets), default=0)
            bounded = max(surface_bound, socket_bound) + export_budget
            passed = bounded <= limit and all(r['single_closed_cycle'] for r in sockets)
            results[role][pid] = {'faces': face_reports, 'socket_boundaries': sockets,
                                  'maximum_supporting_surface_chord_bound_mm': surface_bound,
                                  'maximum_socket_boundary_chord_bound_mm': socket_bound,
                                  'export_coordinate_budget_mm': export_budget,
                                  'maximum_reported_chord_bound_including_export_budget_mm': bounded,
                                  'pass': passed}
            print('ANALYTIC_CHORD_BOUND', role, pid, bounded, passed, flush=True)
    report = {
        'schema': 'c7_analytic_mesh_chord_bounds_v1', 'master_sha256': index['master_sha256'],
        'generator_sources_verified_against_execution_manifest': True,
        'payloads_unchanged': True, 'gate_path': str(gate_path), 'gate_sha256': sha256(gate_path),
        'limit_mm': limit, 'axis_or_scale_fit_performed': False,
        'angular_cover': '2*pi minus largest cyclic gap among actual triangle vertex angles; spans above pi rejected',
        'metric_scope': 'All barycentric triangle points versus originating analytic supporting surface; explicit service-socket boundary-curve chord bound. Not a full finite trimmed-face Hausdorff proof.',
        'finite_trimmed_face_hausdorff': 'NOT_ASSESSED',
        'proof': 'Cylinder/cone: positive radius-weighted angular convex combination loses at most rmax*(1-cos(delta_u/2)). Torus: write A=sum wi*(R+r*cos(v_i)) and rho=|sum wi*(R+r*cos(v_i))*exp(i*u_i)|. Then 0<=A-rho<=(R+r)*sag(delta_u); minor vector norm deficit<=r*sag(delta_v); reverse triangle inequality bounds the sum. Add maximum actual vertex-surface residual. Socket curve: bounded second derivative gives chord error<=M*h^2/8.',
        'sampled_deviation_report_retained': str(sampled_path), 'roles': results,
        'all_pass': all(row['pass'] for parts in results.values() for row in parts.values()),
    }
    out = base / 'analytic_chord_bounds.json'
    out.write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')
    if not report['all_pass']:
        raise SystemExit('Analytic chord bound failed; retained report requires review')
    print('C7_ANALYTIC_CHORD_BOUNDS_PASS', flush=True)


if __name__ == '__main__':
    main()
