"""Metadata-only R1.2→R1.3 refresh, with raw saved mesh bit-identity proof.
No geometry generation, Boolean, remesh or unit conversion is performed here.
"""
import bpy,json,hashlib,struct
from array import array
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
old_raw=(ROOT.parent/'00_audit/parameters_C5_R1_2_historical.json').read_bytes();old=json.loads(old_raw)
raw=(ROOT.parent/'shared/parameters.json').read_bytes();p=json.loads(raw);sha=hashlib.sha256(raw).hexdigest();oldsha=hashlib.sha256(old_raw).hexdigest()
assert old['geometry']['variants']==p['geometry']['variants'],'Geometry variants changed: metadata shortcut forbidden'
canonical=lambda v:hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest()
gsha=canonical(p['geometry']['variants'])

def digest(scene):
    rows={}
    for o in sorted((o for o in scene.objects if o.type=='MESH'),key=lambda o:o.name):
        m=o.data;m.calc_loop_triangles();co=array('f',[0])*(3*len(m.vertices));m.vertices.foreach_get('co',co)
        tri=array('i',[0])*(3*len(m.loop_triangles));m.loop_triangles.foreach_get('vertices',tri)
        loops=array('i',[0])*len(m.loops);m.loops.foreach_get('vertex_index',loops)
        starts=array('i',[0])*len(m.polygons);m.polygons.foreach_get('loop_start',starts)
        totals=array('i',[0])*len(m.polygons);m.polygons.foreach_get('loop_total',totals)
        rows[o.name]={'vertices':len(m.vertices),'triangles':len(m.loop_triangles),'coordinates_float32_bits_sha256':hashlib.sha256(co.tobytes()).hexdigest(),'triangle_indices_int32_bits_sha256':hashlib.sha256(tri.tobytes()).hexdigest(),'polygon_topology_int32_bits_sha256':hashlib.sha256(loops.tobytes()+starts.tobytes()+totals.tobytes()).hexdigest(),'world_transform_float32_bits_sha256':hashlib.sha256(struct.pack('<16f',*(v for row in o.matrix_world for v in row))).hexdigest()}
    return {'meshes':rows,'scene_unit_system':scene.unit_settings.system,'scene_scale_length':scene.unit_settings.scale_length,'length_unit':scene.unit_settings.length_unit}

rows=[];hashmap={}
for source in sorted((ROOT/'candidate').glob('*/*.blend')):
    before_hash=hashlib.sha256(source.read_bytes()).hexdigest();bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False);s=bpy.context.scene;before=digest(s);prior=s.get('parameters_sha256')
    assert prior==oldsha,(source,prior,oldsha)
    s['parameters_sha256_original_shape_build']=prior;s['parameters_sha256']=sha;s['parameter_revision']=p['revision'];s['geometry_variants_sha256']=gsha;s['metadata_only_R1_2_to_R1_3']=True
    for o in s.objects:
        if o.type=='MESH':o['parameters_sha256']=sha;o['parameter_revision']=p['revision'];o['geometry_variants_sha256']=gsha
    assert digest(s)==before,'In-memory shape changed during metadata operation'
    bpy.ops.wm.save_as_mainfile(filepath=str(source));bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False);after=digest(bpy.context.scene)
    assert after==before,'Serialized coordinates/triangles/transforms/units changed'
    after_hash=hashlib.sha256(source.read_bytes()).hexdigest();hashmap[before_hash]=after_hash
    rows.append({'file':str(source),'blend_sha256_before':before_hash,'blend_sha256_after':after_hash,'old_parameters_sha256':prior,'new_parameters_sha256':sha,'all_mesh_coordinates_triangles_transforms_units_bit_identical':True,'before':before,'after':after})

def update(q):
    if isinstance(q,list):
        for v in q:update(v)
    elif isinstance(q,dict):
        if 'parameters_sha256' in q:
            prior=q['parameters_sha256'];q['original_shape_build_parameters_sha256']=q.get('original_shape_build_parameters_sha256',prior);q['parameters_sha256']=sha;q['metadata_refresh_only_geometry_unchanged']=True
        for k in list(q):
            value=q[k]
            if k in ['source_blend_sha256','source_sha256'] and isinstance(value,str) and value in hashmap:q['original_'+k]=value;q[k]=hashmap[value]
            if isinstance(value,(dict,list)):update(value)
for report in (ROOT/'candidate').glob('*/*.json'):
    if report.name.endswith(('_reopen.json','_glb_validation.json')):continue
    q=json.loads(report.read_text());update(q);report.write_text(json.dumps(q,indent=2)+'\n')
proof={'parameters_sha256':sha,'revision':p['revision'],'original_parameters_sha256':oldsha,'geometry_variants_sha256_before':canonical(old['geometry']['variants']),'geometry_variants_sha256_after':gsha,'all_geometry_variants_exactly_unchanged':True,'all_saved_mesh_coordinate_triangle_transform_unit_bits_identical':True,'method':'Blender raw float32 vertex arrays, int32 loop-triangle and polygon topology arrays, float32 world matrices, and scene unit settings compared before save and after disk reopen. Only scene/object provenance properties changed.','rows':rows}
(ROOT/'qa/metadata_refresh_R1_2_to_R1_3.json').write_text(json.dumps(proof,indent=2)+'\n')
print('C5_METADATA_ONLY_BIT_IDENTITY_PASS',p['revision'],sha,len(rows))
