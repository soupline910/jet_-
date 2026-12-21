#!/usr/bin/env python3
"""Audit separately reread saved triangles, ports, states and GLB geometry.

No E design/geometry/audit functions imported. Manifold3D, where present,
is a shared numerical Boolean library; its use is disclosed explicitly.
"""
from pathlib import Path
import collections,gzip,hashlib,json,math,sys
import numpy as np
from audit_glb_independent import topo,load_glb
from scipy.spatial import cKDTree
from scipy.optimize import brentq

HERE=Path(__file__).resolve().parent;ROOT=HERE.parent
sys.path.append('/workspace/work/c5/e/deps')
try:import manifold3d as manifold
except ImportError:manifold=None

def triangles(o,scale):
    v=np.array(o['vertices_world_BU'])*scale;t=[]
    for f in o['faces']:
        t.extend([[f[0],f[k],f[k+1]] for k in range(1,len(f)-1)])
    return v,np.array(t,dtype=int)

def section_area(v,t,x,center=None,radius=None):
    area=0.;segments=0
    for face in t:
        q=v[face];d=q[:,0]-x
        if min(d)>=0 or max(d)<=0:continue
        points=[]
        for i,j in [(0,1),(1,2),(2,0)]:
            if d[i]*d[j]<0:points.append(q[i]+d[i]/(d[i]-d[j])*(q[j]-q[i]))
            elif abs(d[i])<1e-14:points.append(q[i])
        if len(points)!=2:continue
        a,b=points
        if center is not None and np.linalg.norm((a[1:]+b[1:])/2-np.array(center))>radius*1.001:continue
        normal=np.cross(q[1]-q[0],q[2]-q[0]);direction=np.cross([1,0,0],normal)
        if np.dot(b-a,direction)<0:a,b=b,a
        area+=(a[1]*b[2]-a[2]*b[1])/2;segments+=1
    return abs(float(area)),segments

def to_solid(v,t):
    return manifold.Manifold(manifold.Mesh(np.asarray(v,dtype=np.float32),np.asarray(t,dtype=np.uint32)))

def main():
    shared=ROOT/'shared/parameters.json';params=json.loads(shared.read_text());digest=hashlib.sha256(shared.read_bytes()).hexdigest();records=[];groups={}
    for path in sorted((HERE/'saved_geometry').glob('*.json.gz')):
        d=json.load(gzip.open(path,'rt'));props=d['scene_custom_properties'];variant=props['variant'];state=props['reed_state'];role=props['model_role'];geom=params['geometry']['variants'][variant]
        objs=[];geometry={}
        for o in d['objects']:
            v,t=triangles(o,d['unit_scale_m_per_BU']);geometry[o['name']]=(v,t,o);stats=topo(v,t)
            objs.append(dict(name=o['name'],topology=stats,parameters_hash_match=o['custom_properties'].get('parameters_sha256')==digest))
        glb=Path(d['source']).with_suffix('.glb');raw,doc,glbmeshes=load_glb(glb);comparisons=[]
        for m in glbmeshes:
            if m['name'] not in geometry:comparisons.append(dict(name=m['name'],pass_all=False));continue
            v,t,o=geometry[m['name']];g=m['vertices'];error=max(float(cKDTree(v).query(g)[0].max()),float(cKDTree(g).query(v)[0].max()))
            limit=max(.0001,.001*float(np.ptp(v,axis=0).max()));comparisons.append(dict(name=m['name'],max_vertex_error_m=error,tolerance_m=limit,pass_all=error<=limit,extras=m['extras']))
        r=dict(variant=variant,state=state,role=role,source=d['source'],source_sha256=d['sha256'],parameters_hash_match=props['parameters_sha256']==digest,
               unit_pass=d['unit_scale_m_per_BU']==1.,objects=objs,glb_sha256=hashlib.sha256(raw).hexdigest(),
               glb_membership_pass=set(geometry)=={m['name'] for m in glbmeshes},glb_coordinate_checks=comparisons)
        records.append(r);groups.setdefault((variant,state),{})[role]=(geometry,r)
        if role=='fluid_full360':
            expected=2 if params['engine_kind']=='valved' and state=='closed' else 1
            actual=sum(o['topology']['connected_components'] for o in objs)
            r['fluid_components']=dict(expected=expected,actual=actual,pass_all=expected==actual)
            r['fluid_closed_positive_pass']=all(o['topology']['boundary_edges']==0 and o['topology']['nonmanifold_edges']==0 and o['topology']['signed_volume_m3']>0 for o in objs)
            r['mouth_measurements']=[]
            mouth_specs=[('inlet',geom['inlet']['mouth_x_m'],geom['chamber']['y_m'],geom['chamber']['z_m'],geom['inlet']['inner_radius_m'],1 if params['engine_kind']=='valveless' else -1),('tail',geom['tail']['mouth_x_m'],geom['tail']['y_m'],geom['tail']['z_m'],geom['tail']['inner_radius_m'],1)]
            for tag,x,y,z,radius,sign in mouth_specs:
                capv=[];capareas=[];capcentres=[];normal=np.zeros(3)
                for v,t,o in geometry.values():
                    vv=v[t];mask=(np.max(abs(vv[:,:,0]-x),axis=1)<1e-7)&(np.linalg.norm(vv.mean(axis=1)[:,1:]-[y,z],axis=1)<radius*1.01)
                    for triangle in vv[mask]:
                        cross=np.cross(triangle[1]-triangle[0],triangle[2]-triangle[0])/2;area=np.linalg.norm(cross)
                        capv.extend(triangle);capareas.append(area);capcentres.append(triangle.mean(axis=0));normal+=cross
                centre=np.average(capcentres,axis=0,weights=capareas);measured_radius=float(np.max(np.linalg.norm(np.array(capv)[:,1:]-centre[1:],axis=1)));angle=math.degrees(math.acos(float(np.clip(normal[0]*sign/np.linalg.norm(normal),-1,1))))
                tolerance=max(.0001,.001*max(radius,abs(x)));r['mouth_measurements'].append(dict(tag=tag,measured_cap_centroid_m=centre.tolist(),expected_centroid_m=[x,y,z],measured_inner_radius_m=measured_radius,expected_inner_radius_m=radius,normal_angle_error_deg=angle,area_m2=float(sum(capareas)),computational_fluid_cap=True,
                    coordinate_pass=bool(max(abs(centre-[x,y,z]))<=tolerance),radius_pass=abs(measured_radius-radius)<=max(.0001,.001*radius),axis_pass=angle<=.1))
            r['sections']=[]
            ch=geom['chamber'];tail=geom['tail'];inlet=geom['inlet']
            if params['engine_kind']=='valveless':inletplane=(inlet['mouth_x_m']+inlet['transition_x1_m'])/2
            else:inletplane=(inlet['x0_m']+inlet['x1_m'])/2
            samples=[('inlet',inletplane,inlet['inner_radius_m']),('chamber',(ch['x0_m']+ch['x1_m'])/2,ch['inner_radius_m']),('tail',(tail['x0_m']+tail['mouth_x_m'])/2,tail['inner_radius_m'])]
            for name,x,radius in samples:
                center=[ch['y_m'],ch['z_m']] if name in ['inlet','chamber'] else [tail['y_m'],tail['z_m']]
                area=sum(section_area(v,t,x,center,radius)[0] for v,t,o in geometry.values());analytic=math.pi*radius**2;poly=.5*geom['mesh']['circumferential_segments']*radius**2*math.sin(2*math.pi/geom['mesh']['circumferential_segments'])
                r['sections'].append(dict(name=name,x_m=x,triangle_section_area_m2=area,analytic_circle_area_m2=analytic,polygon_area_m2=poly,
                                          analytic_relative_error=abs(area/analytic-1),pass_all=abs(area/analytic-1)<=.001))
            # Actual seat section lies within finite-thickness rectangular ports.
            if params['engine_kind']=='valved':
                seat=params['valve']['cad_layout_m']['seat_center_x'];area=sum(section_area(v,t,seat)[0] for v,t,o in geometry.values());s=params['valve']['baseline'];expected_area=s['count']*s['port_width_m']*s['port_length_m']
                r['actual_seat_port_section']=dict(x_m=seat,triangle_area_m2=area,expected_area_m2=expected_area,pass_all=abs(area-expected_area)<=max(1e-9,expected_area*1e-6))
    state_checks=[]
    for (variant,state),group in groups.items():
        physical,pr=group['physical_full360'];fluid,fr=group['fluid_full360'];fullvolume=sum(x['topology']['signed_volume_m3'] for x in fr['objects'])
        intersections=[]
        if manifold:
            for gname,(gv,gt,_) in fluid.items():
                gas=to_solid(gv,gt)
                for mname,(mv,mt,_) in physical.items():
                    solid=to_solid(mv,mt);intersection=gas^solid;volume=intersection.volume();limit=max(1e-15,fullvolume*1e-9)
                    intersections.append(dict(gas=gname,metal=mname,intersection_m3=volume,tolerance_m3=limit,
                                              gas_status=str(gas.status()),metal_status=str(solid.status()),pass_all=abs(volume)<=limit))
        r=dict(variant=variant,state=state,gas_metal_intersections=intersections,intersection_status='CHECKED_SHARED_MANIFOLD3D_KERNEL' if manifold else 'INSUFFICIENT_missing_Boolean_library')
        if params['engine_kind']=='valved':
            layout=params['valve']['cad_layout_m'];spec=params['valve']['baseline'];ri=params['geometry']['variants'][variant]['inlet']['inner_radius_m'];corners=[]
            for y in layout['reed_y_centers']:
                for z0,z1 in layout['port_z_ranges']:
                    for yy in [y-spec['port_width_m']/2,y+spec['port_width_m']/2]:
                        for zz in [z0,z1]:corners.append(math.hypot(yy-layout['axis_y'],zz-layout['axis_z']))
            r['port_corners']=dict(max_radius_m=max(corners),upstream_radius_m=ri,min_radial_clearance_m=ri-max(corners),pass_all=max(corners)<ri)
            reeds=[];beta=brentq(lambda x:math.cosh(x)*math.cos(x)+1,1,2);sig=(math.cosh(beta)+math.cos(beta))/(math.sinh(beta)+math.sin(beta));norm=math.cosh(beta)-math.cos(beta)-sig*(math.sinh(beta)-math.sin(beta))
            def phi(rr):return (np.cosh(beta*rr)-np.cos(beta*rr)-sig*(np.sinh(beta*rr)-np.sin(beta*rr)))/norm
            for name,(v,t,o) in physical.items():
                if o['custom_properties'].get('assembly_stage')!='reed':continue
                row=int(name.split('_')[2])-1;z0=layout['free_z_ranges'][row][0];rr=np.clip((v[:,2]-z0)/spec['free_length_m'],0,1)
                front=layout['seat_downstream_x']+(spec['stop_lift_m']*phi(rr) if state=='lifted' else np.zeros_like(rr));distance=np.minimum(abs(v[:,0]-front),abs(v[:,0]-front-spec['thickness_m']))
                reeds.append(dict(name=name,max_mode_surface_error_m=float(max(distance)),tip_lift_m=float(v[:,0].max()-layout['seat_downstream_x']-spec['thickness_m']),
                                  dimensional_pass=bool(max(distance)<=.0001)))
            r['reed_state_checks']=reeds
            # Boolean cold stop/reed overlap (zero-volume contact at prescribed max lift is permitted).
            overlaps=[]
            if manifold:
                for rn,(rv,rt,ro) in physical.items():
                    if ro['custom_properties'].get('assembly_stage')!='reed':continue
                    reed=to_solid(rv,rt)
                    for sn,(sv,st,so) in physical.items():
                        if so['custom_properties'].get('assembly_stage')!='stop':continue
                        volume=(reed^to_solid(sv,st)).volume();overlaps.append(dict(reed=rn,stop=sn,intersection_m3=volume,pass_all=abs(volume)<=max(1e-15,fullvolume*1e-9)))
            r['reed_stop_intersections']=overlaps
        state_checks.append(r)
    result=dict(shared_sha256=digest,independent_code_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                numerical_kernel='Manifold3D shared library for raw-mesh Boolean intersection only; independent standard NumPy section/edge/volume/GLB computations',
                snapshots=records,state_checks=state_checks,scope='Stored cold geometry, state/topology, actual triangular port area, service-cap role and GLB conversion; no hot clearance or reed FSI validation.')
    (HERE/'geometry_replay.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');print(json.dumps(dict(engine=params['engine_kind'],saved_snapshots=len(records),state_checks=len(state_checks),manifold_available=bool(manifold))))

if __name__=='__main__':main()
