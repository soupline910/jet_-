"""Export the exact corrected C3 model, preserving mesh topology and winding.

Run with Blender 4.3.2:
  blender --background --factory-startup --python export_blender.py -- \
    --source /path/to/C3_local_fuel_clearance.blend --output /path/to/export

No .blend is saved. Temporary mesh objects share unchanged original mesh data,
materials, and custom properties; only a temporary parent converts mm to m.
"""

import argparse
from collections import Counter, defaultdict
import hashlib
import itertools
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate_glb import bounds, validate


SOURCE_HASH = 'bdf6aa250309b77f3f68e3e2fbf6dc84f057f31976bced4c83e860defb4cb900'
SOURCE_DEFAULT = '/workspace/rocket-planer/Turbojet/C3_Simulation/01_geometry/corrected_variant/C3_local_fuel_clearance.blend'
UNIT_SCALE = 0.001
REPAIR_POINT_MM = [214.0, 0.0, 175.0]


def plain(value):
    if hasattr(value, 'to_dict'):
        return {key: plain(item) for key, item in value.to_dict().items()}
    if hasattr(value, 'to_list'):
        return [plain(item) for item in value.to_list()]
    if isinstance(value, dict):
        return {key: plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(item) for item in value]
    return value


def props(item):
    return {key: plain(item[key]) for key in item.keys() if key != '_RNA_UI'}


def mm_to_gltf(point):
    x, y, z = point
    return (x * UNIT_SCALE, z * UNIT_SCALE, -y * UNIT_SCALE if y else 0.0)


def oriented_triangle(triangle):
    """Canonical cyclic start preserves the source face winding."""
    return min(tuple(triangle[i:] + triangle[:i]) for i in range(3))


def compare_source_triangles(source_objects, geometry, tolerance=2e-7):
    """Match exported coordinates to source vertices, then compare all faces.

    glTF can duplicate vertices for split normals. Coordinate equivalence avoids
    treating those duplicates as changed geometry. Degenerate/coincident source
    vertices receive the same ID. No triangulation is altered by this check.
    """
    total = 0
    for source in source_objects:
        mesh = source.data
        mesh.calc_loop_triangles()
        source_points = [mm_to_gltf(source.matrix_world @ vertex.co) for vertex in mesh.vertices]
        buckets = defaultdict(list)
        unique = []

        def key(point):
            return tuple(math.floor(v / tolerance) for v in point)

        def nearest(point, insert=False):
            cell = key(point)
            best, best_distance = None, tolerance * tolerance
            for delta in itertools.product((-1, 0, 1), repeat=3):
                for candidate in buckets[tuple(cell[i] + delta[i] for i in range(3))]:
                    distance = sum((unique[candidate][i] - point[i]) ** 2 for i in range(3))
                    if distance <= best_distance:
                        best, best_distance = candidate, distance
            if best is None and insert:
                best = len(unique)
                unique.append(point)
                buckets[cell].append(best)
            assert best is not None, source.name + ': exported vertex not present in source'
            return best

        source_ids = [nearest(point, insert=True) for point in source_points]
        expected = Counter(oriented_triangle([source_ids[i] for i in tri.vertices])
                           for tri in mesh.loop_triangles)
        actual = Counter(oriented_triangle([nearest(point) for point in tri])
                         for tri in geometry[source.name]['triangles'])
        assert actual == expected, source.name + ': oriented triangle topology or winding differs'
        total += sum(expected.values())
    return total


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', default=SOURCE_DEFAULT)
    parser.add_argument('--output', default=str(Path(__file__).resolve().parent))
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    source_path = Path(args.source).resolve()
    out = Path(args.output).resolve()
    out.mkdir(parents=True, exist_ok=True)
    before = hashlib.sha256(source_path.read_bytes()).hexdigest()
    assert before == SOURCE_HASH, 'Source checksum differs from the authorized corrected model'
    bpy.ops.wm.open_mainfile(filepath=str(source_path), load_ui=False)
    source_scene = bpy.context.scene
    source_units = {
        'system': source_scene.unit_settings.system,
        'scale_length': source_scene.unit_settings.scale_length,
        'length_unit': source_scene.unit_settings.length_unit,
    }
    source_objects = sorted(source_scene.objects, key=lambda obj: obj.name)
    physical = [obj for obj in source_objects if obj.type == 'MESH'
                and not obj.get('excluded_from_engine_envelope', False)]
    flow = [obj for obj in source_objects if obj.type == 'MESH' and obj.get('flow_annotation', False)]
    comparison = [obj for obj in source_objects if obj.type == 'MESH'
                  and obj.get('excluded_from_engine_envelope', False)
                  and not obj.get('flow_annotation', False)]
    selected = sorted(physical + flow, key=lambda obj: obj.name)
    assert (len(physical), len(flow), len(comparison)) == (49, 12, 4)
    assert all(not obj.modifiers for obj in selected), 'Unexpected modifiers require explicit review'
    assert all(obj.parent is None for obj in selected), 'Unexpected source parenting'

    objects = []
    object_names = {obj: obj.name for obj in selected}
    source_matrices = {obj: obj.matrix_world.copy() for obj in selected}
    group_members = defaultdict(list)
    physical_points_mm = []
    material_names = set()
    for obj in selected:
        obj.data.calc_loop_triangles()
        group = obj.users_collection[0].name
        world_points = [tuple(obj.matrix_world @ vertex.co) for vertex in obj.data.vertices]
        role = 'flow_annotation' if obj.get('flow_annotation', False) else 'physical'
        if role == 'physical':
            physical_points_mm.extend(world_points)
        materials = [material.name for material in obj.data.materials if material]
        material_names.update(materials)
        objects.append({
            'name': obj.name,
            'source_mesh': obj.data.name,
            'group': group,
            'role': role,
            'source_vertices': len(obj.data.vertices),
            'source_polygons': len(obj.data.polygons),
            'source_triangles': len(obj.data.loop_triangles),
            'materials': materials,
            'custom_properties': props(obj),
            'bounds_gltf_m': bounds(mm_to_gltf(point) for point in world_points),
        })
        group_members[group].append(obj.name)

    expected_bbox_mm = bounds(physical_points_mm)
    assert expected_bbox_mm['min'] == [0.0, -90.0, 0.0]
    assert expected_bbox_mm['max'] == [650.0, 90.0, 198.0]
    material_parameters = {}
    for name in sorted(material_names):
        material = bpy.data.materials[name]
        principled = next(node for node in material.node_tree.nodes if node.type == 'BSDF_PRINCIPLED')
        material_parameters[name] = {
            'base_color': list(principled.inputs['Base Color'].default_value),
            'metallic': principled.inputs['Metallic'].default_value,
            'roughness': principled.inputs['Roughness'].default_value,
            'double_sided': not material.use_backface_culling,
            'custom_properties': props(material),
        }
    manifest = {
        'schema_version': 1,
        'source': {
            'path': str(source_path),
            'sha256_before': before,
            'blender_version': bpy.app.version_string,
            'scene_units': source_units,
            'scene_custom_properties': props(source_scene),
            'saved_or_modified_on_disk': False,
        },
        'file': 'C3_local_fuel_clearance.glb',
        'conversion': {
            'method': 'Temporary scene, unchanged mesh data/materials, root scale 0.001, scene units 1 metre, selected-object GLB export',
            'source_axes': 'Blender Z up, engine axis +X; numeric coordinates are millimetres',
            'target_axes': 'glTF Y up, engine axis +X; world coordinates are metres',
            'formula': '[X,Y,Z]_gltf_m = [x,z,-y]_blender_mm * 0.001',
            'root_node': 'C3_mm_to_m',
            'source_geometry_winding_and_cutaway_openings_preserved': True,
            'viewer_double_side_recommended': True,
            'symbolic_blades_with_inward_winding_preserved': 24,
        },
        'counts': {'physical_meshes': 49, 'flow_annotation_meshes': 12,
                   'exported_mesh_objects': 61, 'excluded_comparison_meshes': 4,
                   'excluded_cameras': sum(obj.type == 'CAMERA' for obj in source_objects),
                   'excluded_lights': sum(obj.type == 'LIGHT' for obj in source_objects)},
        'physical_bbox': {'blender_mm': expected_bbox_mm,
                          'gltf_y_up_m': bounds(mm_to_gltf(point) for point in physical_points_mm)},
        'repair_point': {
            'blender_mm': REPAIR_POINT_MM,
            'gltf_y_up_m': list(mm_to_gltf(REPAIR_POINT_MM)),
            'corrected_object': 'Radial_diffuser_return_path_outer',
            'fuel_object': 'Fuel_connected_manifold_branches_and_inlet',
        },
        'groups': {group: {'role': 'flow_annotation' if group.startswith('07_') else 'physical',
                           'count': len(members), 'objects': members}
                   for group, members in sorted(group_members.items())},
        'materials': sorted(material_names),
        'material_parameters': material_parameters,
        'excluded_comparison_objects': [obj.name for obj in comparison],
        'objects': objects,
    }

    # Create an independent scene. Data blocks are read-only shared references.
    # The original names are restored before exit; the .blend is never saved.
    temp_scene = bpy.data.scenes.new('C3_GLTF_EXPORT_TEMP')
    temp_scene.unit_settings.system = 'METRIC'
    temp_scene.unit_settings.scale_length = 1.0
    temp_scene.unit_settings.length_unit = 'METERS'
    for key, value in props(source_scene).items():
        temp_scene[key] = value
    root = bpy.data.objects.new('C3_mm_to_m', None)
    temp_scene.collection.objects.link(root)
    root.scale = (UNIT_SCALE,) * 3
    root['source_units'] = 'millimetres'
    root['world_units'] = 'metres'
    root['source_sha256'] = before
    groups = {}
    temporary_objects = [root]
    for group in sorted(group_members):
        empty = bpy.data.objects.new(group, None)
        temp_scene.collection.objects.link(empty)
        empty.parent = root
        empty['viewer_role'] = manifest['groups'][group]['role']
        groups[group] = empty
        temporary_objects.append(empty)
    for obj in selected:
        name = object_names[obj]
        obj.name = '__C3_SOURCE__' + name
        duplicate = obj.copy()
        duplicate.name = name
        duplicate.data = obj.data
        temp_scene.collection.objects.link(duplicate)
        duplicate.parent = groups[obj.users_collection[0].name]
        duplicate.matrix_parent_inverse = Matrix.Identity(4)
        duplicate.matrix_basis = source_matrices[obj]
        duplicate['source_collection'] = obj.users_collection[0].name
        duplicate['viewer_role'] = 'flow_annotation' if obj.get('flow_annotation', False) else 'physical'
        duplicate.hide_viewport = False
        duplicate.hide_render = False
        duplicate.hide_select = False
        temporary_objects.append(duplicate)

    bpy.context.window.scene = temp_scene
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action='DESELECT')
    for obj in temporary_objects:
        obj.hide_set(False)
        obj.select_set(True)
    bpy.context.view_layer.objects.active = root
    glb_path = out / manifest['file']
    result = bpy.ops.export_scene.gltf(
        filepath=str(glb_path), check_existing=False, export_format='GLB',
        use_selection=True, use_visible=False, use_renderable=False,
        use_active_scene=True, export_cameras=False, export_lights=False,
        export_extras=True, export_yup=True, export_apply=False,
        export_materials='EXPORT', export_normals=True, export_texcoords=True,
        export_animations=False, export_skins=False, export_morph=False,
        export_use_gltfpack=False, export_draco_mesh_compression_enable=False,
        export_hierarchy_full_collections=False, will_save_settings=False,
    )
    assert result == {'FINISHED'}, 'Blender GLB exporter did not finish'

    # Restore source object names after deleting the temporary duplicates.
    bpy.context.window.scene = source_scene
    for obj in reversed(temporary_objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.scenes.remove(temp_scene)
    for obj, name in object_names.items():
        obj.name = name
        assert obj.matrix_world == source_matrices[obj]

    report, glb, geometry = validate(glb_path, manifest)
    report['oriented_triangles_compared_to_source'] = compare_source_triangles(selected, geometry)
    report['all_source_vertices_triangles_and_winding_match_within_m'] = 2e-7
    after = hashlib.sha256(source_path.read_bytes()).hexdigest()
    assert after == before == SOURCE_HASH, 'Source file changed'
    manifest['source']['sha256_after'] = after
    manifest['source']['hash_unchanged'] = True
    manifest['glb_sha256'] = hashlib.sha256(glb_path.read_bytes()).hexdigest()
    manifest['validation'] = report
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (out / 'validation_report.json').write_text(json.dumps(report, indent=2) + '\n')
    print('C3_EXPORT_VERIFIED', json.dumps(report, sort_keys=True))
    print('SOURCE_SHA256_UNCHANGED', after)


if __name__ == '__main__':
    main()
