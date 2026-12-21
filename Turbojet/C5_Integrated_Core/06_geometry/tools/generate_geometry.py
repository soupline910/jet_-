"""Build C5 conditional geometry from ONE authoritative SI JSON; never edits C3.
Run: blender -b -t2 --python generate_geometry.py -- --variant performance_candidate
Physical full360, display-only cutaway, and actual metal-subtracted full-annulus
stationary core fluid volume are separate saved files. No turbine blade is invented.
"""
import sys,json,math,argparse,hashlib,copy,subprocess,shutil
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mesh_kernel import lathe,tube,rod,mesh,wall_polygon,boolean,combine_cutters,audit
from blade_loft import blades

ROOT=Path(__file__).resolve().parents[1]
COLORS={'case':(.22,.31,.39,1),'air':(.055,.39,.61,1),'rotor':(.88,.55,.12,1),'liner':(.79,.24,.10,1),'fuel':(.08,.54,.30,1),'fluid':(.06,.57,.82,1),'hot':(.43,.34,.37,1)}


def reset(variant,hashvalue,revision):
    bpy.ops.wm.read_factory_settings(use_empty=True);s=bpy.context.scene
    s.unit_settings.system='METRIC';s.unit_settings.scale_length=1;s.unit_settings.length_unit='MILLIMETERS'
    s['variant']=variant;s['parameters_sha256']=hashvalue;s['parameter_revision']=revision;s['model_role']='physical_full360'
    s['scope']='CONDITIONAL R&D CANDIDATE / NOT FOR FABRICATION / NO VALIDATED ENGINE PERFORMANCE'
    s['units']='Mesh numerical coordinates SI metres; dimensions in millimetres = coordinates*1000'
    s['turbine_status']='NGV/turbine represented only by conditional interface duct; no aerodynamic blade row or map'
    mats={}
    for k,c in COLORS.items():
        m=bpy.data.materials.new(k);m.diffuse_color=c;m.use_nodes=True
        b=m.node_tree.nodes.get('Principled BSDF');b.inputs['Base Color'].default_value=c;b.inputs['Roughness'].default_value=.33;b.inputs['Metallic'].default_value=.35
        mats[k]=m
    s.render.engine='BLENDER_WORKBENCH';s.display.shading.light='STUDIO';s.display.shading.studiolight_rotate_z=.4
    s.display.shading.color_type='MATERIAL';s.display.shading.show_shadows=True;s.display.shading.show_cavity=True
    s.display.shading.cavity_type='BOTH';s.display.shading.background_type='WORLD';s.world=bpy.data.worlds.new('C5_world');s.world.color=(.91,.93,.95)
    s.render.resolution_x=1800;s.render.resolution_y=1000;s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG'
    s.render.film_transparent=False;s.view_settings.view_transform='Standard'
    return s,mats


def group(name):
    c=bpy.data.collections.new(name);bpy.context.scene.collection.children.link(c);return c


def section_segments(objects,axis,value):
    result=[];eps=1e-9
    for o in objects:
        o.data.calc_loop_triangles();pts=[o.matrix_world@v.co for v in o.data.vertices];segments=[]
        for tri in o.data.loop_triangles:
            hit=[];p=[pts[i] for i in tri.vertices]
            for a,b in zip(p,p[1:]+p[:1]):
                fa=a[axis]-value;fb=b[axis]-value
                if fa*fb<0:
                    q=a+(b-a)*(-fa/(fb-fa));hit.append(list(q))
                elif abs(fa)<eps and abs(fb)>=eps:hit.append(list(a))
            unique=[]
            for q in hit:
                if all(sum((q[i]-r[i])**2 for i in range(3))>eps**2 for r in unique):unique.append(q)
            if len(unique)==2:segments.append(unique)
        if segments:result.append({'object':o.name,'material':o.data.materials[0].name if o.data.materials else 'case','segments_m':segments})
    return result


def camera(objects,exploded=False):
    s=bpy.context.scene
    pts=[o.matrix_world@Vector(v) for o in objects for v in o.bound_box]
    lo=Vector([min(v[i] for v in pts) for i in range(3)]);hi=Vector([max(v[i] for v in pts) for i in range(3)])
    center=(lo+hi)/2;L=max(hi.x-lo.x,(hi.z-lo.z)*1.6)
    if s.camera is None:
        bpy.ops.object.camera_add();s.camera=bpy.context.object;s.camera.name='Presentation_camera'
    c=s.camera;c.location=center+Vector((-L*.36,-L*.95,L*.54));c.rotation_euler=(center-c.location).to_track_quat('-Z','Y').to_euler()
    c.data.type='ORTHO';c.data.ortho_scale=L*1.18;c.data.clip_start=.001;c.data.clip_end=20
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':area.spaces.active.region_3d.view_distance=L*1.2;area.spaces.active.region_3d.view_location=center


def save(path,role,objects,render_path=None):
    s=bpy.context.scene;s['model_role']=role
    for o in objects:o['model_role']=role;o['parameters_sha256']=s['parameters_sha256'];o['conditional_dimensions']=True
    camera(objects);bpy.ops.object.select_all(action='DESELECT')
    for o in objects:o.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]
    bpy.ops.wm.save_as_mainfile(filepath=str(path))
    if render_path:s.render.filepath=str(render_path);bpy.ops.render.render(write_still=True)


def main():
    p=argparse.ArgumentParser();p.add_argument('--parameters',default=str(ROOT.parent/'shared/parameters.json'));p.add_argument('--variant',choices=['minimal_change','performance_candidate'],required=True);p.add_argument('--no-render',action='store_true')
    a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);parameter=Path(a.parameters).resolve();raw=parameter.read_bytes();d=json.loads(raw);sha=hashlib.sha256(raw).hexdigest()
    assert d['geometry']['status'].startswith('frozen'),'Refuse unfrozen design'
    g=copy.deepcopy(d['geometry']['variants'][a.variant]);N=d['geometry']['mesh']['circumference_segments'];Nh=d['geometry']['mesh']['hole_segments']
    out=ROOT/'candidate'/a.variant;out.mkdir(parents=True,exist_ok=True);image=ROOT/'images';image.mkdir(exist_ok=True)
    s,m=reset(a.variant,sha,d['revision']);c={k:group(k) for k in ['01_case','02_compressor','03_diffuser','04_combustor','05_fuel_positions','06_hot_interface','07_exhaust']};parts=[]
    def add(o,stage):o['assembly_stage']=stage;parts.append(o);return o
    case=g['case'];wt=case['wall_thickness_m'];breaks=case['breaks_x_m']
    for i,(x0,x1) in enumerate(zip(breaks,breaks[1:])):
        add(tube('Packaging_case_segment_'+str(i+1),x0,x1,case['inner_radius_m']+wt,case['inner_radius_m'],N,m['case'],c['01_case']),'case')
    sh=g['shaft'];add(tube('Common_shaft_conditional',sh['x0_m'],sh['x1_m'],sh['radius_m'],0,N,m['rotor'],c['02_compressor']),'compressor')
    cp=g['compressor'];mer=cp['meridional'];hub=[[x+cp['eye_x_m'],r] for x,r in mer['hub_local_xr_m']];shroud=[[x+cp['eye_x_m'],r] for x,r in mer['shroud_local_xr_m']]
    hubpoly=hub+[[cp['backplate_x1_m'],cp['exit_radius_m']],[cp['backplate_x1_m'],0],[cp['eye_x_m'],0]]
    o=add(lathe('Compressor_hub_and_solid_backplate',hubpoly,N,m['rotor'],c['02_compressor']),'compressor');o['backplate_retained_solid']=True
    inlet=g['inlet'];shroudline=[[inlet['x0_m'],inlet['mouth_inner_radius_m']]]+shroud
    add(lathe('Inlet_and_impeller_shroud',wall_polygon(shroudline,inlet['wall_thickness_m'],1),N,m['air'],c['02_compressor']),'compressor')
    bladeconfig={'meridional_hub_xr_m':hub,'meridional_shroud_xr_m':shroud,'tip_clearance_m':cp['tip_clearance_m'],'beta_table_deg':{'t':cp['angle_t'],'hub':mer['beta_hub_deg'],'mid':mer['beta_mid_deg'],'shroud':mer['beta_shroud_deg']},'thickness_table_m':{'t':cp['thickness_t'],'value':cp['thickness_normal_m']},'streamwise_samples':2*d['geometry']['mesh']['blade_span_samples']+1,'spanwise_samples':7,'blade_count':cp['blade_count'],'splitter_count':cp['splitter_count'],'splitter_start_t':d['variants'][a.variant]['compressor'].get('splitter_start_fraction')}
    for o in blades(bladeconfig,N,m['rotor'],c['02_compressor']):
        # Cylindrical TE envelope trimming uses the authoritative rotor radius.
        for vtx in o.data.vertices:
            rr=math.hypot(vtx.co.y,vtx.co.z)
            if rr>cp['exit_radius_m']:vtx.co.y*=cp['exit_radius_m']/rr;vtx.co.z*=cp['exit_radius_m']/rr
        add(o,'compressor')
    diff=g['diffuser'];
    for key,side,label in [('outer_wall_xr_m',1,'front_outer'),('inner_wall_xr_m',-1,'back_inner')]:
        wallpoly=wall_polygon(diff[key],diff['wall_thickness_m'],side)
        # Normalize a miter-offset outline before revolving: the 4mm quarterarc
        # meeting a descending line can otherwise create a tiny self-fold.
        scratch=ROOT/'qa'/'boolean_work';scratch.mkdir(exist_ok=True);src=scratch/(a.variant+'_'+label+'_wall_input.json');dest=scratch/(a.variant+'_'+label+'_wall_output.json')
        src.write_text(json.dumps({'parameters_sha256':sha,'polygon_xr_m':wallpoly}))
        proc=subprocess.run([shutil.which('python'),str(Path(__file__).with_name('clean_wall_polygon.py')),str(src),str(dest)],capture_output=True,text=True)
        if proc.returncode:raise RuntimeError(proc.stdout+proc.stderr)
        normal=json.loads(dest.read_text());wallpoly=normal['polygon_xr_m'];(out/(label+'_offset_wall_audit.json')).write_text(json.dumps(normal['audit'],indent=2)+'\n');src.unlink();dest.unlink()
        o=add(lathe('Diffuser_return_'+label+'_wall',wallpoly,N,m['air'],c['03_diffuser']),'diffuser');o['fluid_boundary_from_shared']=key;o['turn_status']=diff['bend_status'];o['offset_outline_self_overlap_resolved']=True
    # Clip the ACTUAL thick blade outer faces, not merely its camber-tip points.
    # A full shroud/front-diffuser normal-offset envelope handles the radial→
    # axial change of the clearance direction at the impeller trailing edge.
    upper=shroudline+diff['outer_wall_xr_m'][1:]
    facet_margin=max(r for x,r in upper)*(1-math.cos(math.pi/N))
    gap=cp['tip_clearance_m'];poly=wall_polygon(upper,gap+facet_margin,-1)
    offset=list(reversed(poly[len(upper):]));clearpoly=offset+[[offset[-1][0],0],[offset[0][0],0]]
    clearance=lathe('Temporary_normal_clearance_envelope',clearpoly,N)
    def tri_rec(obj):
        obj.data.calc_loop_triangles();return {'name':obj.name,'vertices_m':[list(obj.matrix_world@v.co) for v in obj.data.vertices],'triangles':[list(t.vertices) for t in obj.data.loop_triangles]}
    rotorparts=[o for o in parts if o.get('blade_row')]
    scratch=ROOT/'qa'/'boolean_work';scratch.mkdir(exist_ok=True);src=scratch/(a.variant+'_rotor_input.json');dest=scratch/(a.variant+'_rotor_output.json')
    src.write_text(json.dumps({'parameters_sha256':sha,'normal_gap_target_m':gap,'facet_margin_m':facet_margin,'clearance_envelope':tri_rec(clearance),'blades':[tri_rec(o) for o in rotorparts]},separators=(',',':')))
    worker=subprocess.run([shutil.which('python'),str(Path(__file__).with_name('clip_rotor_boolean.py')),str(src),str(dest)],capture_output=True,text=True)
    if worker.returncode:raise RuntimeError(worker.stdout+worker.stderr)
    res=json.loads(dest.read_text());rowmap={row['name']:row for row in res['parts']}
    for obj in rotorparts:
        row=rowmap[obj.name];dat=bpy.data.meshes.new(obj.name+'_clearance_trimmed');dat.from_pydata(row['vertices_m'],[],row['triangles']);dat.update();dat.materials.append(m['rotor']);obj.data=dat
        obj['clearance_method']='Actual thick solid clipped to normal-offset stationary shroud/front-diffuser envelope plus facet sagitta margin'
        obj['nominal_normal_tip_clearance_m']=gap
    (out/'rotor_clearance_construction.json').write_text(json.dumps(res['audit'],indent=2)+'\n');src.unlink();dest.unlink();bpy.data.objects.remove(clearance,do_unlink=True)
    # Real backface cavity is a frozen geometry addition, never a display leak.
    cavity=g.get('backface_cavity')
    if cavity:
        static=next(o for o in parts if o.name=='Diffuser_return_back_inner_wall')
        exclusion=tube('Temporary_backplate_clearance_exclusion',cavity['stationary_trim_x0_m'],cavity['stationary_trim_x1_m'],cavity['stationary_trim_circumscribed_radius_m'],0,N)
        src=scratch/(a.variant+'_backface_trim_input.json');dest=scratch/(a.variant+'_backface_trim_output.json')
        src.write_text(json.dumps({'parameters_sha256':sha,'stationary':tri_rec(static),'clearance_exclusion':tri_rec(exclusion)},separators=(',',':')))
        proc=subprocess.run([shutil.which('python'),str(Path(__file__).with_name('trim_stationary_boolean.py')),str(src),str(dest)],capture_output=True,text=True)
        if proc.returncode:raise RuntimeError(proc.stdout+proc.stderr)
        res=json.loads(dest.read_text());dat=bpy.data.meshes.new(static.name+'_real_backface_clearance');dat.from_pydata(res['vertices_m'],[],res['triangles']);dat.update();dat.materials.append(m['air']);static.data=dat
        static['backface_rim_clearance_real_solid_trim']=True
        (out/'backplate_clearance_construction.json').write_text(json.dumps(res['audit'],indent=2)+'\n');src.unlink();dest.unlink();bpy.data.objects.remove(exclusion,do_unlink=True)
        cover=add(tube('Conditional_backface_stationary_rear_cover',cavity['rear_cover_x0_m'],cavity['rear_cover_x1_m'],cavity['rear_cover_outer_radius_m'],cavity['rear_cover_inner_radius_m'],N,m['air'],c['03_diffuser']),'diffuser')
        cover['seal_support_status']='Annular pressure cover only; shaft-seal/bearing/support interface UNRESOLVED'
        cover['shaft_port_is_physical_seal']=False
    b=g['combustor'];x0,x1,xe=b['dome_x0_m'],b['dome_x1_m'],b['liner_end_x_m'];ri=b['plenum_inner_radius_m'];ro=b['plenum_outer_radius_m']
    # Actual pressure boundaries: all claimed stationary core fluid walls have metal.
    add(tube('Inner_plenum_pressure_wall',x0,xe,ri,ri-wt,N,m['case'],c['04_combustor']),'combustor')
    if case['inner_radius_m']>ro+1e-8:
        add(tube('Outer_plenum_pressure_wall',x0,xe,case['inner_radius_m'],ro,N,m['case'],c['04_combustor']),'combustor')
    liners={
      'outer':add(tube('Combustor_outer_liner_real_perforations',x1,xe,b['outer_liner_outer_radius_m'],b['outer_liner_inner_radius_m'],N,m['liner'],c['04_combustor']),'combustor'),
      'inner':add(tube('Combustor_inner_liner_real_perforations',x1,xe,b['inner_liner_outer_radius_m'],b['inner_liner_inner_radius_m'],N,m['liner'],c['04_combustor']),'combustor'),
      'dome':add(tube('Combustor_dome_real_perforations',x0,x1,b['outer_liner_outer_radius_m'],b['inner_liner_inner_radius_m'],N,m['liner'],c['04_combustor']),'combustor')}
    holes=[]
    for surface,target in liners.items():
        cuts=[]
        for row in b['hole_rows']:
            if row['surface']!=surface:continue
            for j in range(row['count']):
                theta=math.radians(row['phase_deg']+360*j/row['count']);co,si=math.cos(theta),math.sin(theta);rad=row['diameter_m']/2
                if surface=='dome':
                    radius=row['center_radius_m'];start=(x0-wt,radius*co,radius*si);end=(x1+wt,radius*co,radius*si)
                else:
                    radius0=b[surface+'_liner_inner_radius_m']-wt;radius1=b[surface+'_liner_outer_radius_m']+wt
                    start=(row['x_m'],radius0*co,radius0*si);end=(row['x_m'],radius1*co,radius1*si)
                cuts.append(rod('Airhole_cutter',start,end,rad,Nh));holes.append({'row':row['name'],'surface':surface,'zone':row['zone'],'x_m':row['x_m'],'phase_deg':math.degrees(theta),'diameter_m':row['diameter_m']})
        if cuts:boolean(target,combine_cutters(cuts,'Actual_'+surface+'_hole_cutters'))
        target['actual_boolean_air_holes']=True;target['air_hole_count']=sum(row['count'] for row in b['hole_rows'] if row['surface']==surface);target['swirler_or_flameholder']=False
    closure=b['aft_plenum_closure_thickness_m'];closures=[]
    for label,rlo,rhi in [('inner',ri,b['inner_liner_outer_radius_m']),('outer',b['outer_liner_inner_radius_m'],ro)]:
        o=add(tube('Conditional_aft_plenum_'+label+'_closure',xe-closure,xe,rhi,rlo,N,m['case'],c['04_combustor']),'combustor');o['seal_status']=b['aft_closure_status'];closures.append(o)
    injectors=[];inj=b['injectors']
    for j in range(inj['count']):
        theta=math.radians(inj['phase_deg']+360*j/inj['count']);y,z=inj['center_radius_m']*math.cos(theta),inj['center_radius_m']*math.sin(theta)
        o=tube('Fuel_injector_position_hollow_stem_'+str(j+1).zfill(2),inj['stem_x0_m'],inj['tip_x_m'],inj['stem_outer_radius_m'],inj['stem_inner_radius_m'],Nh,m['fuel'],c['05_fuel_positions']);o.location.y=y;o.location.z=z
        o['injector_status']='Position/hollow stem only; no atomizer, swirler or validated manifold';add(o,'fuel');injectors.append(o)
    ti=g['turbine_interface'];xA,xB=ti['x0_m'],ti['x1_m']
    for key,label,side in [('inlet_tip_radius_m','outer',1),('inlet_hub_radius_m','inner',-1)]:
        p0=ti[key];p1=ti['outlet_tip_radius_m' if label=='outer' else 'outlet_hub_radius_m']
        o=add(lathe('Turbine_interface_'+label+'_duct_BOUNDARY_ONLY',wall_polygon([[xA,p0],[xB,p1]],ti['wall_thickness_m'],side),N,m['hot'],c['06_hot_interface']),'hot_interface');o['aerodynamic_row_status']=ti['status']
    ex=g['exhaust'];ex_poly=wall_polygon(ex['inner_wall_xr_m'],ex['wall_thickness_m'],1);ex_poly[len(ex['inner_wall_xr_m'])][0]=ex['inner_wall_xr_m'][-1][0];ex_poly[-1][0]=ex['inner_wall_xr_m'][0][0]
    add(lathe('Conditional_fixed_area_exhaust_wall',ex_poly,N,m['hot'],c['07_exhaust']),'exhaust')
    center=ex['centerbody_xr_m'];add(lathe('Conditional_exhaust_centerbody',center+[[center[0][0],0]],N,m['hot'],c['07_exhaust']),'exhaust')
    hot_cavity_data=None;hot_cavity_rule=None
    # A stationary exhaust centerbody must not contain the rotating shaft.
    # The only added limits are DERIVED from the frozen shaft and same nominal
    # gap; no bearing, seal teeth or independently invented clearance is added.
    if sh['x1_m']>ti['x1_m']:
        body=next(o for o in parts if o.name=='Conditional_exhaust_centerbody');shaft=next(o for o in parts if o.name=='Common_shaft_conditional')
        hot_cavity_rule={'bore_radius_m':sh['radius_m']+cp['tip_clearance_m'],'bore_x0_m':ti['x1_m'],'bore_x1_m':sh['x1_m']+cp['tip_clearance_m'],'gap_source':'geometry.variants.'+a.variant+'.compressor.tip_clearance_m reused ONLY as unvalidated conditional assembly placeholder'}
        bore=tube('Temporary_derived_hotshaft_blind_bore',hot_cavity_rule['bore_x0_m'],hot_cavity_rule['bore_x1_m'],hot_cavity_rule['bore_radius_m'],0,N)
        src=scratch/(a.variant+'_centerbody_bore_input.json');dest=scratch/(a.variant+'_centerbody_bore_output.json');src.write_text(json.dumps({'parameters_sha256':sha,'centerbody':tri_rec(body),'shaft':tri_rec(shaft),'bore':tri_rec(bore),'derived_dimensions':hot_cavity_rule},separators=(',',':')))
        proc=subprocess.run([shutil.which('python'),str(Path(__file__).with_name('centerbody_bore_boolean.py')),str(src),str(dest)],capture_output=True,text=True)
        if proc.returncode:raise RuntimeError(proc.stdout+proc.stderr)
        res=json.loads(dest.read_text());dat=bpy.data.meshes.new(body.name+'_actual_shaft_bore');dat.from_pydata(res['body']['vertices_m'],[],res['body']['triangles']);dat.update();dat.materials.append(m['hot']);body.data=dat
        body['blind_shaft_bore_derived_from_frozen_values']=True;body['hot_shaft_clearance_unvalidated']=True;body['bore_derivation_json']=json.dumps(hot_cavity_rule)
        hot_cavity_data=res['air_cavity'];(out/'hot_shaft_cavity_audit.json').write_text(json.dumps(res['audit'],indent=2)+'\n');src.unlink();dest.unlink();bpy.data.objects.remove(bore,do_unlink=True)
    # Save physical360 BEFORE deriving any display cutaway.
    s['allowed_part_joins']='Shaft/hub/blade roots; shroud/diffuser housing joins; liner/aft closure joins. Assembly interference-free manufacturing fit NOT claimed.'
    full=out/(a.variant+'_physical_full360.blend');save(full,'physical_full360',parts,None if a.no_render else image/(a.variant+'_physical_full360.png'))
    rows=[audit(o) for o in parts]
    sections={'parameters_sha256':sha,'variant':a.variant,'numeric_units':'m','m_to_mm':1000,'sections':{'meridional_y0':section_segments(parts,1,0),'dome_mid':section_segments(parts,0,(x0+x1)/2),'outer_dilution_row':section_segments(parts,0,next(row['x_m'] for row in b['hole_rows'] if row['name']=='dilution_outer'))}}
    (out/'actual_mesh_sections.json').write_text(json.dumps(sections)+'\n')
    (out/'physical_build_audit.json').write_text(json.dumps({'parameters_sha256':sha,'source_sha256':d['baseline']['blend_sha256'],'variant':a.variant,'holes':holes,'meshes':rows,'all_positive_closed_solids':all(r['positive_closed_solid'] for r in rows),'dimensions_status':'conditional choices, not fabrication release','blade_loft':bladeconfig,'unresolved':d['geometry']['unresolved']},indent=2)+'\n')
    # Actual stationary core fluid: exact full-annulus envelope minus ALL metal
    # within it. Compressor rotating passages and turbine/NGV are OUTSIDE this domain.
    fluidcol=group('08_ACTUAL_STATIONARY_CORE_FLUID_FULL_ANNULUS')
    fluid=lathe('Fluid_core_actual_metal_subtracted',diff['fluid_polygon_xr_m'],N,m['fluid'],fluidcol,role='fluid_full360')
    ext=tube('Temporary_combustor_envelope',x0,xe,ro,ri,N,m['fluid'],fluidcol,role='fluid_full360')
    boolean(fluid,ext,'UNION')
    before=audit(fluid);additional_envelopes=[]
    if cavity:
        cavity_envelope=lathe('Temporary_actual_backface_cavity_envelope',cavity['cavity_envelope_polygon_xr_m'],N,m['fluid'],fluidcol,'fluid_full360')
        additional_envelopes.append(cavity_envelope)
    def triangle_record(obj):
        obj.data.calc_loop_triangles()
        return {'name':obj.name,'vertices_m':[list(obj.matrix_world@v.co) for v in obj.data.vertices],'triangles':[list(t.vertices) for t in obj.data.loop_triangles]}
    records=[triangle_record(o) for o in parts]
    # Fuel lumens are a separate liquid domain; exclude solid stem OD cylinders.
    for original in injectors:
        pp=original.location;rodobj=rod('Liquid_lumen_and_stem_exclusion',(inj['stem_x0_m'],pp.y,pp.z),(inj['tip_x_m'],pp.y,pp.z),inj['stem_outer_radius_m'],Nh)
        records.append(triangle_record(rodobj));bpy.data.objects.remove(rodobj,do_unlink=True)
    scratch=ROOT/'qa'/'boolean_work';scratch.mkdir(exist_ok=True)
    infile=scratch/(a.variant+'_input.json');outfile=scratch/(a.variant+'_output.json')
    infile.write_text(json.dumps({'parameters_sha256':sha,'envelope':triangle_record(fluid),'additional_envelopes':[triangle_record(o) for o in additional_envelopes],'metal':records},separators=(',',':')))
    worker=Path(__file__).with_name('solid_boolean.py')
    execution=subprocess.run([shutil.which('python'),str(worker),str(infile),str(outfile)],capture_output=True,text=True)
    (out/'solid_boolean_worker.log').write_text(execution.stdout+execution.stderr)
    if execution.returncode:raise RuntimeError(execution.stdout+execution.stderr)
    result=json.loads(outfile.read_text());name=fluid.name;bpy.data.objects.remove(fluid,do_unlink=True)
    for obj in additional_envelopes:bpy.data.objects.remove(obj,do_unlink=True)
    dat=bpy.data.meshes.new(name+'_mesh');dat.from_pydata(result['vertices_m'],[],result['triangles']);dat.update()
    fluid=bpy.data.objects.new(name,dat);fluidcol.objects.link(fluid);dat.materials.append(m['fluid']);fluid['model_role']='fluid_full360';fluid['geometry_units']='m'
    subtract=[row['name'] for row in records];steps=[result['audit']]
    (out/'robust_solid_boolean_audit.json').write_text(json.dumps(result['audit'],indent=2)+'\n')
    # Large reconstruction intermediates are reproducible from the saved source
    # meshes and retained hash; keep the compact audit in the deliverable.
    infile.unlink();outfile.unlink()
    fluid['domain_scope']='Stationary radial compressor outlet→diffuser/return/plenum→actual dome/liner holes→combustor exit; no rotating passages, chemistry, NGV or turbine domain'
    fluid['construction']='Full-annulus frozen meridional envelope plus combustor enclosure minus robust union of every candidate solid and separate liquid-fuel lumen; manifold3d3.5.1'
    fluid['wall_roles']='Actual enclosing metal plus declared computational caps: radial inlet at r2, gas outlet annulus at liner end, and UNRESOLVED shaft-seal port of explicitly included backface cavity. This port is not a metal seal.'
    if cavity:
        fluid['backface_cavity_included']=True;fluid['shaft_seal_port_physical_wall']=False;fluid['shaft_seal_interface_json']=json.dumps(cavity['seal_interface']);fluid['cavity_loss_scope']='Added cavity losses/leakage not represented by C component CFD or validated by A assumed2% overboard leak'
    after=audit(fluid)
    (out/'fluid_build_audit.json').write_text(json.dumps({'parameters_sha256':sha,'base_envelope_before_explicit_cavity_and_metal_subtraction':before,'after_metal_subtraction':after,'subtracted_metal_objects':subtract,'boolean_steps':steps,'enclosing_walls_already_in_envelope':['Diffuser_return_front_outer_wall','Diffuser_return_back_inner_wall','Inner_plenum_pressure_wall','Outer_plenum_pressure_wall / packaging case'],'scope':fluid['domain_scope'],'CFD_mesh_status':'Geometry only; full360 perforated domain is NOT claimed as the reduced-order or OpenFOAM mesh used by C'},indent=2)+'\n')
    fluidparts=[fluid]
    if hot_cavity_data:
        dat=bpy.data.meshes.new('Fluid_hot_centerbody_shaft_clearance_cavity_mesh');dat.from_pydata(hot_cavity_data['vertices_m'],[],hot_cavity_data['triangles']);dat.update();dat.materials.append(m['fluid']);hot=bpy.data.objects.new('Fluid_hot_centerbody_shaft_clearance_cavity',dat);fluidcol.objects.link(hot)
        hot['domain_scope']='Separate actual blind-bore minus rotating-shaft air cavity, outside C stationary core CFD';hot['model_role']='fluid_full360';hot['support_seal_status']='UNRESOLVED; upstream annular interface computational cap only, not a physical seal';hot['derived_dimensions_json']=json.dumps(hot_cavity_rule);fluidparts.append(hot)
    for o in parts:o.hide_render=True;o.hide_viewport=True
    save(out/(a.variant+'_fluid_full_annulus.blend'),'fluid_full360',fluidparts,None if a.no_render else image/(a.variant+'_fluid_full_annulus.png'))
    # Remove physical meshes from fluid file so roles remain unambiguous on reopen.
    for o in parts:bpy.data.objects.remove(o,do_unlink=True)
    s['model_role']='fluid_full360';bpy.ops.wm.save_as_mainfile(filepath=str(out/(a.variant+'_fluid_full_annulus.blend')))
    # Derive a separately tagged display cutaway in its own process; the source
    # full360 file remains unchanged. Robust backend avoids Blender's coincident
    # cut-plane failures on the tight inner return-wall offset.
    command=['/usr/bin/blender','-b','-t','2','--python-exit-code','1','--python',str(Path(__file__).with_name('derive_cutaway.py')),'--','--variant',a.variant]
    proc=subprocess.run(command,capture_output=True,text=True);(out/'derive_cutaway.log').write_text(proc.stdout+proc.stderr)
    if proc.returncode:raise RuntimeError(proc.stdout+proc.stderr)
    print('C5_GEOMETRY_BUILT',a.variant,sha,'physical',len(rows),'holes',len(holes),'physical_closed',all(r['positive_closed_solid'] for r in rows),'fluid_closed',after['positive_closed_solid'])

if __name__=='__main__':main()
