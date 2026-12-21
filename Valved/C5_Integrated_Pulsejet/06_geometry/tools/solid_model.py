"""Pulsejet C5 solid construction kernel; numeric SI metres.

manifold3d 3.5.1 is used only for closed-solid Boolean operations. Geometry is a
conditional layout, not an operating/fabrication design. Every calculated gas
boundary cap is tagged separately from physical metal.
"""
import sys,math,json,hashlib,argparse
from pathlib import Path
try: import manifold3d as md
except ImportError as exc:
 raise SystemExit('Install the declared dependencies: python -m pip install -r tools/requirements.txt') from exc
import numpy as np

N=128
def union(items):
 items=[q for q in items if not q.is_empty()]
 return md.Manifold.batch_boolean(items,md.OpType.Add)
def cube(lo,hi):
 return md.Manifold.cube([hi[i]-lo[i] for i in range(3)]).translate(lo)
def cylinder(a,b,r0,r1=None,n=None):
 if n is None:n=N
 a=np.array(a);b=np.array(b);d=b-a;L=np.linalg.norm(d);w=d/L
 u=np.cross(w,[0,0,1] if abs(w[2])<.9 else [0,1,0]);u/=np.linalg.norm(u);v=np.cross(w,u)
 mat=np.column_stack((u,v,w,a))
 return md.Manifold.cylinder(float(L),r0,r0 if r1 is None else r1,n).transform(mat)
def from_mesh(verts,tris,name):
 v=np.asarray(verts,dtype=np.float64);t=np.asarray(tris,dtype=np.uint64)
 volume=sum(np.dot(v[a],np.cross(v[b],v[c])) for a,b,c in t)/6
 if volume<0:t=t[:,[0,2,1]]
 q=md.Manifold(md.Mesh64(v,t))
 assert q.status()==md.Error.NoError,(name,str(q.status()))
 assert q.volume()>0,(name,q.volume())
 return q
def swept_solid(rings,name,n=N):
 verts=[];tris=[]
 for center,normal,r in rings:
  for j in range(n):
   a=2*math.pi*j/n
   verts.append([center[k]+r*(normal[k]*math.cos(a)+(1 if k==2 else 0)*math.sin(a)) for k in range(3)])
 for i in range(len(rings)-1):
  for j in range(n):
   a=i*n+j;b=i*n+(j+1)%n;c=b+n;d=a+n
   tris.extend([(a,b,c),(a,c,d)])
 for i,reverse in [(0,True),(len(rings)-1,False)]:
  c=len(verts);verts.append(rings[i][0])
  for j in range(n):
   a=i*n+j;b=i*n+(j+1)%n
   tris.append((c,b,a) if reverse else (c,a,b))
 return from_mesh(verts,tris,name)
def reed(xface,yc,zfree,L,b,t,lift,name,clamp_length,steps=48):
 beta=1.875104068711961;sigma=(math.cosh(beta)+math.cos(beta))/(math.sinh(beta)+math.sin(beta))
 denom=math.cosh(beta)-math.cos(beta)-sigma*(math.sinh(beta)-math.sin(beta))
 def phi(r):return (math.cosh(beta*r)-math.cos(beta*r)-sigma*(math.sinh(beta*r)-math.sin(beta*r)))/denom
 # Clamp8mm is a real continuation, not a gap between clamp and free leaf.
 stations=[(-clamp_length,0)]+[(L*i/steps,lift*phi(i/steps)) for i in range(steps+1)]
 verts=[];tris=[]
 for s,q in stations:
  verts.extend([(xface+q,yc-b/2,zfree+s),(xface+q,yc+b/2,zfree+s),(xface+q+t,yc+b/2,zfree+s),(xface+q+t,yc-b/2,zfree+s)])
 for i in range(len(stations)-1):
  for j in range(4):
   a=4*i+j;b0=4*i+(j+1)%4;c=b0+4;d=a+4
   tris.extend([(a,b0,c),(a,c,d)])
 tris.extend([(0,2,1),(0,3,2)])
 q=4*(len(stations)-1);tris.extend([(q,q+1,q+2),(q,q+2,q+3)])
 return from_mesh(verts,tris,name)
def row(q,name,stage,role='physical_full360',extra=None):
 assert q.status()==md.Error.NoError,(name,str(q.status()))
 assert q.volume()>0,(name,q.volume())
 m=q.to_mesh64()
 return {'name':name,'vertices_m':m.vert_properties[:,:3].tolist(),'triangles':m.tri_verts.tolist(),'role':role,'stage':stage,'volume_m3':q.volume(),'area_m2':q.surface_area(),'components':[v.volume() for v in q.decompose()],'extras':extra or {}}
def props(q):
 return {'status':str(q.status()),'volume_m3':q.volume(),'surface_area_m2':q.surface_area(),'triangles':q.num_tri(),'boundary_components':len(q.decompose()),'component_volumes_m3':[p.volume() for p in q.decompose()]}
def make_vl(g,state):
 c=g['chamber'];i=g['inlet'];t=g['tail'];u=g['return_bend']
 z=c['z_m'];lower=c['y_m'];upper=2*u['center_y_m']-lower;xb=u['junction_x_m'];R=u['centerline_radius_m'];cy=u['center_y_m']
 def rings(inner):
  ri=lambda s:s['inner_radius_m' if inner else 'outer_radius_m']
  pts=[([i['mouth_x_m'],lower,z],[0,1,0],ri(i)),([i['transition_x1_m'],lower,z],[0,1,0],ri(i)),([c['x1_m'],lower,z],[0,1,0],ri(c)),([c['x0_m'],lower,z],[0,1,0],ri(c)),([xb,lower,z],[0,1,0],ri(t))]
  for j in range(1,u.get('bend_segments',96)+1):
   a=math.pi*j/u.get('bend_segments',96)
   pts.append(([xb-R*math.sin(a),cy-R*math.cos(a),z],[math.sin(a),math.cos(a),0],ri(t)))
  pts.append(([t['mouth_x_m'],upper,z],[0,-1,0],ri(t)))
  return pts
 outer=swept_solid(rings(False),'outer_continuous_U_wrap',n=N)
 bore=swept_solid(rings(True),'bore_continuous_U_wrap',n=N)
 base=outer-bore
 shell,fuel,fuel_bore,fin=fuel_interface(base,bore,c,g['fuel_placeholder'])
 cap=cylinder(fin['axis_end_m'],[fin['axis_end_m'][0],fin['axis_end_m'][1],fin['axis_end_m'][2]+g['fuel_placeholder']['cold_cap_thickness_m']],g['fuel_placeholder']['outer_radius_m'],n=64)
 metal=[(shell,'Connected_U_wall_with_hollow_fuel_stub','shell',{}),(cap,'Removable_cold_fuel_service_cap_PHYSICAL','fuelcap',{'cap_role':'physical_cold_test_seal','cold_cap_fitted':True,'working_fuel_system':False})]
 fluid=union([bore,fuel_bore])-union([shell,cap])
 return metal,fluid,{'main_bore':props(bore),'outer_envelope':props(outer),'fuel_interface':fin,'gas_components_expected':1,'mouths':[{'tag':'inlet_mouth','normal':[1,0,0],'x_m':i['mouth_x_m'],'center_y_m':lower,'center_z_m':z,'radius_m':i['inner_radius_m']},{'tag':'tail_mouth','normal':[1,0,0],'x_m':t['mouth_x_m'],'center_y_m':upper,'center_z_m':z,'radius_m':t['inner_radius_m']}],'analytic_section_areas_m2':{'inlet':math.pi*i['inner_radius_m']**2,'chamber':math.pi*c['inner_radius_m']**2,'tail':math.pi*t['inner_radius_m']**2}},bore
def fuel_interface(base,bore,c,f):
 x=c['x0_m']+(c['x1_m']-c['x0_m'])*f.get('axial_fraction',.25);y=c['y_m'];z=c['z_m']
 rin=c['inner_radius_m'];rout=c['outer_radius_m'];tip=z+rin-f['intrusion_m'];end=z+rout+f['external_length_m']
 a=[x,y,tip];b=[x,y,end]
 outer=cylinder(a,b,f['outer_radius_m'],n=64)
 # Bore overrun removes any residual membrane at tube tip/service boundary.
 fuel_bore=cylinder([x,y,tip-.001],[x,y,end+.001],f['inner_radius_m'],n=64)
 pipe=outer-fuel_bore
 shell=union([base-fuel_bore,pipe])
 info={'axis_start_m':a,'axis_end_m':b,'outer_radius_m':f['outer_radius_m'],'inner_radius_m':f['inner_radius_m'],'open_tip_in_main_gas_m':f['intrusion_m'],'physical_lumen_connected':True,'atomizer_selected':False,'fuel_flow_validated':False,'service_boundary_cap_is_physical_wall':True,'cold_cap_fitted':True,'cold_cap_thickness_m':f['cold_cap_thickness_m'],'cap_scope':'removable physical cold-test service seal, not working fuel hardware'}
 service_domain=cylinder(a,b,f['inner_radius_m'],n=64)
 return shell,pipe,service_domain,info
def make_v(g,state):
 c=g['chamber'];i=g['inlet'];t=g['tail'];v=g['valve'];z=c['z_m'];y=c['y_m'];xs=v['seat_x_m'];th=v['seat_thickness_m'];xf=xs+th/2
 upstream=union([cylinder([i['mouth_x_m'],y,z],[v['cassette_x0_m'],y,z],i['inner_radius_m']),cylinder([v['cassette_x0_m'],y,z],[xs-th/2,y,z],i['inner_radius_m'],c['inner_radius_m'])])
 downstream=union([cylinder([xf,y,z],[c['x1_m'],y,z],c['inner_radius_m']),cylinder([c['x1_m'],y,z],[t['x0_m'],y,z],c['inner_radius_m'],t['inner_radius_m']),cylinder([t['x0_m'],y,z],[t['mouth_x_m'],y,z],t['inner_radius_m'])])
 ports=[]
 for yc in v['column_y_m']:
  for zfree in v['free_start_z_m']:
   ports.append(cube([xs-th/2,yc-v['port_width_m']/2,zfree+v['port_margin_root_m']],[xf,yc+v['port_width_m']/2,zfree+v['free_length_m']-v['port_margin_tip_m']]))
 gas=union([upstream,downstream]+ports)
 outer=union([cylinder([i['mouth_x_m'],y,z],[v['cassette_x0_m'],y,z],i['outer_radius_m']),cube([v['cassette_x0_m'],-v['cassette_width_m']/2,z-v['cassette_height_m']/2],[v['cassette_x1_m'],v['cassette_width_m']/2,z+v['cassette_height_m']/2]),cylinder([c['x0_m'],y,z],[c['x1_m'],y,z],c['outer_radius_m']),cylinder([c['x1_m'],y,z],[t['x0_m'],y,z],c['outer_radius_m'],t['outer_radius_m']),cylinder([t['x0_m'],y,z],[t['mouth_x_m'],y,z],t['outer_radius_m'])])
 base=outer-gas;shell,pipe,fuelb,fin=fuel_interface(base,gas,c,g['fuel_placeholder'])
 cap=cylinder(fin['axis_end_m'],[fin['axis_end_m'][0],fin['axis_end_m'][1],fin['axis_end_m'][2]+g['fuel_placeholder']['cold_cap_thickness_m']],g['fuel_placeholder']['outer_radius_m'],n=64)
 pieces=[(shell,'Connected_coaxial_shell_real_port_seat_hollow_fuel_stub','shell',{}),(cap,'Removable_cold_fuel_service_cap_PHYSICAL','fuelcap',{'cap_role':'physical_cold_test_seal','cold_cap_fitted':True,'working_fuel_system':False})];leaves=[];hardware=[]
 lift=v['lift_m'] if state=='lifted' else 0
 for ci,yc in enumerate(v['column_y_m']):
  for ri,zfree in enumerate(v['free_start_z_m']):
   name=f'Reed_{ci+1}_{ri+1}_{state}_first_cantilever_mode'
   q=reed(xf,yc,zfree,v['free_length_m'],v['reed_width_m'],v['reed_thickness_m'],lift,name,v['clamp_length_m'])
   leaves.append(q);pieces.append((q,name,'reed',{'reed_state':state,'lift_tip_m':lift,'mode':'tip-normalized first Euler-Bernoulli cantilever, beta1.875104068711961','FSI_validated':False,'seat_contact_state':'closed_geometry_only' if state=='closed' else 'prescribed_lift_geometry_only'}))
   clamp=cube([xf+v['reed_thickness_m'],yc-v['reed_width_m']/2,zfree-v['clamp_length_m']],[xf+v['reed_thickness_m']+.0015,yc+v['reed_width_m']/2,zfree])
   hardware.append(clamp);pieces.append((clamp,f'Clamp_{ci+1}_{ri+1}','clamp',{'not_fastener_or_thermal_design':True}))
   bridge_bottom=xf+v['reed_thickness_m']+v['lift_m']
   ztip=zfree+v['free_length_m']
   bridge=cube([bridge_bottom,yc-.010,ztip-.0015],[bridge_bottom+.0015,yc+.010,ztip])
   posts=[cube([xf,yc+sgn*v['stop_post_offset_y_m']-.001,ztip-.0015],[bridge_bottom+.0015,yc+sgn*v['stop_post_offset_y_m']+.001,ztip]) for sgn in [-1,1]]
   stop=union([bridge]+posts);hardware.append(stop);pieces.append((stop,f'Conditional_stop_bridge_{ci+1}_{ri+1}','stop',{'displacement_stop_m':v['lift_m'],'impact_hardware_validated':False,'posts_outside_port_width':True}))
 allmetal=union([q[0] for q in pieces]);fluid=union([gas,fuelb])-allmetal
 # Physical closed leaves cover holes. Only lifted gas is a connected test domain.
 expect=1 if state=='lifted' else 2
 counts=sum(q.volume()>fluid.volume()*1e-10 for q in fluid.decompose())
 assert counts==expect,('gas_components',state,counts,[q.volume() for q in fluid.decompose()])
 info={'gas_components_expected':expect,'reed_state':state,'fuel_interface':fin,'port_count':len(ports),'port_analytic_area_m2':len(ports)*v['port_width_m']*(v['free_length_m']-v['port_margin_root_m']-v['port_margin_tip_m']),'seat_x_faces_m':[xs-th/2,xf],'seat_is_solid_except_actual_rectangular_ports':True,'prescribed_lift_not_FSI':True,'mouths':[{'tag':'inlet_mouth','normal':[-1,0,0],'x_m':i['mouth_x_m'],'center_y_m':y,'center_z_m':z,'radius_m':i['inner_radius_m']},{'tag':'tail_mouth','normal':[1,0,0],'x_m':t['mouth_x_m'],'center_y_m':y,'center_z_m':z,'radius_m':t['inner_radius_m']}],'analytic_section_areas_m2':{'inlet':math.pi*i['inner_radius_m']**2,'chamber':math.pi*c['inner_radius_m']**2,'tail':math.pi*t['inner_radius_m']**2},'upstream_plenum':props(upstream),'downstream_domain':props(downstream)}
 return pieces,fluid,info,gas

def generate(p,sha,variant,g,out):
 global N
 N=g['mesh']['circumferential_segments']
 out=Path(out);out.mkdir(parents=True,exist_ok=True);kind=g['engine_kind']
 states=['open'] if kind=='valveless' else ['closed','lifted']
 for state in states:
  metal,fluid,info,bore=make_vl(g,state) if kind=='valveless' else make_v(g,state)
  metal_union=union([x[0] for x in metal]);residual=abs((fluid^metal_union).volume())
  assert residual<max(1e-15,fluid.volume()*1e-9),(variant,state,'fluid_metal_overlap',residual)
  positive=sum(q.volume()>fluid.volume()*1e-10 for q in fluid.decompose())
  assert positive==info['gas_components_expected']
  common={'parameters_sha256':sha,'revision':p['revision'],'variant':variant,'engine_kind':kind,'reed_state':state,'coordinate_units':'m','scene_scale_length':1,'source_original_coordinate_transform':'original Blender units*0.001 = SI m','scope':'Conditional geometry only. No hot running, thrust, atomization, acoustic tuning or fabrication validation.'}
  physical=[row(q,n,stage,extra=extra) for q,n,stage,extra in metal]
  cut=[]
  zcut=g['chamber']['z_m']
  for q,n,stage,extra in metal:
   # Keep lower half at Zaxis for illustrative longitudinal cut; reeds preserved.
   qq=q.trim_by_plane([0,0,-1],-zcut) if stage=='shell' else q
   if not qq.is_empty():cut.append(row(qq,n+'_display_cut',stage,'presentation_cutaway',extra))
  assert all(q.volume()>fluid.volume()*1e-10 for q in fluid.decompose()),'Gas has separate cavity shells; must group them without losing boundaries'
  fluids=[row(q,f'Actual_gas_component_{j+1}_{state}','gas','fluid_full360',{'boundary_caps_are_computational':True,'not_CFD_mesh':True}) for j,q in enumerate(sorted(fluid.decompose(),key=lambda a:-a.volume()))]
  roledata={'physical_full360':physical,'presentation_cutaway':cut,'fluid_full360':fluids}
  for role,rows in roledata.items():
   (out/f'{variant}_{state}_{role}.mesh.json').write_text(json.dumps(dict(common,model_role=role,meshes=rows,interface=info),separators=(',',':'))+'\n')
  audit=dict(common,interface=info,fluid=props(fluid),metal=props(metal_union),fluid_metal_residual_intersection_m3=residual,solid_backend='manifold3d3.5.1',solid_kernel_pass=True,predeclared_gates={'fluid_metal_intersection_max_m3':'max(1e-15,fluid_volume*1e-9)','expected_positive_fluid_components':info['gas_components_expected'],'all_part_signed_volume_positive':True,'all_solid_status_NoError':True})
  (out/f'{variant}_{state}_solid_audit.json').write_text(json.dumps(audit,indent=2)+'\n')
  print('C5_SOLID',variant,state,len(physical),positive,fluid.volume(),flush=True)

if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--parameters',required=True);parser.add_argument('--normalized',required=True);parser.add_argument('--out',required=True);a=parser.parse_args()
 raw=Path(a.parameters).read_bytes();p=json.loads(raw);sha=hashlib.sha256(raw).hexdigest();normalized=json.loads(Path(a.normalized).read_bytes())
 assert normalized['parameters_sha256']==sha,'Root freeze SHA does not match normalized source'
 for variant,g in normalized['variants'].items():generate(p,sha,variant,g,Path(a.out)/variant)
