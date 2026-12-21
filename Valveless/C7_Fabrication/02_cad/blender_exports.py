"""Build and freshly reopen C7 Blender exports from verified SI payloads.

Run with Blender --background --python ... -- --index ... --mode build|reopen.
No CAD kernel is imported by this Blender script.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')


def world_points(obj):
    return [obj.matrix_world @ vertex.co for vertex in obj.data.vertices]


def object_metrics(obj):
    obj.data.calc_loop_triangles()
    points = world_points(obj)
    signed = []
    areas = []
    edges = Counter()
    for triangle in obj.data.loop_triangles:
        a, b, c = triangle.vertices
        p, q, r = points[a], points[b], points[c]
        signed.append(p.dot(q.cross(r)) / 6)
        areas.append((q - p).cross(r - p).length / 2)
        for i, j in [(a, b), (b, c), (c, a)]:
            edges[tuple(sorted((i, j)))] += 1
    lo = [min(point[j] for point in points) for j in range(3)]
    hi = [max(point[j] for point in points) for j in range(3)]
    return {'vertex_count': len(points), 'triangle_count': len(obj.data.loop_triangles),
            'signed_volume_m3': math.fsum(signed), 'area_m2': math.fsum(areas),
            'boundary_edge_count': sum(count == 1 for count in edges.values()),
            'nonmanifold_edge_count': sum(count > 2 for count in edges.values()),
            'bounds_m': {'min': lo, 'max': hi, 'size': [hi[j] - lo[j] for j in range(3)]}}


def materials():
    colors = {'body': (0.49, 0.55, 0.59, 1), 'stub': (0.58, 0.43, 0.22, 1),
              'cap': (0.11, 0.45, 0.30, 1), 'fluid': (0.08, 0.48, 0.66, 1),
              'boundary': (0.14, 0.55, 0.65, 1), 'computational_cap': (0.90, 0.41, 0.10, 1)}
    result = {}
    for key, color in colors.items():
        mat = bpy.data.materials.new(key)
        mat.diffuse_color = color
        mat.use_nodes = True
        node = mat.node_tree.nodes.get('Principled BSDF')
        node.inputs['Base Color'].default_value = color
        node.inputs['Metallic'].default_value = 0.75 if key in ['body', 'stub', 'cap'] else 0.1
        node.inputs['Roughness'].default_value = 0.3
        result[key] = mat
    return result


def setup_view(objects):
    points = [point for obj in objects for point in world_points(obj)]
    lo = Vector([min(point[j] for point in points) for j in range(3)])
    hi = Vector([max(point[j] for point in points) for j in range(3)])
    center = (lo + hi) / 2
    length = max(hi - lo)
    bpy.ops.object.camera_add(location=center + Vector((0.45, -1.1, 0.75)) * length)
    cam = bpy.context.object
    cam.name = 'CAMERA_NOMINAL_GEOMETRY'
    cam.rotation_euler = (center - cam.location).to_track_quat('-Z', 'Y').to_euler()
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = length * 1.10
    cam.data.clip_start = 0.001
    cam.data.clip_end = length * 20
    bpy.context.scene.camera = cam
    for name, offset, energy in [('KEY', (0.3, -0.5, 0.9), 550), ('FILL', (-0.5, 0.8, 0.45), 350)]:
        bpy.ops.object.light_add(type='AREA', location=center + Vector(offset) * length)
        light = bpy.context.object
        light.name = name
        light.rotation_euler = (center - light.location).to_track_quat('-Z', 'Y').to_euler()
        light.data.energy = energy
        light.data.shape = 'DISK'
        light.data.size = length * 0.7
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                area.spaces.active.region_3d.view_location = center
                area.spaces.active.region_3d.view_distance = length * 1.3
                area.spaces.active.clip_start = 0.001
                area.spaces.active.clip_end = length * 20


def build_role(base, role, record, index_sha):
    payload_path = base / record['payload']
    if sha256(payload_path) != record['sha256']:
        raise ValueError(f'Payload SHA mismatch: {role}')
    payload = json.loads(payload_path.read_text())
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1
    scene.unit_settings.length_unit = 'MILLIMETERS'
    scene['master_sha256'] = payload['master_sha256']
    scene['revision'] = payload['revision']
    scene['model_role'] = role
    scene['coordinate_units'] = 'm'
    scene['STEP_to_mesh_scale'] = 0.001
    scene['payload_sha256'] = record['sha256']
    scene['export_index_sha256'] = index_sha
    scene['scope'] = payload['scope']
    scene['working_fuel_injector'] = False
    scene['mouth_boundary_roles_json'] = json.dumps(payload['mouths'])
    collection = bpy.data.collections.new(role)
    scene.collection.children.link(collection)
    mats = materials()
    objects = []
    for row in payload['meshes']:
        mesh = bpy.data.meshes.new(row['name'] + '_mesh')
        mesh.from_pydata(row['vertices_m'], [], row['triangles'])
        mesh.update()
        obj = bpy.data.objects.new(row['name'], mesh)
        collection.objects.link(obj)
        obj.location = row['object_translation_m']
        obj['part_id'] = row['part_id']
        obj['model_role'] = role
        obj['coordinate_units'] = 'm'
        obj['master_sha256'] = payload['master_sha256']
        obj['source_exact_volume_mm3'] = row['source_exact_volume_mm3']
        obj['source_mesh_volume_mm3'] = row['source_mesh_volume_mm3']
        obj['local_to_assembly_mm_json'] = json.dumps(row['local_to_assembly_mm'])
        obj['source_part_local_to_assembly_mm_json'] = json.dumps(row['source_part_local_to_assembly_mm'])
        obj['mesh_coordinate_frame'] = row['mesh_coordinate_frame']
        obj['working_fuel_injector'] = False
        obj['physical_metal'] = role in ['physical_full360', 'presentation_cutaway']
        if row['part_id'] in ['F002', 'F003']:
            key = 'computational_cap'
        elif role == 'fluid_boundary_roles':
            key = 'boundary'
        elif role == 'fluid_full360':
            key = 'fluid'
        elif row['part_id'] == 'P007':
            key = 'stub'
        elif row['part_id'] == 'P008':
            key = 'cap'
        else:
            key = 'body'
        mesh.materials.append(mats[key])
        # Flat triangles keep the exported geometry visible without smoothing fiction.
        for face in mesh.polygons:
            face.use_smooth = False
        objects.append(obj)
    bpy.context.view_layer.update()
    setup_view(objects)
    scene.render.engine = 'BLENDER_EEVEE_NEXT'
    scene.render.resolution_x = 1800
    scene.render.resolution_y = 1000
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.world = bpy.data.worlds.new('C7_neutral_world')
    scene.world.use_nodes = True
    scene.world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.82, 0.86, 0.89, 1)
    scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.65
    scene.view_settings.view_transform = 'Standard'
    bpy.ops.object.select_all(action='DESELECT')
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    blend, glb = base / record['blend'], base / record['glb']
    blend.parent.mkdir(parents=True, exist_ok=True)
    glb.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    bpy.ops.export_scene.gltf(filepath=str(glb), check_existing=False, export_format='GLB',
                              use_selection=True, use_visible=False, use_renderable=False,
                              export_cameras=False, export_lights=False, export_extras=True,
                              export_yup=True, export_apply=False, export_materials='EXPORT',
                              export_texcoords=False, export_animations=False, export_skins=False,
                              export_morph=False, export_use_gltfpack=False,
                              export_draco_mesh_compression_enable=False, will_save_settings=False)
    result = {'role': role, 'blend': str(blend.relative_to(base)), 'blend_sha256': sha256(blend),
              'glb': str(glb.relative_to(base)), 'glb_sha256': sha256(glb),
              'blender_version': bpy.app.version_string, 'mesh_count': len(objects),
              'master_sha256': payload['master_sha256'], 'payload_sha256': record['sha256'],
              'rendered': False}
    print('BLENDER_ROLE_SAVED', role, len(objects), flush=True)
    return result


def reopen_role(base, role, record):
    blend = base / record['blend']
    before = sha256(blend)
    payload = json.loads((base / record['payload']).read_text())
    bpy.ops.wm.open_mainfile(filepath=str(blend), load_ui=False)
    scene = bpy.context.scene
    expected = {row['name']: row for row in payload['meshes']}
    objects = {obj.name: obj for obj in scene.objects if obj.type == 'MESH'}
    if set(objects) != set(expected):
        raise ValueError(f'{role}: saved mesh names differ')
    if scene.unit_settings.scale_length != 1 or scene.unit_settings.length_unit != 'MILLIMETERS':
        raise ValueError(f'{role}: incorrect Blender units')
    if scene['master_sha256'] != payload['master_sha256'] or scene['payload_sha256'] != record['sha256']:
        raise ValueError(f'{role}: saved provenance differs')
    rows = {}
    for name, obj in objects.items():
        source = expected[name]
        if len(obj.data.vertices) != len(source['vertices_m']):
            raise ValueError(f'{name}: vertex count differs')
        errors = [max(abs(float(obj.data.vertices[i].co[j]) - point[j]) for j in range(3)) * 1000
                  for i, point in enumerate(source['vertices_m'])]
        location_error = max(abs(float(obj.location[j]) - source['object_translation_m'][j]) for j in range(3)) * 1000
        obj.data.calc_loop_triangles()
        actual_triangles = [list(face.vertices) for face in obj.data.loop_triangles]
        stats = object_metrics(obj)
        closed = role in ['physical_full360', 'presentation_cutaway', 'fluid_full360']
        passed = (max(errors, default=0) <= 0.001 and location_error <= 0.001
                  and actual_triangles == source['triangles']
                  and stats['nonmanifold_edge_count'] == 0
                  and (not closed or stats['boundary_edge_count'] == 0)
                  and (not closed or stats['signed_volume_m3'] > 0))
        rows[name] = {**stats, 'maximum_local_coordinate_difference_mm': max(errors, default=0),
                      'object_translation_difference_mm': location_error,
                      'oriented_triangles_unchanged': actual_triangles == source['triangles'], 'pass': passed}
        if not passed:
            raise ValueError(f'{name}: Blender readback failed: {rows[name]}')
    result = {'role': role, 'file': str(blend.relative_to(base)), 'blender_version': bpy.app.version_string,
              'fresh_process_reopen': True, 'master_sha256': payload['master_sha256'],
              'source_sha256_before': before, 'source_sha256_after': sha256(blend),
              'coordinate_units': 'm', 'scale_length': scene.unit_settings.scale_length,
              'display_unit': scene.unit_settings.length_unit, 'meshes': rows,
              'all_pass': all(row['pass'] for row in rows.values()) and before == sha256(blend)}
    print('BLENDER_FRESH_REOPEN_PASS', role, len(rows), flush=True)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--index', required=True, type=Path)
    parser.add_argument('--mode', choices=['build', 'reopen'], required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    index = json.loads(args.index.read_text())
    base = args.index.resolve().parent
    results = {}
    for role, record in index['roles'].items():
        results[role] = build_role(base, role, record, sha256(args.index)) if args.mode == 'build' else reopen_role(base, role, record)
    result = {'schema': f'c7_blender_{args.mode}_v1', 'master_sha256': index['master_sha256'],
              'blender_version': bpy.app.version_string, 'roles': results,
              'all_pass': all(row.get('all_pass', True) for row in results.values())}
    dump(base / f'blender_{args.mode}_report.json', result)
    print('C7_BLENDER_DONE', args.mode, flush=True)


if __name__ == '__main__':
    main()
