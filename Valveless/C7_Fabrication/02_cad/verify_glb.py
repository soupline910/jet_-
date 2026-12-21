"""Independently decode saved GLB and compare every oriented source triangle."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from glb_reader import GLB


def gltf_to_blender(point):
    return (point[0], -point[2], point[1])


def canonical(triangle):
    a, b, c = map(int, triangle)
    return min((a, b, c), (b, c, a), (c, a, b))


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_role(base, role, record, master_sha):
    payload_path, glb_path = base / record['payload'], base / record['glb']
    if sha256(payload_path) != record['sha256']:
        raise ValueError(f'{role}: payload SHA mismatch')
    payload = json.loads(payload_path.read_text())
    glb = GLB(glb_path)
    decoded = glb.geometry()
    expected = {row['name']: row for row in payload['meshes']}
    if set(decoded) != set(expected):
        raise ValueError(f'{role}: saved names {list(decoded)} differ from source {list(expected)}')
    rows = {}
    for name, geometry in decoded.items():
        source = expected[name]
        points = np.asarray(source['vertices_m'], dtype=float) + np.asarray(source['object_translation_m'])
        restored = np.asarray([gltf_to_blender(p) for tri in geometry['triangles'] for p in tri])
        distances, nearest = cKDTree(points).query(restored, k=1)
        maximum_mm = float(distances.max(initial=0) * 1000)
        actual_indices = nearest.reshape((-1, 3))
        source_counts = Counter(canonical(tri) for tri in source['triangles'])
        actual_counts = Counter(canonical(tri) for tri in actual_indices)
        triangles_unchanged = source_counts == actual_counts
        p = restored.reshape((-1, 3, 3))
        volume_mm3 = float(np.einsum('ij,ij->i', p[:, 0], np.cross(p[:, 1], p[:, 2])).sum() / 6 * 1e9)
        area_mm2 = float(np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1).sum() / 2 * 1e6)
        source_volume = source['source_mesh_volume_mm3']
        volume_difference = abs(volume_mm3 / source_volume - 1) if abs(source_volume) > 1e-5 else None
        area_difference = abs(area_mm2 / source['mesh_metrics']['area_mm2'] - 1)
        node = glb.nodes[geometry['index']]
        provenance = node.get('extras', {})
        provenance_pass = (provenance.get('part_id') == source['part_id']
                           and provenance.get('master_sha256') == master_sha)
        closed = role in ['physical_full360', 'presentation_cutaway', 'fluid_full360']
        passed = (maximum_mm <= 0.001 and triangles_unchanged and provenance_pass
                  and area_difference <= 0.002
                  and (not closed or (volume_difference is not None and volume_difference <= 0.002)))
        rows[name] = {'part_id': source['part_id'], 'triangle_count': len(actual_indices),
                      'maximum_source_to_saved_coordinate_difference_mm': maximum_mm,
                      'every_oriented_triangle_matches_source': triangles_unchanged,
                      'master_and_part_metadata_match': provenance_pass,
                      'saved_volume_mm3': volume_mm3, 'saved_area_mm2': area_mm2,
                      'source_mesh_volume_relative_difference': volume_difference,
                      'source_mesh_area_relative_difference': area_difference,
                      'saved_Z_up_bounds_mm': {'min': (restored.min(axis=0) * 1000).tolist(),
                                               'max': (restored.max(axis=0) * 1000).tolist()},
                      'pass': passed}
    return {'role': role, 'glb': str(glb_path.relative_to(base)), 'glb_sha256': sha256(glb_path),
            'coordinate_units': 'm', 'inverse_axis_transform': '[x,-z,y], no scaling',
            'independent_binary_decoder': True, 'mesh_count': len(rows), 'meshes': rows,
            'all_pass': all(row['pass'] for row in rows.values())}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--index', required=True, type=Path)
    args = parser.parse_args()
    base = args.index.resolve().parent
    index = json.loads(args.index.read_text())
    rows = {}
    for role, record in index['roles'].items():
        try:
            rows[role] = verify_role(base, role, record, index['master_sha256'])
        except Exception as exc:
            rows[role] = {'all_pass': False, 'error': repr(exc)}
    report = {'schema': 'c7_glb_readback_v1', 'master_sha256': index['master_sha256'], 'roles': rows,
              'all_pass': all(row['all_pass'] for row in rows.values())}
    (base / 'glb_readback.json').write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')
    if not report['all_pass']:
        raise SystemExit('GLB readback failed; inspect glb_readback.json')
    print('C7_GLB_READBACK_PASS', len(rows), flush=True)


if __name__ == '__main__':
    main()
