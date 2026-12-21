import importlib.util
import json
import math
from pathlib import Path
import struct
import sys
import tempfile
import unittest

CAD = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CAD))


def test_glb_world_transform_preserves_si_coordinates():
    assert importlib.util.find_spec('glb_reader') is not None, 'C7 GLB reader is missing'
    from glb_reader import GLB
    points = struct.pack('<9f', 0, 0, 0, 1, 0, 0, 0, 1, 0)
    indices = struct.pack('<3H', 0, 1, 2)
    binary = points + indices
    binary += b'\0' * ((-len(binary)) % 4)
    doc = {'asset': {'version': '2.0'}, 'buffers': [{'byteLength': len(binary)}],
           'bufferViews': [{'buffer': 0, 'byteOffset': 0, 'byteLength': len(points)},
                           {'buffer': 0, 'byteOffset': len(points), 'byteLength': len(indices)}],
           'accessors': [{'bufferView': 0, 'componentType': 5126, 'count': 3, 'type': 'VEC3'},
                         {'bufferView': 1, 'componentType': 5123, 'count': 3, 'type': 'SCALAR'}],
           'meshes': [{'primitives': [{'attributes': {'POSITION': 0}, 'indices': 1}]}],
           'nodes': [{'name': 'triangle', 'mesh': 0, 'translation': [1, 2, 3],
                      'rotation': [0, 0, math.sqrt(0.5), math.sqrt(0.5)]}],
           'scenes': [{'nodes': [0]}], 'scene': 0}
    encoded = json.dumps(doc).encode()
    encoded += b' ' * ((-len(encoded)) % 4)
    raw = struct.pack('<4sII', b'glTF', 2, 12 + 8 + len(encoded) + 8 + len(binary))
    raw += struct.pack('<II', len(encoded), 0x4E4F534A) + encoded
    raw += struct.pack('<II', len(binary), 0x004E4942) + binary
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'triangle.glb'
        path.write_bytes(raw)
        result = GLB(path).geometry()['triangle']['points']
        assert max(abs(a - b) for point, expected in zip(result, [(1, 2, 3), (1, 3, 3), (0, 2, 3)]) for a, b in zip(point, expected)) < 1e-12


def test_gltf_to_blender_y_up_is_rotation_without_scale():
    assert importlib.util.find_spec('verify_glb') is not None, 'C7 GLB verification module is missing'
    from verify_glb import gltf_to_blender
    assert gltf_to_blender((1, 3, -2)) == (1, 2, 3)


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(unittest.FunctionTestCase(value) for name, value in sorted(globals().items()) if name.startswith('test_') and callable(value))
