"""Read and validate the self-contained glTF 2.0 binary without third-party packages.

Usage: python3 validate_glb.py C3_local_fuel_clearance.glb manifest.json
The Blender export script additionally compares every oriented triangle to source.
"""

import itertools
import json
import math
from pathlib import Path
import struct
import sys


IDENTITY = [[float(i == j) for j in range(4)] for i in range(4)]
COMPONENTS = {5120: ('b', 1), 5121: ('B', 1), 5122: ('h', 2),
              5123: ('H', 2), 5125: ('I', 4), 5126: ('f', 4)}
WIDTHS = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4,
          'MAT2': 4, 'MAT3': 9, 'MAT4': 16}


def multiply(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(4))
             for j in range(4)] for i in range(4)]


def transform(matrix, point):
    return tuple(sum(matrix[i][j] * point[j] for j in range(3)) + matrix[i][3]
                 for i in range(3))


def node_matrix(node):
    if 'matrix' in node:
        return [[node['matrix'][j * 4 + i] for j in range(4)] for i in range(4)]
    x, y, z, w = node.get('rotation', [0, 0, 0, 1])
    sx, sy, sz = node.get('scale', [1, 1, 1])
    translation = node.get('translation', [0, 0, 0])
    matrix = [
        [(1 - 2 * (y*y + z*z)) * sx, 2 * (x*y - z*w) * sy, 2 * (x*z + y*w) * sz, translation[0]],
        [2 * (x*y + z*w) * sx, (1 - 2 * (x*x + z*z)) * sy, 2 * (y*z - x*w) * sz, translation[1]],
        [2 * (x*z - y*w) * sx, 2 * (y*z + x*w) * sy, (1 - 2 * (x*x + y*y)) * sz, translation[2]],
        [0, 0, 0, 1],
    ]
    return matrix


def bounds(points):
    points = list(points)
    assert points, 'Cannot bound an empty mesh set'
    low = [min(p[i] for p in points) for i in range(3)]
    high = [max(p[i] for p in points) for i in range(3)]
    return {'min': low, 'max': high, 'size': [high[i] - low[i] for i in range(3)]}


def close_bounds(a, b, tolerance=2e-7):
    return all(abs(x-y) <= tolerance for key in ('min', 'max', 'size')
               for x, y in zip(a[key], b[key]))


class GLB:
    def __init__(self, path):
        self.path = Path(path)
        raw = self.path.read_bytes()
        magic, version, declared = struct.unpack_from('<4sII', raw)
        assert magic == b'glTF' and version == 2, 'Not a glTF 2 GLB'
        assert declared == len(raw), 'Incorrect GLB byte length'
        chunks = []
        offset = 12
        while offset < len(raw):
            length, kind = struct.unpack_from('<II', raw, offset)
            assert length % 4 == 0, 'Unaligned GLB chunk'
            offset += 8
            assert offset + length <= len(raw), 'Truncated GLB chunk'
            chunks.append((kind, raw[offset:offset+length]))
            offset += length
        assert offset == len(raw) and len(chunks) == 2, 'Unexpected GLB chunks'
        assert chunks[0][0] == 0x4e4f534a and chunks[1][0] == 0x004e4942
        self.json = json.loads(chunks[0][1])
        self.binary = chunks[1][1]
        assert self.json['asset']['version'] == '2.0'
        assert len(self.json['buffers']) == 1 and 'uri' not in self.json['buffers'][0]
        assert self.json['buffers'][0]['byteLength'] <= len(self.binary)
        self.nodes = self.json.get('nodes', [])
        self.world = {}
        self.parents = {}
        self._accessors = {}
        for parent, node in enumerate(self.nodes):
            for child in node.get('children', []):
                assert child not in self.parents, 'Node has multiple parents'
                self.parents[child] = parent
        active = self.json['scenes'][self.json.get('scene', 0)]
        for index in active.get('nodes', []):
            self._walk(index, IDENTITY, set())
        assert len(self.world) == len(self.nodes), 'Unreachable scene node'

    def _walk(self, index, parent, seen):
        assert index not in seen, 'Cyclic scene tree'
        self.world[index] = multiply(parent, node_matrix(self.nodes[index]))
        for child in self.nodes[index].get('children', []):
            self._walk(child, self.world[index], seen | {index})

    def accessor(self, index):
        if index not in self._accessors:
            accessor = self.json['accessors'][index]
            assert 'sparse' not in accessor, 'Unexpected sparse accessor'
            view = self.json['bufferViews'][accessor['bufferView']]
            assert view.get('buffer', 0) == 0
            code, component_size = COMPONENTS[accessor['componentType']]
            width = WIDTHS[accessor['type']]
            item_size = component_size * width
            stride = view.get('byteStride', item_size)
            start = view.get('byteOffset', 0) + accessor.get('byteOffset', 0)
            end = start + max(0, accessor['count'] - 1) * stride + item_size
            assert end <= view.get('byteOffset', 0) + view['byteLength']
            assert end <= len(self.binary)
            values = [struct.unpack_from('<' + code * width, self.binary, start + i * stride)
                      for i in range(accessor['count'])]
            assert all(math.isfinite(v) for value in values for v in value)
            self._accessors[index] = values
        return self._accessors[index]

    def mesh_geometry(self, node_index):
        node = self.nodes[node_index]
        mesh = self.json['meshes'][node['mesh']]
        points, triangles = [], []
        for primitive in mesh['primitives']:
            assert primitive.get('mode', 4) == 4, 'Expected triangles'
            local_points = self.accessor(primitive['attributes']['POSITION'])
            world_points = [transform(self.world[node_index], p) for p in local_points]
            indices = ([i[0] for i in self.accessor(primitive['indices'])]
                       if 'indices' in primitive else list(range(len(local_points))))
            assert len(indices) % 3 == 0
            assert min(indices) >= 0 and max(indices) < len(world_points)
            points.extend(world_points)
            triangles.extend(tuple(world_points[indices[i+j]] for j in range(3))
                             for i in range(0, len(indices), 3))
        return points, triangles

    def geometry(self):
        return {node['name']: {'index': index, 'points': geometry[0], 'triangles': geometry[1]}
                for index, node in enumerate(self.nodes) if 'mesh' in node
                for geometry in [self.mesh_geometry(index)]}


def validate(path, manifest):
    glb = GLB(path)
    geometry = glb.geometry()
    expected = manifest['objects']
    scene_extras = glb.json['scenes'][glb.json.get('scene', 0)].get('extras', {})
    for key, value in manifest['source']['scene_custom_properties'].items():
        assert scene_extras.get(key) == value, 'Source scene custom property ' + key
    assert set(geometry) == {obj['name'] for obj in expected}, 'Mesh object names differ'
    assert len(geometry) == 61, 'Expected 49 physical plus 12 flow meshes'
    assert len(glb.json['meshes']) == 61, 'Unexpected glTF mesh count'
    assert not glb.json.get('cameras'), 'Camera was exported'
    assert not glb.json.get('extensions', {}).get('KHR_lights_punctual'), 'Light was exported'
    assert all(not node['name'].startswith('Common_comparison_') for node in glb.nodes)
    physical_points, flow_points = [], []
    triangle_count = 0
    for obj in expected:
        entry = geometry[obj['name']]
        node = glb.nodes[entry['index']]
        assert len(entry['triangles']) == obj['source_triangles'], obj['name'] + ': triangle count'
        assert close_bounds(bounds(entry['points']), obj['bounds_gltf_m']), obj['name'] + ': bounds'
        for key, value in obj['custom_properties'].items():
            assert node.get('extras', {}).get(key) == value, obj['name'] + ': custom property ' + key
        material_names = {glb.json['materials'][p['material']]['name']
                          for p in glb.json['meshes'][node['mesh']]['primitives']}
        assert material_names == set(obj['materials']), obj['name'] + ': material assignments'
        (physical_points if obj['role'] == 'physical' else flow_points).extend(entry['points'])
        triangle_count += len(entry['triangles'])
    physical_bounds = bounds(physical_points)
    assert close_bounds(physical_bounds, manifest['physical_bbox']['gltf_y_up_m'])
    assert set(material['name'] for material in glb.json['materials']) == set(manifest['materials'])
    for material in glb.json['materials']:
        expected_material = manifest['material_parameters'][material['name']]
        pbr = material.get('pbrMetallicRoughness', {})
        assert all(abs(a-b) < 1e-7 for a, b in zip(
            pbr.get('baseColorFactor', [1, 1, 1, 1]), expected_material['base_color']))
        assert abs(pbr.get('metallicFactor', 1) - expected_material['metallic']) < 1e-7
        assert abs(pbr.get('roughnessFactor', 1) - expected_material['roughness']) < 1e-7
        assert material.get('doubleSided', False) == expected_material['double_sided']
        for key, value in expected_material['custom_properties'].items():
            assert material.get('extras', {}).get(key) == value
    root = next(node for node in glb.nodes if node['name'] == 'C3_mm_to_m')
    assert root.get('scale') == [0.0010000000474974513] * 3
    return {
        'passed': True,
        'glb_version': 2,
        'glb_bytes': Path(path).stat().st_size,
        'scene_nodes': len(glb.nodes),
        'mesh_nodes': len(geometry),
        'mesh_definitions': len(glb.json['meshes']),
        'physical_meshes': 49,
        'flow_annotation_meshes': 12,
        'materials': len(glb.json['materials']),
        'triangles': triangle_count,
        'physical_bbox_gltf_m': physical_bounds,
        'flow_bbox_gltf_m': bounds(flow_points),
        'excluded_camera_lights_comparison_meshes': True,
        'source_custom_properties_and_material_assignments_preserved': True,
        'source_material_pbr_parameters_preserved': True,
    }, glb, geometry


if __name__ == '__main__':
    report, _, _ = validate(sys.argv[1], json.loads(Path(sys.argv[2]).read_text()))
    print(json.dumps(report, indent=2))
