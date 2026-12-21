"""SI geometry kernel. No engine design dimensions live in this module."""
import math
from collections import Counter
import bpy, bmesh
from mathutils import Vector


def recalc(obj):
    bm=bmesh.new(); bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(obj.data); bm.free(); obj.data.update()
    return obj


def mesh(name, verts, faces, material=None, collection=None, role='physical_full360'):
    data=bpy.data.meshes.new(name+'_mesh');data.from_pydata(verts,[],faces);data.update()
    obj=bpy.data.objects.new(name,data)
    (collection or bpy.context.scene.collection).objects.link(obj)
    if material: data.materials.append(material)
    obj['model_role']=role; obj['geometry_units']='m'; obj['performance_validated']=False
    recalc(obj)
    return obj


def lathe(name, polygon_xr, n, material=None, collection=None, role='physical_full360'):
    """Closed meridional polygon revolved about X. Axis vertices are welded."""
    pts=[]
    for x,r in polygon_xr:
        p=(float(x),float(r))
        if not pts or p!=pts[-1]: pts.append(p)
    if pts[0]==pts[-1]: pts.pop()
    assert len(pts)>=3 and all(r>=0 for x,r in pts),name
    rings=[];verts=[]
    for x,r in pts:
        if r==0:
            rings.append([len(verts)]);verts.append((x,0,0))
        else:
            rings.append(list(range(len(verts),len(verts)+n)))
            verts.extend((x,r*math.cos(2*math.pi*j/n),r*math.sin(2*math.pi*j/n)) for j in range(n))
    faces=[]
    for i,a in enumerate(rings):
        b=rings[(i+1)%len(rings)]
        if len(a)==1 and len(b)==1: continue
        for j in range(n):
            k=(j+1)%n
            if len(a)==1: faces.append((a[0],b[j],b[k]))
            elif len(b)==1: faces.append((a[j],b[0],a[k]))
            else: faces.append((a[j],b[j],b[k],a[k]))
    return mesh(name,verts,faces,material,collection,role)


def tube(name,x0,x1,ro,ri,n,material=None,collection=None,end_ro=None,end_ri=None,role='physical_full360'):
    return lathe(name,[(x0,ri),(x0,ro),(x1,ro if end_ro is None else end_ro),(x1,ri if end_ri is None else end_ri)],n,material,collection,role)


def rod(name,start,end,radius,n,material=None,collection=None,role='temporary_cutter'):
    a,b=Vector(start),Vector(end);d=b-a
    bpy.ops.mesh.primitive_cylinder_add(vertices=n,radius=radius,depth=d.length,location=(a+b)/2)
    o=bpy.context.object;o.name=name;o.rotation_euler=d.to_track_quat('Z','Y').to_euler()
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    for old in list(o.users_collection): old.objects.unlink(o)
    (collection or bpy.context.scene.collection).objects.link(o)
    if material: o.data.materials.append(material)
    o['model_role']=role;o['geometry_units']='m'
    return recalc(o)


def boolean(target,cutter,operation='DIFFERENCE',remove=True):
    bpy.context.view_layer.objects.active=target
    mod=target.modifiers.new('Exact_'+operation,'BOOLEAN');mod.solver='EXACT';mod.operation=operation;mod.object=cutter
    bpy.ops.object.modifier_apply(modifier=mod.name)
    if remove: bpy.data.objects.remove(cutter,do_unlink=True)
    assert len(target.data.polygons)>0,target.name+': boolean emptied mesh'
    target.data.update()
    return target


def combine_cutters(objects,name='Compound_disjoint_cutters'):
    assert objects
    bpy.ops.object.select_all(action='DESELECT')
    for o in objects:o.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]
    bpy.ops.object.join();out=bpy.context.object;out.name=name
    return recalc(out)


def wall_polygon(polyline,thickness,side):
    """Mitered offset away from known fluid boundary, side +1 is left."""
    p=[Vector((float(x),float(r))) for x,r in polyline]
    normals=[]
    for a,b in zip(p,p[1:]):
        d=(b-a).normalized();normals.append(Vector((-d.y,d.x))*side)
    offset=[]
    for i,a in enumerate(p):
        if i==0:delta=normals[0]*thickness
        elif i==len(p)-1:delta=normals[-1]*thickness
        else:
            mix=(normals[i-1]+normals[i]).normalized();denom=mix.dot(normals[i])
            assert abs(denom)>0.1,'Offset has an almost reversed corner'
            delta=mix*(thickness/denom)
        offset.append(a+delta)
    return [list(a) for a in p]+[list(a) for a in reversed(offset)]


def audit(obj):
    bm=bmesh.new();bm.from_mesh(obj.data)
    nonmanifold=[e.index for e in bm.edges if not e.is_manifold]
    boundary=sum(e.is_boundary for e in bm.edges)
    loose=sum(not v.link_edges for v in bm.verts)
    comps=0;seen=set()
    for v in bm.verts:
        if v.index in seen:continue
        comps+=1;todo=[v];seen.add(v.index)
        while todo:
            t=todo.pop()
            for e in t.link_edges:
                u=e.other_vert(t)
                if u.index not in seen:seen.add(u.index);todo.append(u)
    volume=bm.calc_volume(signed=True);bm.free()
    obj.data.calc_loop_triangles()
    points=[obj.matrix_world@v.co for v in obj.data.vertices]
    lo=[min(p[i] for p in points) for i in range(3)] if points else None
    hi=[max(p[i] for p in points) for i in range(3)] if points else None
    return {'name':obj.name,'role':obj.get('model_role'),'vertices':len(obj.data.vertices),'polygons':len(obj.data.polygons),'triangles':len(obj.data.loop_triangles),'boundary_edges':boundary,'nonmanifold_edges':len(nonmanifold),'loose_vertices':loose,'connected_components':comps,'signed_volume_m3':volume,'bounds_m':{'min':lo,'max':hi,'size':None if lo is None else [hi[i]-lo[i] for i in range(3)]},'positive_closed_solid':volume>0 and not nonmanifold and not loose}
