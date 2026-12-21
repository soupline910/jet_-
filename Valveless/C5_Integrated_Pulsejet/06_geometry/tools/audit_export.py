"""Fresh-process saved-mesh topology/sections audit and GLB export.

Actual triangle sections are compared against predeclared polygon-vs-circle
error: 128-gon area factor N*sin(2*pi/N)/(2*pi), not a relaxed match to a circle.
"""
import sys,argparse,json,hashlib,math
from pathlib import Path
import bpy,bmesh
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mesh_kernel import audit

def section(objects,x):
 segments=[];tol=1e-9
 for o in objects:
  o.data.calc_loop_triangles()
  for tri in o.data.loop_triangles:
   p=[tuple(float(v) for v in (o.matrix_world@o.data.vertices[i].co)) for i in tri.vertices];cross=[]
   for a,b in zip(p,p[1:]+p[:1]):
    da=a[0]-x;db=b[0]-x
    if abs(da)<tol and abs(db)<tol:continue
    if (da>tol and db>tol) or (da<-tol and db<-tol):continue
    if abs(da-db)<tol:continue
    f=da/(da-db)
    if -tol<=f<=1+tol:
     q=tuple(a[j]+(b[j]-a[j])*f for j in range(3));v=(q[1],q[2])
     if not any(math.dist(v,r)<1e-8 for r in cross):cross.append(v)
   if len(cross)==2 and math.dist(*cross)>1e-9:segments.append(cross)
 def key(p):return tuple(round(v/1e-8) for v in p)
 nodes={};edges=set()
 for a,b in segments:
  ka,kb=key(a),key(b);nodes[ka]=a;nodes[kb]=b
  if ka!=kb:edges.add(tuple(sorted((ka,kb))))
 adjacency={k:set() for e in edges for k in e}
 for a,b in edges:adjacency[a].add(b);adjacency[b].add(a)
 assert all(len(n)==2 for n in adjacency.values()),('unclosed_section',x,{str(k):len(v) for k,v in adjacency.items() if len(v)!=2})
 loops=[]
 while edges:
  first=next(iter(edges))[0];here=first;previous=None;points=[]
  while True:
   points.append(nodes[here]);nexts=[v for v in adjacency[here] if v!=previous and tuple(sorted((here,v))) in edges]
   if not nexts:break
   nxt=nexts[0];edges.remove(tuple(sorted((here,nxt))));previous,here=here,nxt
   if here==first:break
  area=abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(points,points[1:]+points[:1]))/2)
  loops.append({'area_m2':area,'centroid_yz_m':[sum(p[j] for p in points)/len(points) for j in range(2)],'vertices_yz_m':points})
 return loops

def main():
 p=argparse.ArgumentParser();p.add_argument('--blend',required=True);p.add_argument('--out',required=True);p.add_argument('--normalized',required=True);a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);source=Path(a.blend);out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
 before=hashlib.sha256(source.read_bytes()).hexdigest();bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False);s=bpy.context.scene
 assert s.unit_settings.system=='METRIC' and s.unit_settings.scale_length==1.
 objs=sorted([o for o in s.objects if o.type=='MESH'],key=lambda o:o.name);rows=[audit(o) for o in objs]
 assert all(r['positive_closed_solid'] for r in rows),[(r['name'],r['nonmanifold_edges'],r['signed_volume_m3']) for r in rows if not r['positive_closed_solid']]
 pts=[o.matrix_world@v.co for o in objs for v in o.data.vertices];lo=[min(p[i] for p in pts) for i in range(3)];hi=[max(p[i] for p in pts) for i in range(3)]
 source_triangles={}
 for o in objs:
  o.data.calc_loop_triangles();source_triangles[o.name]=[[[float(v) for v in (o.matrix_world@o.data.vertices[i].co)] for i in t.vertices] for t in o.data.loop_triangles]
 glb=out/(source.stem+'.glb');bpy.ops.object.select_all(action='DESELECT')
 for o in objs:o.hide_set(False);o.hide_viewport=False;o.select_set(True)
 bpy.context.view_layer.objects.active=objs[0]
 bpy.ops.export_scene.gltf(filepath=str(glb),check_existing=False,export_format='GLB',use_selection=True,use_visible=False,use_renderable=False,export_cameras=False,export_lights=False,export_extras=True,export_yup=True,export_apply=False,export_materials='EXPORT',export_texcoords=False,export_animations=False,export_skins=False,export_morph=False,export_use_gltfpack=False,export_draco_mesh_compression_enable=False,will_save_settings=False)
 report={'source_blend':str(source),'source_sha256_before':before,'source_sha256_after':hashlib.sha256(source.read_bytes()).hexdigest(),'reopened_in_fresh_process':True,'blender_version':bpy.app.version_string,'parameters_sha256':s['parameters_sha256'],'revision':s['revision'],'variant':s['variant'],'engine_kind':s['engine_kind'],'reed_state':s['reed_state'],'model_role':s['model_role'],'numeric_coordinate_units':'m','scene_scale_length':s.unit_settings.scale_length,'display_unit':'mm','source_original_unit_transform':'source_coordinates_mm *0.001 =m','gltf_transform':'[x,z,-y] from Blender m; no scaling','bounds_blender_m':{'min':lo,'max':hi,'size':[hi[i]-lo[i] for i in range(3)]},'expected_bounds_gltf_m':{'min':[lo[0],lo[2],-hi[1]],'max':[hi[0],hi[2],-lo[1]],'size':[hi[0]-lo[0],hi[2]-lo[2],hi[1]-lo[1]]},'meshes':rows,'mesh_names':[o.name for o in objs],'all_positive_closed_solids':True,'triangle_count':sum(r['triangles'] for r in rows),'glb':glb.name,'physical_cap_vs_computational_interfaces':json.loads(s['boundary_interface_tags_json'])}
 if s['model_role']=='fluid_full360':
  config=json.loads(Path(a.normalized).read_bytes());assert config['parameters_sha256']==s['parameters_sha256'];g=config['variants'][s['variant']];c=g['chamber'];i=g['inlet'];t=g['tail'];n=g['mesh']['circumferential_segments'];factor=n*math.sin(2*math.pi/n)/(2*math.pi);checks=[]
  for label,x,cy,r in [('inlet',(i['mouth_x_m']+i.get('transition_x1_m',g.get('valve',{}).get('cassette_x0_m',.075)))/2,c['y_m'],i['inner_radius_m']),('chamber',(c['x0_m']+c['x1_m'])/2,c['y_m'],c['inner_radius_m']),('tail',(t['x0_m']+t['mouth_x_m'])/2,(2*g['return_bend']['center_y_m']-c['y_m']) if s['engine_kind']=='valveless' else c['y_m'],t['inner_radius_m'])]:
   loops=section(objs,x);chosen=min(loops,key=lambda q:math.dist(q['centroid_yz_m'],[cy,c['z_m']]))
   analytic=math.pi*r*r;expected=analytic*factor;relative=abs(chosen['area_m2']-expected)/expected
   assert relative<2e-5,(label,chosen['area_m2'],expected,relative)
   checks.append({'section':label,'x_m':x,'actual_triangle_area_m2':chosen['area_m2'],'analytic_circle_area_m2':analytic,'circumferential_segments':n,'expected_polygon_area_m2':expected,'relative_error_to_analytic':chosen['area_m2']/analytic-1,'relative_error_to_polygon':relative,'predeclared_relative_tolerance_to_polygon':2e-5,'all_loops':loops})
  if s['engine_kind']=='valved':
   v=g['valve'];loops=section(objs,v['seat_x_m']);area=sum(q['area_m2'] for q in loops);expected=6*v['port_width_m']*(v['free_length_m']-v['port_margin_root_m']-v['port_margin_tip_m']);assert len(loops)==6 and abs(area-expected)<2e-9;checks.append({'section':'actual_six_seat_ports','x_m':v['seat_x_m'],'loops':len(loops),'actual_triangle_area_m2':area,'analytic_rectangular_area_m2':expected,'predeclared_absolute_tolerance_m2':2e-9})
  report['actual_mesh_sections']=checks
 assert report['source_sha256_after']==before
 (out/(source.stem+'_reopen.json')).write_text(json.dumps(report,indent=2)+'\n');(out/(source.stem+'_source_triangles.json')).write_text(json.dumps({'parameters_sha256':s['parameters_sha256'],'triangles_blender_m':source_triangles},separators=(',',':'))+'\n')
 print('C5_REOPEN_PASS',s['variant'],s['reed_state'],s['model_role'],len(rows),report['triangle_count'])

if __name__=='__main__':main()
