"""Independent-process reopen of saved candidate, closed-mesh audit and GLB export.
Run blender -b --python audit_export.py -- --blend ... --out ...
C5 source meshes use numeric metres and scene scale=1; images multiply by1000.
"""
import sys,argparse,json,hashlib
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mesh_kernel import audit
from generate_geometry import section_segments


def main():
    p=argparse.ArgumentParser();p.add_argument('--blend',required=True);p.add_argument('--out',required=True)
    a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);source=Path(a.blend).resolve();out=Path(a.out).resolve();out.mkdir(parents=True,exist_ok=True)
    before=hashlib.sha256(source.read_bytes()).hexdigest();bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False)
    s=bpy.context.scene
    assert s.unit_settings.system=='METRIC' and s.unit_settings.scale_length==1.,'C5 numeric meshes must be SI metres'
    physical=[o for o in s.objects if o.type=='MESH' and o.get('model_role','').startswith(('physical','presentation','fluid'))]
    rows=[audit(o) for o in sorted(physical,key=lambda o:o.name)]
    bpy.context.view_layer.update()
    points=[o.matrix_world@v.co for o in physical for v in o.data.vertices]
    lo=[min(p[i] for p in points) for i in range(3)];hi=[max(p[i] for p in points) for i in range(3)]
    expected={'min':[lo[0],lo[2],-hi[1]],'max':[hi[0],hi[2],-lo[1]],'size':[hi[0]-lo[0],hi[2]-lo[2],hi[1]-lo[1]]}
    bpy.ops.object.select_all(action='DESELECT')
    for o in physical:o.hide_set(False);o.hide_viewport=False;o.select_set(True)
    bpy.context.view_layer.objects.active=physical[0]
    glb=out/(source.stem+'.glb')
    result=bpy.ops.export_scene.gltf(filepath=str(glb),check_existing=False,export_format='GLB',use_selection=True,use_visible=False,use_renderable=False,use_active_scene=True,export_cameras=False,export_lights=False,export_extras=True,export_yup=True,export_apply=False,export_materials='EXPORT',export_normals=True,export_texcoords=False,export_animations=False,export_skins=False,export_morph=False,export_use_gltfpack=False,export_draco_mesh_compression_enable=False,will_save_settings=False)
    assert result=={'FINISHED'}
    if s.get('model_role')=='fluid_full360':
        (out/(source.stem+'_sections.json')).write_text(json.dumps({'parameters_sha256':s.get('parameters_sha256'),'sections_y0':section_segments(physical,1,0)})+'\n')
    report={'source_blend':str(source),'source_sha256_before':before,'source_sha256_after':hashlib.sha256(source.read_bytes()).hexdigest(),'reopened_in_new_process':True,'blender_version':bpy.app.version_string,'numeric_coordinate_units':'m','scene_scale_length':s.unit_settings.scale_length,'m_to_mm_conversion':'dimension_mm=mesh_dimension_m*1000','gltf_conversion':'[x,y,z]_gltf_m=[x,z,-y]_blender_m (standard Z-up→Y-up rotation, no scale)','model_role':s.get('model_role'),'variant':s.get('variant'),'parameters_sha256':s.get('parameters_sha256'),'meshes':rows,'mesh_count':len(rows),'triangle_count':sum(r['triangles'] for r in rows),'bounds_blender_m':{'min':lo,'max':hi,'size':[hi[i]-lo[i] for i in range(3)]},'expected_bounds_gltf_m':expected,'glb_file':glb.name,'all_positive_closed_solids':all(r['positive_closed_solid'] for r in rows),'scope':'Topology and unit checks; no proof of aerodynamic, thermal, structural or manufacturing adequacy'}
    assert report['source_sha256_after']==before
    (out/(source.stem+'_reopen.json')).write_text(json.dumps(report,indent=2)+'\n')
    print('C5_REOPEN',json.dumps({k:report[k] for k in ['variant','model_role','mesh_count','triangle_count','all_positive_closed_solids','bounds_blender_m']}))

if __name__=='__main__':main()
