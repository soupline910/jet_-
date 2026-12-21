"""Exact STEP export/readback and absolute-tolerance tessellation."""
from __future__ import annotations

import hashlib
import itertools
import json
import math
from pathlib import Path

import cadquery as cq
import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRepTools import BRepTools
from OCP.Bnd import Bnd_Box
from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_Torus
from OCP.TopAbs import TopAbs_Orientation
from OCP.TopLoc import TopLoc_Location

from geometry import shape_properties, solid_volume
from parameters import analytic_main_gas_volumes, drawing_features, transform


def write_json(path: Path, data: dict, compact: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=None if compact else 2,
                               separators=(',', ':') if compact else None, allow_nan=False) + '\n')


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def exact_bounds(shape: cq.Shape) -> dict:
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape.wrapped, box, False, False)
    values = list(box.Get())
    return {'min_mm': values[:3], 'max_mm': values[3:],
            'size_mm': [values[i + 3] - values[i] for i in range(3)]}


def exact_properties(shape: cq.Shape) -> dict:
    result = shape_properties(shape)
    result['bounds'] = exact_bounds(shape)
    return result


def close_numeric(actual: float, expected: float, relative: float = 1e-6, absolute: float = 1e-5) -> bool:
    return abs(actual - expected) <= max(absolute, abs(expected) * relative)


def compare_properties(source: dict, saved: dict) -> dict:
    differences = {'volume_mm3': saved['volume_mm3'] - source['volume_mm3'],
                   'area_mm2': saved['area_mm2'] - source['area_mm2'],
                   'maximum_bound_coordinate_mm': max(abs(saved['bounds'][side][j] - source['bounds'][side][j])
                                                       for side in ['min_mm', 'max_mm'] for j in range(3))}
    passed = (saved['valid_brep'] and source['solid_count'] == saved['solid_count']
              and close_numeric(saved['volume_mm3'], source['volume_mm3'])
              and close_numeric(saved['area_mm2'], source['area_mm2'], absolute=1e-4)
              and differences['maximum_bound_coordinate_mm'] <= 1e-4)
    return {'source': source, 'saved': saved, 'differences': differences, 'pass': passed}


def export_exact(master: dict, model: dict, out: Path, master_sha: str) -> dict:
    stepdir = out / 'STEP'
    (stepdir / 'local').mkdir(parents=True, exist_ok=True)
    (stepdir / 'assembled_parts').mkdir(parents=True, exist_ok=True)
    density = master['fabrication']['material_density_kg_m3_at_20C']
    assembly = cq.Assembly(name=f"C7_{master['revision']}_PHYSICAL_NOMINAL")
    catalog_parts, readbacks = {}, {}
    all_expected = []
    for index, (pid, local) in enumerate(model['local'].items()):
        spec, world = model['specs'][pid], model['world'][pid]
        expected = spec['analytic_base_volume_mm3']
        if pid == master['gaspath']['chamber']['part_id']:
            expected -= model['service_analytic_corrections']['chamber_hole_removed_mm3']
        props = exact_properties(world)
        if not (props['valid_brep'] and props['solid_count'] == 1 and props['volume_mm3'] > 0):
            raise ValueError(f'{pid}: invalid physical part {props}')
        if not close_numeric(props['volume_mm3'], expected):
            raise ValueError(f'{pid}: volume {props["volume_mm3"]} differs from analytic {expected}')
        local_path = stepdir / 'local' / f'{pid}_{spec["name"]}.step'
        world_path = stepdir / 'assembled_parts' / f'{pid}_{spec["name"]}.step'
        cq.exporters.export(local, str(local_path))
        cq.exporters.export(world, str(world_path))
        color = [(0.59, 0.66, 0.71), (0.71, 0.56, 0.37), (0.37, 0.55, 0.65), (0.50, 0.62, 0.69)][index % 4]
        assembly.add(local, name=f'{pid}_{spec["name"]}', loc=cq.Location(cq.Vector(*spec['origin_mm'])), color=cq.Color(*color))
        row = dict(spec)
        row.update({'properties_local': exact_properties(local), 'properties_assembled': props,
                    'analytic_expected_volume_mm3': expected,
                    'analytic_volume_difference_mm3': props['volume_mm3'] - expected,
                    'nominal_mass_kg': props['volume_mm3'] * density * 1e-9,
                    'mass_status': 'nominal_CAD_volume_times_master_density; no stock/weld/bead/scale allowance',
                    'files': {'STEP_local': str(local_path.relative_to(out)),
                              'STEP_assembled': str(world_path.relative_to(out))}})
        catalog_parts[pid] = row
        all_expected.append((f'{pid}_local', local_path, exact_properties(local)))
        all_expected.append((f'{pid}_assembled', world_path, props))
        print('EXACT_PART', pid, round(props['volume_mm3'], 8), flush=True)
    assembly_path = stepdir / 'C7_named_physical_assembly.step'
    assembly.save(str(assembly_path))
    compound = cq.Compound.makeCompound(list(model['world'].values()))
    compound_path = stepdir / 'C7_physical_compound_unfused.step'
    cq.exporters.export(compound, str(compound_path))
    gas_domains = {}
    gas_shapes = [('F001', model['fluid'], 'closed_gas_volume', 'C7_F001_gas_volume_closed.step'),
                  ('F001W', model['wall_shell'], 'open_fluid_wall_shell_excluding_mouths', 'C7_F001W_fluid_wall_open_shell.step'),
                  ('F002', model['mouth_faces']['F002'], 'computational_face_not_physical_metal', 'C7_F002_inlet_mouth_cap_face.step'),
                  ('F003', model['mouth_faces']['F003'], 'computational_face_not_physical_metal', 'C7_F003_tail_mouth_cap_face.step')]
    for gid, shape, role, filename in gas_shapes:
        path = stepdir / filename
        cq.exporters.export(shape, str(path))
        props = exact_properties(shape)
        gas_domains[gid] = {'role': role, 'file': str(path.relative_to(out)), 'properties': props}
        all_expected.append((gid, path, props))
    for key, path, props in all_expected:
        saved = cq.importers.importStep(str(path)).val()
        readbacks[key] = compare_properties(props, exact_properties(saved))
        readbacks[key]['file'] = str(path.relative_to(out))
        readbacks[key]['sha256'] = sha256(path)
    saved_assembly = cq.importers.importStep(str(assembly_path)).val()
    named = compare_properties(exact_properties(compound), exact_properties(saved_assembly))
    named['solid_count'] = len(saved_assembly.Solids())
    named['file'] = str(assembly_path.relative_to(out))
    saved_compound = cq.importers.importStep(str(compound_path)).val()
    readbacks['unfused_compound'] = compare_properties(exact_properties(compound), exact_properties(saved_compound))
    overlap = []
    for a, b in itertools.combinations(model['world'], 2):
        common = abs(model['world'][a].intersect(model['world'][b]).Volume())
        if common > 1e-5:
            overlap.append({'part_ids': [a, b], 'intersection_volume_mm3': common})
    gas_overlap = {pid: abs(model['fluid'].intersect(shape).Volume()) for pid, shape in model['world'].items()}
    main_volume = sum(analytic_main_gas_volumes(master).values())
    analytic = {
        'main_gas_volume_expected_mm3': main_volume, 'main_gas_volume_brep_mm3': solid_volume(model['main_bore']),
        'complete_fluid_volume_expected_mm3': model['analytic_fluid_volume_mm3'],
        'complete_fluid_volume_brep_mm3': solid_volume(model['fluid']),
        'volume_integration': model['volume_integration'],
        'service_corrections': model['service_analytic_corrections'],
        'positive_part_intersections_above_1e-5_mm3': overlap,
        'fluid_metal_intersections_mm3': gas_overlap,
        'all_pass': (close_numeric(solid_volume(model['main_bore']), main_volume)
                     and close_numeric(solid_volume(model['fluid']), model['analytic_fluid_volume_mm3'])
                     and not overlap and max(gas_overlap.values()) < 1e-5),
    }
    step_readback = {'schema': 'c7_step_readback_v1', 'master_sha256': master_sha,
                     'files': readbacks, 'named_assembly': named,
                     'all_pass': named['pass'] and all(r['pass'] for r in readbacks.values())}
    catalog = {
        'schema': 'c7_exact_part_catalog_v1', 'revision': master['revision'], 'master_sha256': master_sha,
        'units': 'mm', 'coordinate': master['coordinate'], 'parts': catalog_parts,
        'assembly': {**exact_properties(compound), 'nominal_mass_kg': sum(p['nominal_mass_kg'] for p in catalog_parts.values()),
                     'unfused': True, 'expected_solid_count': len(catalog_parts),
                     'file': str(assembly_path.relative_to(out)), 'weld_beads_included': False},
        'gas_domains': gas_domains, 'analytic_validation': analytic,
        'material_status': master['fabrication']['material_status'],
        'support_geometry_generated': False, 'support_reason': 'Master contains interface concept only, no dimensioned/load-released fixture',
        'scope': 'Nominal geometry for fabrication review; no fabrication-process or working-hot-engine release',
    }
    features = drawing_features(master)
    features['master_sha256'] = master_sha
    features['geometry_generation_status'] = 'EXACT_BREP_AND_SAVED_STEP_VERIFIED' if step_readback['all_pass'] and analytic['all_pass'] else 'FAILED'
    for pid, row in features['parts'].items():
        row.update({'properties_assembled': catalog_parts[pid]['properties_assembled'],
                    'properties_local': catalog_parts[pid]['properties_local'],
                    'nominal_mass_kg': catalog_parts[pid]['nominal_mass_kg'],
                    'files': catalog_parts[pid]['files']})
    write_json(out / 'part_catalog.json', catalog)
    write_json(out / 'drawing_features.json', features)
    write_json(out / 'step_readback.json', step_readback)
    write_json(out / 'analytic_validation.json', analytic)
    if not step_readback['all_pass'] or not analytic['all_pass']:
        raise ValueError('Exact geometry/STEP readback failed; inspect retained validation reports')
    return {'catalog': catalog, 'step_readback': step_readback}


def mesh_metrics(vertices, triangles) -> dict:
    v, t = np.asarray(vertices, dtype=float), np.asarray(triangles, dtype=np.int64)
    p = v[t]
    cross = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    area = np.linalg.norm(cross, axis=1) / 2
    edges = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
    edges.sort(axis=1)
    _, counts = np.unique(edges, axis=0, return_counts=True)
    return {'vertex_count': len(v), 'triangle_count': len(t),
            'signed_volume_mm3': float(np.einsum('ij,ij->i', p[:, 0], np.cross(p[:, 1], p[:, 2])).sum() / 6),
            'area_mm2': float(area.sum()), 'zero_area_triangle_count': int((area <= 1e-12).sum()),
            'boundary_edge_count': int((counts == 1).sum()), 'nonmanifold_edge_count': int((counts > 2).sum()),
            'bounds': {'min_mm': v.min(axis=0).tolist(), 'max_mm': v.max(axis=0).tolist(),
                       'size_mm': np.ptp(v, axis=0).tolist()}}


def surface_deviations(face: cq.Face, points: np.ndarray) -> np.ndarray:
    surface = BRepAdaptor_Surface(face.wrapped)
    kind = surface.GetType()
    if kind == GeomAbs_Plane:
        q = surface.Plane()
        origin, axis = np.array(q.Location().Coord()), np.array(q.Axis().Direction().Coord())
        return np.abs((points - origin) @ axis)
    if kind == GeomAbs_Cylinder:
        q = surface.Cylinder()
        origin, axis = np.array(q.Location().Coord()), np.array(q.Axis().Direction().Coord())
        d = points - origin
        axial = d @ axis
        radial = np.linalg.norm(d - axial[:, None] * axis, axis=1)
        return np.abs(radial - q.Radius())
    if kind == GeomAbs_Cone:
        q = surface.Cone()
        origin, axis = np.array(q.Location().Coord()), np.array(q.Axis().Direction().Coord())
        d = points - origin
        axial = d @ axis
        radial = np.linalg.norm(d - axial[:, None] * axis, axis=1)
        return np.abs(radial - q.RefRadius() - axial * math.tan(q.SemiAngle())) * abs(math.cos(q.SemiAngle()))
    if kind == GeomAbs_Torus:
        q = surface.Torus()
        origin, axis = np.array(q.Location().Coord()), np.array(q.Axis().Direction().Coord())
        d = points - origin
        axial = d @ axis
        radial = np.linalg.norm(d - axial[:, None] * axis, axis=1)
        return np.abs(np.hypot(radial - q.MajorRadius(), axial) - q.MinorRadius())
    raise ValueError(f'Unsupported analytic surface for chord check: {face.geomType()}')


def tessellate_exact(shape: cq.Shape, deflection_mm: float = 0.008, angular_deflection_rad: float = 0.035) -> dict:
    # CQ Shape.mesh uses relative=True. Use OCCT absolute tolerance explicitly.
    BRepTools.Clean_s(shape.wrapped)
    mesher = BRepMesh_IncrementalMesh(shape.wrapped, deflection_mm, False, angular_deflection_rad, False)
    mesher.Perform()
    if not mesher.IsDone():
        raise ValueError('OCCT absolute tessellation did not finish')
    vertices, triangles, face_reports = [], [], []
    max_deviation, sample_count = 0.0, 0
    barycentric = [(a / 4, b / 4, 1 - (a + b) / 4) for a in range(5) for b in range(5 - a)]
    for face_index, face in enumerate(shape.Faces()):
        location = TopLoc_Location()
        mesh = BRep_Tool.Triangulation_s(face.wrapped, location)
        if mesh is None:
            raise ValueError(f'Face {face_index} has no triangulation')
        trsf = location.Transformation()
        v = np.array([mesh.Node(i).Transformed(trsf).Coord() for i in range(1, mesh.NbNodes() + 1)])
        t = np.array([[q.Value(1) - 1, q.Value(2) - 1, q.Value(3) - 1]
                      for q in [mesh.Triangle(i) for i in range(1, mesh.NbTriangles() + 1)]], dtype=np.int64)
        if face.wrapped.Orientation() == TopAbs_Orientation.TopAbs_REVERSED:
            t = t[:, [0, 2, 1]]
        p = v[t]
        face_max = 0.0
        for weights in barycentric:
            samples = p[:, 0] * weights[0] + p[:, 1] * weights[1] + p[:, 2] * weights[2]
            face_max = max(face_max, float(surface_deviations(face, samples).max(initial=0)))
            sample_count += len(samples)
        max_deviation = max(max_deviation, face_max)
        offset = len(vertices)
        vertices.extend(v.tolist())
        triangles.extend((t + offset).tolist())
        face_reports.append({'face_index': face_index, 'surface_type': face.geomType(),
                             'triangles': len(t), 'maximum_sampled_surface_deviation_mm': face_max})
    original = np.asarray(vertices)
    # Weld identical face boundary coordinates, keeping original (unrounded) points.
    _, first, inverse = np.unique(np.round(original, 7), axis=0, return_index=True, return_inverse=True)
    v, t = original[first], inverse[np.asarray(triangles, dtype=np.int64)]
    metrics = mesh_metrics(v, t)
    props = exact_properties(shape)
    volume_rel = abs(metrics['signed_volume_mm3'] / props['volume_mm3'] - 1) if props['solid_count'] else None
    area_rel = abs(metrics['area_mm2'] / props['area_mm2'] - 1)
    comparison = {
        'exact_volume_mm3': props['volume_mm3'], 'mesh_volume_relative_difference': volume_rel,
        'exact_area_mm2': props['area_mm2'], 'mesh_area_relative_difference': area_rel,
        'maximum_sampled_surface_deviation_mm': max_deviation, 'surface_sample_count': sample_count,
        'sampling': '15 barycentric locations per triangle, exact analytic supporting surface distance',
        'absolute_mesher_deflection_mm': deflection_mm, 'angular_deflection_rad': angular_deflection_rad,
        'mesher_relative': False, 'limits': {'chord_mm': 0.025, 'area_volume_relative': 0.002},
        'all_pass': (max_deviation <= 0.025 and area_rel <= 0.002
                     and (volume_rel is None or volume_rel <= 0.002)
                     and metrics['nonmanifold_edge_count'] == 0
                     and (not props['solid_count'] or metrics['boundary_edge_count'] == 0)),
        'faces': face_reports,
    }
    if not comparison['all_pass']:
        raise ValueError(f'Mesh comparison failed: {json.dumps(comparison)}; metrics={metrics}')
    return {'vertices_mm': v.tolist(), 'triangles': t.tolist(), 'metrics': metrics, 'comparison': comparison}


def export_visual(master: dict, model: dict, out: Path, master_sha: str) -> dict:
    payload_dir = out / 'payloads'
    comparisons, payload_index = {}, {}
    role_shapes = {'physical_full360': model['local'], 'presentation_cutaway': model['cutaway'],
                   'fluid_full360': {'F001': model['fluid']},
                   'fluid_boundary_roles': {'F001W': model['wall_shell'], **model['mouth_faces']}}
    for role, shapes in role_shapes.items():
        rows = []
        comparisons[role] = {}
        for pid, shape in shapes.items():
            mesh = tessellate_exact(shape)
            origin = model['specs'][pid]['origin_mm'] if role == 'physical_full360' else [0, 0, 0]
            row = {'part_id': pid, 'name': f'{pid}_{model["specs"][pid]["name"]}' if pid in model['specs'] else pid,
                   'vertices_m': (np.asarray(mesh['vertices_mm']) * 0.001).tolist(),
                   'triangles': mesh['triangles'], 'object_translation_m': [v * 0.001 for v in origin],
                   'local_to_assembly_mm': transform(origin),
                   'mesh_coordinate_frame': 'part_local' if role == 'physical_full360' else 'assembly_global',
                   'source_part_local_to_assembly_mm': model['specs'][pid]['local_to_assembly_mm'] if pid in model['specs'] else transform([0, 0, 0]),
                   'role': role, 'master_sha256': master_sha,
                   'source_exact_volume_mm3': mesh['comparison']['exact_volume_mm3'],
                   'source_mesh_volume_mm3': mesh['metrics']['signed_volume_mm3'],
                   'mesh_metrics': mesh['metrics']}
            if pid in model['specs']:
                row['physical_feature_role'] = model['specs'][pid]['role']
            if pid in ['F002', 'F003']:
                row['physical_metal'] = False
            rows.append(row)
            comparisons[role][pid] = {'metrics': mesh['metrics'], 'comparison': mesh['comparison']}
            print('MESH_PART', role, pid, mesh['metrics']['triangle_count'], mesh['comparison']['maximum_sampled_surface_deviation_mm'], flush=True)
        payload = {'schema': 'c7_blender_mesh_payload_v1', 'revision': master['revision'],
                   'master_sha256': master_sha, 'role': role, 'coordinate_units': 'm',
                   'STEP_to_mesh_scale': 0.001, 'Blender_scale_length': 1,
                   'Blender_display_unit': 'MILLIMETERS', 'GLB_axis_conversion': 'Blender Z-up to glTF Y-up; invert on readback',
                   'scope': 'Nominal CAD for fabrication review; no hot operation or process release',
                   'mouths': drawing_features(master)['mouths'], 'meshes': rows}
        path = payload_dir / f'C7_{role}.mesh.json'
        write_json(path, payload, compact=True)
        payload_index[role] = {'payload': str(path.relative_to(out)), 'sha256': sha256(path),
                               'mesh_count': len(rows), 'blend': f'BLEND/C7_{role}.blend',
                               'glb': f'GLB/C7_{role}.glb'}
    index = {'schema': 'c7_visual_export_index_v1', 'master_sha256': master_sha,
             'roles': payload_index, 'physical_assembly_is_full360': True,
             'presentation_cutaway_is_separate': True, 'fluid_wall_and_caps_are_separate_role': True}
    write_json(out / 'visual_export_manifest.json', index)
    write_json(out / 'exact_vs_faceted.json', {'master_sha256': master_sha, 'roles': comparisons,
                                               'all_pass': all(r['comparison']['all_pass'] for parts in comparisons.values() for r in parts.values())})
    return index
