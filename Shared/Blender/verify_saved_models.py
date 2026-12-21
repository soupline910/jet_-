"""Fresh reopen verification: Blender files, world mesh bounds and component geometry."""
import bpy, os, json, math, sys
from mathutils import Vector
P=os.path.dirname(os.path.abspath(__file__))
if P not in sys.path:
    sys.path.insert(0, P)
from concept_paths import engine_path
A=json.load(open(os.path.join(P,'dimensions_audit.json')))

def bounds(obs):
    v=[o.matrix_world@Vector(p) for o in obs for p in o.bound_box]
    return [max(p[i] for p in v)-min(p[i] for p in v) for i in range(3)]

def radius(o,y,z):
    return max(math.hypot((o.matrix_world@v.co).y-y,(o.matrix_world@v.co).z-z) for v in o.data.vertices)

for stem,d in A.items():
    bpy.ops.wm.open_mainfile(filepath=engine_path(stem,'.blend'))
    bpy.context.view_layer.update()
    s=bpy.context.scene
    objects=[o for o in s.objects if o.type=='MESH' and not o.get('excluded_from_engine_envelope')]
    actual=bounds(objects)
    assert all(abs(x-y)<.01 for x,y in zip(actual,d['target_envelope_mm'])),(stem,actual)
    assert s['scope']=='CONCEPT ONLY / NOT FOR FABRICATION'
    assert abs(s.unit_settings.scale_length-.001)<1e-8
    assert all(o['scope']==s['scope'] for o in objects)
    check={'saved_mesh_envelope_mm':actual,'all_engine_components_scope_tagged':True,'unit_scale_pass':True}
    if stem.startswith('01'):
        c=bpy.data.objects['Chamber_OD120_L300_cutaway']
        check.update(chamber_OD_mm=2*radius(c,-90,200),chamber_axial_mm=bounds([c])[0],inlet_OD_mm=2*radius(bpy.data.objects['Small_inlet_OD45_EXIT_PLUS_X'],-90,200),tail_OD_mm=2*radius(bpy.data.objects['Long_tail_OD65_EXIT_PLUS_X'],90,200))
        assert abs(check['chamber_OD_mm']-120)<.01 and abs(check['chamber_axial_mm']-300)<.01
        assert abs(check['inlet_OD_mm']-45)<.01 and abs(check['tail_OD_mm']-65)<.01
    elif stem.startswith('02'):
        c=bpy.data.objects['Chamber_OD110_L260_cutaway']
        check.update(chamber_OD_mm=2*radius(c,0,185),chamber_axial_mm=bounds([c])[0],tail_OD_mm=2*radius(bpy.data.objects['Tail_OD65'],0,185),cassette_face_mm=bounds(list(bpy.data.collections['03_REMOVABLE_SYMBOLIC_VALVE_CASSETTE'].objects))[1:])
        assert abs(check['chamber_OD_mm']-110)<.01 and abs(check['chamber_axial_mm']-260)<.01
        assert abs(check['tail_OD_mm']-65)<.01
        assert all(abs(x-120)<.01 for x in check['cassette_face_mm'])
    else:
        shaft=bpy.data.objects['Common_shaft_LINKS_COMPRESSOR_TO_TURBINE']
        check.update(centrifugal_backplate_OD_mm=2*radius(bpy.data.objects['Centrifugal_impeller_backplate_D140'],0,90),turbine_tip_OD_mm=max(2*radius(o,0,90) for o in objects if o.name.startswith('Turbine_symbolic_non-aerodynamic')),common_shaft_axial_extent_mm=[min((shaft.matrix_world@v.co).x for v in shaft.data.vertices),max((shaft.matrix_world@v.co).x for v in shaft.data.vertices)],radial_swept_impeller_blade_count=sum(o.name.startswith('Centrifugal_radial_swept_symbolic_blade_') for o in objects),radial_diffuser_and_return_path_present=all(name in bpy.data.objects for name in ['Radial_diffuser_front_shroud','Radial_diffuser_back_shroud','Radial_diffuser_return_path_outer','Radial_diffuser_return_path_inner']),perforated_dome_present='Annular_combustor_perforated_dome' in bpy.data.objects,connected_hollow_fuel_network_present='Fuel_connected_manifold_branches_and_inlet' in bpy.data.objects)
        assert abs(check['centrifugal_backplate_OD_mm']-140)<.01 and abs(check['turbine_tip_OD_mm']-120)<.01
        assert check['radial_swept_impeller_blade_count']==12 and check['radial_diffuser_and_return_path_present']
        assert check['perforated_dome_present'] and check['connected_hollow_fuel_network_present']
        assert 'Radial_diffuser_annulus' not in bpy.data.objects and 'Annular_combustor_inlet_ring' not in bpy.data.objects
        assert check['common_shaft_axial_extent_mm'][0]<=80 and check['common_shaft_axial_extent_mm'][1]>=460
    check['pass']=True
    d['fresh_saved_file_verification']=check
    print('VERIFIED_SAVED_FILE',stem,json.dumps(check))

with open(os.path.join(P,'dimensions_audit.json'),'w') as f:json.dump(A,f,indent=2)
print('FRESH_REOPEN_AND_COMPONENT_CHECKS_PASS')
