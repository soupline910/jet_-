"""Saved-solid port ray tests and actual planar throat-loop areas, not flow tests."""
import bpy,sys,json,math,hashlib,argparse,itertools
from pathlib import Path
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--variant',required=True);a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);raw=(ROOT.parent/'shared/parameters.json').read_bytes();d=json.loads(raw);sha=hashlib.sha256(raw).hexdigest();g=d['geometry']['variants'][a.variant];b=g['combustor'];folder=ROOT/'candidate'/a.variant;source=folder/(a.variant+'_physical_full360.blend');bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False)
parts=[o for o in bpy.context.scene.objects if o.type=='MESH'];targets={s:next(o for o in parts if ('Combustor_'+s+'_') in o.name) for s in ['dome','outer','inner']};cache={};trees={}
for o in parts:
    o.data.calc_loop_triangles();pts=[o.matrix_world@v.co for v in o.data.vertices];tri=[tuple(t.vertices) for t in o.data.loop_triangles];trees[o.name]=BVHTree.FromPolygons(pts,tri,all_triangles=True);cache[o.name]=np.asarray([[pts[i] for i in t] for t in tri],dtype=float)

def hit(o,start,end):
    vec=Vector(end)-Vector(start);h=trees[o.name].ray_cast(Vector(start),vec.normalized(),vec.length)
    return h[0] is not None

def loops(obj,origin,normal,e1,e2):
    tri=cache[obj.name];origin=np.asarray(origin);normal=np.asarray(normal);e1=np.asarray(e1);e2=np.asarray(e2);dd=np.einsum('ijk,k->ij',tri-origin,normal);sel=np.where((dd.min(1)<0)&(dd.max(1)>0))[0];graph={};coords={};buckets={};tol=1e-8
    def weld(h):
        cell=tuple(np.floor(h/tol).astype(np.int64))
        for delta in itertools.product((-1,0,1),repeat=3):
            key=tuple(cell[i]+delta[i] for i in range(3))
            for k in buckets.get(key,[]):
                if np.linalg.norm(coords[k]-h)<tol:return k
        k=len(coords);coords[k]=h;buckets.setdefault(cell,[]).append(k);return k
    for idx in sel:
        v=tri[idx];f=dd[idx];hits=[]
        for i,j in [(0,1),(1,2),(2,0)]:
            if f[i]*f[j]<0:hits.append(v[i]+(v[j]-v[i])*(-f[i]/(f[j]-f[i])))
            elif abs(f[i])<1e-12:hits.append(v[i])
        q=[]
        for h in hits:
            k=weld(h)
            if k not in q:q.append(k)
        if len(q)==2:
            for x,y in [q,q[::-1]]:graph.setdefault(x,set()).add(y)
    seen=set();out=[]
    for start in graph:
        if start in seen:continue
        todo=[start];component=[]
        while todo:
            k=todo.pop()
            if k in seen:continue
            seen.add(k);component.append(k);todo.extend(graph[k]-seen)
        if any(len(graph[k])!=2 for k in component):continue
        keys=[start];prev=None;now=start
        while True:
            nxt=next(k for k in graph[now] if k!=prev)
            if nxt==start:break
            keys.append(nxt);prev,now=now,nxt
            if len(keys)>len(component)+1:break
        xyz=np.asarray([coords[k] for k in keys])-origin;xy=np.stack([xyz@e1,xyz@e2],axis=1);cross=xy[:,0]*np.roll(xy[:,1],-1)-np.roll(xy[:,0],-1)*xy[:,1];area=abs(cross.sum()/2)
        if area:
            centroid=np.sum((xy+np.roll(xy,-1,axis=0))*cross[:,None],axis=0)/(3*cross.sum())
            out.append({'area_m2':area,'centroid2_m':centroid.tolist()})
    return out

rows=[];ray_total=0
for row in b['hole_rows']:
    surface=row['surface'];target=targets[surface];areas=[];rays=[]
    for j in range(row['count']):
        th=math.radians(row['phase_deg']+360*j/row['count']);co,si=math.cos(th),math.sin(th);radius=row['diameter_m']/2
        if surface=='dome':
            r=row['center_radius_m'];origin=(row['x_m'],r*co,r*si);normal=(1,0,0);e1=(0,1,0);e2=(0,0,1)
            delta=(radius+b['injectors']['stem_outer_radius_m'])/2;off=(0,-si*delta,co*delta);start=(b['dome_x0_m']-g['case']['wall_thickness_m'],origin[1]+off[1],origin[2]+off[2]);end=(b['dome_x1_m']+g['case']['wall_thickness_m'],start[1],start[2]);controlth=th+math.pi/row['count'];cs=(start[0],r*math.cos(controlth),r*math.sin(controlth));ce=(end[0],cs[1],cs[2])
        else:
            r0=b[surface+'_liner_inner_radius_m'];r1=b[surface+'_liner_outer_radius_m'];r=(r0+r1)/2;origin=(row['x_m'],r*co,r*si);normal=(0,co,si);e1=(1,0,0);e2=(0,-si,co);margin=g['case']['wall_thickness_m'];start=(row['x_m'],(r0-margin)*co,(r0-margin)*si);end=(row['x_m'],(r1+margin)*co,(r1+margin)*si);controlth=th+math.pi/row['count'];cs=(row['x_m'],(r0-margin)*math.cos(controlth),(r0-margin)*math.sin(controlth));ce=(row['x_m'],(r1+margin)*math.cos(controlth),(r1+margin)*math.sin(controlth))
        open_hole=not hit(target,start,end);blocked_control=hit(target,cs,ce);ray_total+=1;rays.append({'index':j,'actual_bore_open':open_hole,'between_holes_wall_control_blocked':blocked_control})
        choices=[loop for loop in loops(target,origin,normal,e1,e2) if np.linalg.norm(loop['centroid2_m'])<radius*.05 and loop['area_m2']<math.pi*radius**2*1.1]
        if len(choices)!=1:raise RuntimeError(f'{row["name"]} {j}: ambiguous bore loops {choices}')
        area=choices[0]['area_m2']
        if surface=='dome':
            stem=next(o for o in parts if o.name=='Fuel_injector_position_hollow_stem_'+str(j+1).zfill(2));contours=loops(stem,origin,normal,e1,e2);area-=max(q['area_m2'] for q in contours if np.linalg.norm(q['centroid2_m'])<radius*.05)
        areas.append(area)
    measured=sum(areas);nominal=row['geometric_open_area_m2'];rows.append({'row':row['name'],'surface':surface,'count':row['count'],'actual_planar_throat_net_area_m2':measured,'nominal_circular_net_area_m2':nominal,'area_relative_difference':(measured-nominal)/nominal,'ray_tests':rays,'all_bores_open_and_controls_blocked':all(r['actual_bore_open'] and r['between_holes_wall_control_blocked'] for r in rays)})
result={'parameters_sha256':sha,'source_blend_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'variant':a.variant,'actual_holes_tested':ray_total,'all_holes_and_wall_controls_pass':all(r['all_bores_open_and_controls_blocked'] for r in rows),'rows':rows,'actual_total_throat_net_area_m2':sum(r['actual_planar_throat_net_area_m2'] for r in rows),'nominal_total_circular_area_m2':sum(r['nominal_circular_net_area_m2'] for r in rows),'area_note':'Saved triangle mesh intersected with local port-normal plane at wall mid-thickness. Closed bore loops integrated; dome subtracts actual stem OUTER contour. 32-sided bores differ from circular nominal by ~0.64%; no Cd or flow/film validation.'}
(folder/'actual_hole_checks.json').write_text(json.dumps(result,indent=2)+'\n');assert result['all_holes_and_wall_controls_pass'];print('C5_ACTUAL_HOLES',a.variant,ray_total,result['actual_total_throat_net_area_m2'])
