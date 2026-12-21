"""Editable conceptual geometry, deliberately NOT an operating engine design.
Run with blender --background --python generate_concepts.py
One Blender unit = one millimetre. All dimensions are packaging assumptions.
"""
import bpy, math, json, os, sys, argparse
from mathutils import Vector

OUT = os.path.dirname(os.path.abspath(__file__))
# Blender's --python option may run from outside this script directory.
if OUT not in sys.path:
    sys.path.insert(0, OUT)
from concept_paths import engine_path
SCOPE = 'CONCEPT ONLY / NOT FOR FABRICATION'
COLORS = {'air': (0.025, .44, .73, 1), 'combustion': (.87, .16, .10, 1),
          'rotor': (.95, .65, .05, 1), 'shell': (.38, .44, .50, 1),
          'frame': (.18, .23, .28, 1), 'ink': (.03, .05, .08, 1),
          'fuel': (.02, .62, .30, 1)}
materials = {}
audit = {}

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    global materials, parts
    materials, parts = {}, []
    s = bpy.context.scene
    s.unit_settings.system = 'METRIC'
    s.unit_settings.scale_length = .001
    s.unit_settings.length_unit = 'MILLIMETERS'
    s['scope'] = SCOPE
    s['dimensions_status'] = 'Designer-selected packaging assumptions; not a validated 100 N design'
    s['performance_status'] = 'No thrust, operating RPM, acoustic tuning or fabrication validation'
    for k, color in COLORS.items():
        m = bpy.data.materials.new(k)
        m.diffuse_color = color
        m.use_nodes = True
        bsdf = m.node_tree.nodes.get('Principled BSDF')
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Metallic'].default_value = .25 if k == 'shell' else .12
        bsdf.inputs['Roughness'].default_value = .4
        materials[k] = m
    s.render.engine = 'BLENDER_EEVEE_NEXT'
    s.render.resolution_x = 1800
    s.render.resolution_y = 1000
    s.render.resolution_percentage = 100
    s.render.image_settings.file_format = 'PNG'
    s.render.film_transparent = True
    s.render.image_settings.color_mode = 'RGBA'
    s.world = bpy.data.worlds.new('World')
    s.world.use_nodes = True
    s.world.node_tree.nodes['Background'].inputs['Color'].default_value = (.8, .85, .92, 1)
    s.world.node_tree.nodes['Background'].inputs['Strength'].default_value = .65
    s.view_settings.view_transform = 'Standard'
    s.view_settings.look = 'Medium High Contrast'

def collection(name):
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c

def assign(o, name, color, col):
    o.name = name
    for c in list(o.users_collection): c.objects.unlink(o)
    col.objects.link(o)
    o.data.materials.append(materials[color])
    o['scope'] = SCOPE
    parts.append(o)
    return o

def mesh(name, verts, faces, color, col):
    m = bpy.data.meshes.new(name + '_mesh')
    m.from_pydata(verts, [], faces)
    m.update()
    o = bpy.data.objects.new(name, m)
    col.objects.link(o)
    o.data.materials.append(materials[color])
    o['scope'] = SCOPE
    parts.append(o)
    return o

def box(name, center, dims, color, col):
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    o = bpy.context.object
    o.scale = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return assign(o, name, color, col)

def tube(name, x0, x1, y, z, ro, ri, color, col, a0=0, a1=360, end_radius=None):
    """Axial hollow tube, editable mesh; optional open visual cutaway."""
    n = max(12, int(abs(a1-a0)/3))
    r1 = ro if end_radius is None else end_radius
    r2 = ri if end_radius is None else r1-(ro-ri)
    radii = [ro, ri, r1, r2]
    verts = []
    for x, r in [(x0, radii[0]), (x0, radii[1]), (x1, radii[2]), (x1, radii[3])]:
        for i in range(n+1):
            a = math.radians(a0+(a1-a0)*i/n)
            verts.append((x, y+r*math.cos(a), z+r*math.sin(a)))
    q = n+1
    faces = []
    for i in range(n):
        faces.extend([(i, i+1,2*q+i+1,2*q+i),
                      (q+i,3*q+i,3*q+i+1,q+i+1),
                      (i,q+i,q+i+1,i+1),
                      (2*q+i,2*q+i+1,3*q+i+1,3*q+i)])
    if abs(a1-a0)<360:
        faces.extend([(0,2*q,3*q,q),(n,q+n,3*q+n,2*q+n)])
    o = mesh(name, verts, faces, color, col)
    o['outer_diameter_mm'] = 2*ro
    o['axial_length_mm'] = x1-x0
    return o

def u_bend(name, x, z, radius, ro, ri, color, col):
    verts, faces = [], []
    nu,nv = 72,40
    for i in range(nu+1):
        t=math.pi*i/nu
        cx,cy = x-radius*math.sin(t),-radius*math.cos(t)
        for r in [ro,ri]:
            for j in range(nv):
                a=2*math.pi*j/nv
                verts.append((cx+math.sin(t)*r*math.cos(a),cy+math.cos(t)*r*math.cos(a),z+r*math.sin(a)))
    for i in range(nu):
        for j in range(nv):
            k=(j+1)%nv
            for layer in [0,1]:
                a=i*2*nv+layer*nv+j;b=i*2*nv+layer*nv+k
                faces.append((a,b,b+2*nv,a+2*nv))
    for i in [0,nu]:
        for j in range(nv):
            k=(j+1)%nv;s=i*2*nv
            faces.append((s+j,s+k,s+nv+k,s+nv+j))
    return mesh(name,verts,faces,color,col)

def cylinder(name, x0, x1, y, z, radius, color, col):
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=radius, depth=x1-x0, location=((x0+x1)/2,y,z), rotation=(0,math.pi/2,0))
    return assign(bpy.context.object,name,color,col)

def fixture(L,W,H,col,saddle_heights):
    for sign in [-1,1]:
        box('Support_longitudinal_rail_'+str(sign),(L/2,sign*(W/2-12),10),(L,24,20),'frame',col)
    for x,saddle_z in zip([L*.22,L*.68],saddle_heights):
        box('Support_crossbeam_'+str(x),(x,0,10),(24,W,20),'frame',col)
        box('Support_vertical_'+str(x),(x,0,(20+saddle_z)/2),(20,28,saddle_z-20),'frame',col)
        box('Support_saddle_'+str(x),(x,0,saddle_z),(32,W*.68,12),'frame',col)

def common_frame():
    c = collection('OPTIONAL_1500x500_COMPARISON_FRAME_HIDDEN')
    for sign in [-1,1]:
        box('Common_comparison_rail_'+str(sign),(750,sign*238,-30),(1500,24,20),'frame',c)
    for x in [12,1488]: box('Common_comparison_end_'+str(x),(x,0,-30),(24,500,20),'frame',c)
    c.hide_render = True
    c.hide_viewport = True
    for o in c.objects:
        o['excluded_from_engine_envelope'] = True
    return c

def dims(objects):
    v = [o.matrix_world @ Vector(p) for o in objects if o.type=='MESH' for p in o.bound_box]
    lo=[min(p[i] for p in v) for i in range(3)]
    hi=[max(p[i] for p in v) for i in range(3)]
    return {'min_mm':lo,'max_mm':hi,'size_mm':[hi[i]-lo[i] for i in range(3)]}

def finish(stem,L,W,H,target,component_checks):
    engine_objects = [o for o in parts if not o.get('excluded_from_engine_envelope')]
    d=dims(engine_objects)
    d['target_envelope_mm']=target
    d['envelope_pass']=all(abs(d['size_mm'][i]-target[i])<.01 for i in range(3))
    d['component_checks']=component_checks
    d['unit_scale_metres_per_blender_unit']=bpy.context.scene.unit_settings.scale_length
    d['scope']=SCOPE
    d['dimension_origin']='Designer-selected packaging assumptions, not thrust or operating design'
    audit[stem]=d
    # Perspective camera chosen so open half shells expose the internal architecture.
    center=Vector((L/2,0,H/2))
    camera_x = -.32 if stem.startswith('03') else .47
    camera_pos=center+Vector((L*camera_x,-L*.86,L*.56))
    bpy.ops.object.camera_add(location=camera_pos)
    camera=bpy.context.object
    camera.name='CAMERA_3D_CUTAWAY'
    camera.rotation_euler=(center-camera.location).to_track_quat('-Z','Y').to_euler()
    camera.data.type='ORTHO'
    camera.data.ortho_scale=L*1.15
    camera.data.clip_end=100000
    bpy.context.scene.camera=camera
    for name, offset, power, size in [('KEY',(-L*.2,-L*.4,L*.9),1200,L*.9),('FILL',(L*.7,L*.3,L*.8),900,L*.7)]:
        bpy.ops.object.light_add(type='AREA',location=center+Vector(offset))
        o=bpy.context.object;o.name=name
        o.rotation_euler=(center-o.location).to_track_quat('-Z','Y').to_euler()
        o.data.energy=power*L*L/240
        o.data.shape='DISK';o.data.size=size
    # Helpful viewport arrangement: all components editable and named.
    bpy.ops.object.select_all(action='DESELECT')
    for o in engine_objects: o.select_set(True)
    if engine_objects: bpy.context.view_layer.objects.active=engine_objects[0]
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            area.spaces.active.region_3d.view_distance=L*1.25
            area.spaces.active.region_3d.view_location=center
            area.spaces.active.clip_end=100000
    bpy.context.scene.render.filepath='//'+stem+'_cutaway.png'
    bpy.ops.wm.save_as_mainfile(filepath=engine_path(stem,'.blend'))
    bpy.ops.render.render(write_still=True)
    print('AUDIT',stem,json.dumps(d))

def valveless():
    reset();c=collection('01_U_SHAPE_ENGINE');f=collection('02_ENGINE_SUPPORT_INCLUDED')
    fixture(1400,420,260,f,[134,161.5])
    chamber=tube('Chamber_OD120_L300_cutaway',170,470,-90,200,60,56,'combustion',c,a0=-90,a1=90)
    tube('Chamber_full_rim',170,180,-90,200,60,56,'combustion',c)
    tube('Chamber_to_inlet_transition',470,540,-90,200,60,56,'combustion',c,a0=-90,a1=90,end_radius=22.5)
    tube('Small_inlet_OD45_EXIT_PLUS_X',540,720,-90,200,22.5,19.5,'air',c)
    tube('Rear_transition',125,170,-90,200,32.5,29.5,'combustion',c,end_radius=60)
    u_bend('U_return_un-tuned_spatial_curve',125,200,90,32.5,29.5,'shell',c)
    tube('Long_tail_OD65_EXIT_PLUS_X',125,1400,90,200,32.5,29.5,'shell',c)
    common_frame()
    finish('01_valveless_concept',1400,420,260,[1400,420,260],{'chamber_OD_mm':120,'chamber_axial_mm':300,'inlet_OD_mm':45,'tail_OD_mm':65,'both_open_ends_direction':'+X'})

def valved():
    reset();c=collection('01_STRAIGHT_ENGINE');f=collection('02_ENGINE_SUPPORT_INCLUDED');v=collection('03_REMOVABLE_SYMBOLIC_VALVE_CASSETTE')
    fixture(1100,200,240,f,[124,146.5])
    tube('Inlet_opening',0,75,0,180,45,41,'air',c)
    # The valve is a single removable visual cassette. No reed geometry or operating clearances.
    for y in [-55,55]: box('Cassette_side', (92.5,y,180),(35,10,120),'air',v)
    for z in [125,235]: box('Cassette_top_bottom', (92.5,0,z),(35,100,10),'air',v)
    for y in [-25,0,25]: box('Symbolic_valve_face_grid_'+str(y),(76,y,180),(3,3,95),'rotor',v)
    for z in [155,180,205]: box('Symbolic_valve_face_grid_'+str(z),(76,0,z),(3,95,3),'rotor',v)
    chamber=tube('Chamber_OD110_L260_cutaway',110,370,0,185,55,51,'combustion',c,a0=-90,a1=90)
    tube('Chamber_front_rim',110,120,0,185,55,51,'combustion',c)
    tube('Chamber_tail_transition',370,435,0,185,55,51,'combustion',c,a0=-90,a1=90,end_radius=32.5)
    tube('Tail_OD65',435,1100,0,185,32.5,29.5,'shell',c)
    common_frame()
    finish('02_valved_concept',1100,200,240,[1100,200,240],{'chamber_OD_mm':110,'chamber_axial_mm':260,'tail_OD_mm':65,'symbolic_cassette_face_mm':[120,120]})

def rotor_blades(name,x0,x1,root,tip,count,col):
    # Flat illustrative vanes. This is deliberately NOT an aerodynamic blade profile.
    for i in range(count):
        a=2*math.pi*i/count
        pts=[]
        for x,twist in [(x0,-.055),(x1,.055)]:
            for r,b in [(root,a-.065+twist),(tip,a-.035+twist),(tip,a+.035+twist),(root,a+.065+twist)]:
                pts.append((x,r*math.cos(b),90+r*math.sin(b)))
        mesh(name+'_'+str(i+1).zfill(2),pts,[(0,1,2,3),(4,7,6,5),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)],'rotor',col)

def centrifugal_impeller(col):
    """Recognizable radial/back-swept illustration, with no aero section definition."""
    cylinder('Centrifugal_impeller_backplate_D140',142,150,0,90,70,'rotor',col)
    cylinder('Centrifugal_impeller_central_eye_hub',80,142,0,90,18,'rotor',col)
    for i in range(12):
        angle=2*math.pi*i/12
        verts=[]
        steps=14
        for j in range(steps+1):
            t=j/steps;r=24+46*t;a=angle-.70*t
            front=94+40*t
            for x,da in [(front,-.023),(front,.023),(142,-.023),(142,.023)]:
                verts.append((x,r*math.cos(a+da),90+r*math.sin(a+da)))
        faces=[]
        for j in range(steps):
            q=j*4
            faces.extend([(q,q+4,q+5,q+1),(q+2,q+3,q+7,q+6),(q,q+2,q+6,q+4),(q+1,q+5,q+7,q+3)])
        faces.extend([(0,1,3,2),(steps*4,steps*4+2,steps*4+3,steps*4+1)])
        mesh('Centrifugal_radial_swept_symbolic_blade_'+str(i+1).zfill(2),verts,faces,'rotor',col)

def radial_point(x, radius, angle):
    a=math.radians(angle)
    return Vector((x,radius*math.cos(a),90+radius*math.sin(a)))

def raw_rod(start,end,radius,extension=0):
    """Temporary closed cylinder used by exact mesh booleans."""
    start,end=Vector(start),Vector(end)
    delta=end-start
    bpy.ops.mesh.primitive_cylinder_add(vertices=32,radius=radius,
        depth=delta.length+2*extension,location=(start+end)/2)
    o=bpy.context.object
    o.rotation_euler=delta.to_track_quat('Z','Y').to_euler()
    return o

def apply_boolean(target,cutter,operation='DIFFERENCE'):
    bpy.context.view_layer.objects.active=target
    mod=target.modifiers.new('Actual_open_mesh_'+operation,'BOOLEAN')
    mod.operation=operation;mod.solver='EXACT';mod.object=cutter
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cutter,do_unlink=True)
    assert len(target.data.polygons)>0,target.name

def radial_holes(target,x,r0,r1,hole_radius,count=8):
    for i in range(count):
        angle=15+360*i/count
        apply_boolean(target,raw_rod(radial_point(x,r0,angle),radial_point(x,r1,angle),hole_radius))
    target['holes_are_real_mesh_openings']=True
    target['hole_sizes_status']='Illustrative layout only; not combustion or fabrication sizing'

def fuel_network(col):
    """Connected hollow ring/branches; nozzle tips indicate locations, not atomizers."""
    bpy.ops.mesh.primitive_torus_add(major_segments=96,minor_segments=16,
        major_radius=80,minor_radius=2,location=(214,0,90),rotation=(0,math.pi/2,0))
    network=bpy.context.object
    routes=[]
    for i in range(8):
        angle=15+45*i
        a,b,c=radial_point(214,80,angle),radial_point(218,58,angle),radial_point(244,58,angle)
        routes.extend([(a,b,1.8,1.0,.8,False),(b,c,1.6,.8,.5,True)])
    routes.append((Vector((214,0,170)),Vector((214,0,198)),3,1.3,0,True))
    for a,b,ro,ri,ext,open_end in routes:
        apply_boolean(network,raw_rod(a,b,ro,ext),'UNION')
    bpy.ops.mesh.primitive_torus_add(major_segments=96,minor_segments=16,
        major_radius=80,minor_radius=1.2,location=(214,0,90),rotation=(0,math.pi/2,0))
    apply_boolean(network,bpy.context.object)
    for a,b,ro,ri,ext,open_end in routes:
        # Stop tee bores inside the ring lumen: a symmetric overrun would
        # accidentally drill through the manifold's opposite wall.
        end=b+(b-a).normalized()*2 if open_end else b
        apply_boolean(network,raw_rod(a,end,ri))
    assign(network,'Fuel_connected_manifold_branches_and_inlet','fuel',col)
    network['fuel_route']='External inlet -> hollow annular manifold -> eight branches -> injector placeholders'
    network['injector_status']='Positions/directions only; actual atomization, flow, pressure and orifice design NOT specified'
    network['fuel_status']='Liquid-fuel supply architecture only; pump, regulator and control components not selected'
    return network

def flow_arrow(name,start,end,color,col):
    start,end=Vector(start),Vector(end)
    delta=end-start;axis=delta.normalized()
    body=assign(raw_rod(start,end-axis*3,.8),name+'_line',color,col)
    bpy.ops.mesh.primitive_cone_add(vertices=24,radius1=2.8,radius2=0,depth=6,location=end-axis*3)
    tip=bpy.context.object;tip.rotation_euler=axis.to_track_quat('Z','Y').to_euler()
    assign(tip,name+'_direction',color,col)
    for o in (body,tip):
        o['flow_annotation']=True;o['excluded_from_engine_envelope']=True

def turbojet():
    reset();s=collection('01_CUTAWAY_OUTER_SHELL');a=collection('02_AIR_INLET_DIFFUSER');r=collection('03_COMMON_SHAFT_AND_SYMBOLIC_ROTORS');c=collection('04_ANNULAR_COMBUSTOR');e=collection('05_EXHAUST')
    f=collection('06_FUEL_MANIFOLD_AND_INJECTOR_POSITIONS')
    arrows=collection('07_FLOW_ARROWS_VIEW_ONLY')
    segments=[('Inlet',0,80),('Compressor',80,160),('Diffuser',160,220),('Annular_combustor',220,390),('Turbine',390,460),('Exhaust',460,650)]
    for name,x0,x1 in segments:
        shell=tube(name+'_outer_shell_cutaway',x0,x1,0,90,90,87,'shell',s,a0=-90,a1=90)
        if name=='Diffuser':
            apply_boolean(shell,raw_rod((214,0,173),(214,0,185),3.2))
    tube('Front_full_envelope_rim',0,6,0,90,90,87,'shell',s)
    tube('Rear_full_envelope_rim',644,650,0,90,90,87,'shell',s)
    tube('Blue_inlet_lip',6,75,0,90,85,82,'air',a,a0=-90,a1=90,end_radius=75)
    cylinder('Common_shaft_LINKS_COMPRESSOR_TO_TURBINE',80,485,0,90,8,'rotor',r)
    centrifugal_impeller(r)
    tube('Central_axial_intake_eye',75,100,0,90,35,32,'air',a,a0=-90,a1=90)
    # The impeller backplate stays solid. Air exits its circumference, not its rear face.
    tube('Radial_diffuser_front_shroud',130,134,0,90,84,70,'air',a,a0=-90,a1=90)
    tube('Radial_diffuser_back_shroud',145,150,0,90,78,71,'air',a,a0=-90,a1=90)
    tube('Radial_diffuser_return_path_outer',134,220,0,90,87,84,'air',a,a0=-90,a1=90)
    tube('Radial_diffuser_return_path_inner',150,220,0,90,78,75,'air',a,a0=-90,a1=90,end_radius=41)
    outer=tube('Annular_combustor_outer_liner_cutaway',232,390,0,90,74,70,'combustion',c,a0=-90,a1=90)
    inner=tube('Annular_combustor_inner_liner_cutaway',232,390,0,90,45,41,'combustion',c,a0=-90,a1=90)
    dome=tube('Annular_combustor_perforated_dome',228,232,0,90,74,41,'combustion',c,a0=-90,a1=90)
    for i in range(8):
        p=radial_point(0,58,15+45*i)
        apply_boolean(dome,raw_rod((224,p.y,p.z),(236,p.y,p.z),7))
    dome['primary_air_ports_are_real_mesh_openings']=True
    dome['swirler_status']='Air passages around injector placeholders; swirl vane aero design not supplied'
    radial_holes(outer,280,68,77,3.5)
    radial_holes(inner,285,38,48,3.0)
    radial_holes(outer,350,68,77,5.0)
    radial_holes(inner,350,38,48,4.0)
    fuel_network(f)
    cylinder('Turbine_hub_COUPLED_TO_COMMON_SHAFT',390,460,0,90,21,'rotor',r)
    rotor_blades('Turbine_symbolic_non-aerodynamic',410,438,21,60,12,r)
    tube('Turbine_tip_review_ring_D120',440,446,0,90,60,58,'air',a,a0=-90,a1=90)
    tube('Exhaust_duct_illustrative',460,650,0,90,78,74,'shell',e,a0=-90,a1=90,end_radius=55)
    tube('Exhaust_central_cone',460,550,0,90,25,22,'shell',e,a0=-90,a1=90,end_radius=8)
    for i,(p,q) in enumerate([
        (radial_point(138,71,18),radial_point(138,81,18)),
        (radial_point(152,81,18),radial_point(190,72,18)),
        (radial_point(213,62,18),radial_point(249,61,18)),
        (radial_point(280,81,15),radial_point(280,62,15)),
        (radial_point(350,81,15),radial_point(350,62,15)),
    ]):flow_arrow('AIR_'+str(i+1),p,q,'air',arrows)
    flow_arrow('HOT_GAS',radial_point(285,58,15),radial_point(378,58,15),'combustion',arrows)
    bpy.context.scene['flow_revision']='C1: open radial diffuser, perforated dome/liners, connected hollow fuel manifold'
    bpy.context.scene['flow_verification_scope']='Static mesh clearances only; no CFD, pressure, combustion, atomization or performance validation'
    common_frame()
    finish('03_turbojet_concept',650,180,198,[650,180,198],{'compressor_architecture':'single centrifugal / solid rotor backplate / open radial outlet / hollow diffuser return path','compressor_rotor_tip_diameter_mm':140,'turbine_rotor_tip_diameter_mm':120,'common_shaft_links':['compressor','turbine'],'segment_lengths_mm':{n:b-a for n,a,b in segments},'sum_axial_lengths_mm':sum(b-a for n,a,b in segments),'body_outer_diameter_mm':180,'external_fuel_inlet_included_height_mm':198,'fuel_route':'external inlet -> hollow annular manifold -> eight injector placeholders','port_sizing':'Illustrative only; no combustion/fabrication sizing','revision':'C1'})

if __name__=='__main__':
    args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    parser=argparse.ArgumentParser()
    parser.add_argument('--only',choices=['all','valveless','valved','turbojet'],default='all')
    selected=parser.parse_args(args).only
    audit_path=os.path.join(OUT,'dimensions_audit.json')
    if selected!='all' and os.path.exists(audit_path):
        with open(audit_path) as f:audit.update(json.load(f))
    for name,build in [('valveless',valveless),('valved',valved),('turbojet',turbojet)]:
        if selected in ('all',name):build()
    with open(audit_path,'w') as f:json.dump(audit,f,indent=2)
    assert all(v['envelope_pass'] for v in audit.values()),audit
    print('SELECTED_CONCEPT_ENVELOPES_PASS',selected)
