"""Fresh STEP checks for the expressly non-operating cold geometry review."""
from pathlib import Path
import json,math
import numpy as np
import cadquery as cq
from pypdf import PdfReader

B=Path(__file__).resolve().parent;P=B/'ubi_cold_review_pack'
meta=json.loads((P/'source_vs_designer_parameters.json').read_text())
VOLUME_INTEGRATION_TOL=1e-8
shapes={};partchecks=[];default_part_volumes=[]
for part in meta['parts']:
    file=P/'STEP'/(part['part_id']+'_'+part['name']+'.step')
    s=cq.importers.importStep(str(file)).val();assert s.isValid() and len(s.Solids())==1 and s.Volume()>0
    shapes[part['part_id']]=s;b=s.BoundingBox();default_part_volumes.append(s.Volume())
    volume=s.Volume(VOLUME_INTEGRATION_TOL)
    part.update(envelope_mm=[b.xlen,b.ylen,b.zlen],bounds_min_mm=[b.xmin,b.ymin,b.zmin],bounds_max_mm=[b.xmax,b.ymax,b.zmax],volume_mm3=volume,nominal_mass_kg_at7850=volume*7.85e-6)
    partchecks.append({'part_id':part['part_id'],'valid_solid':True,'bounds_min_mm':part['bounds_min_mm'],'bounds_max_mm':part['bounds_max_mm']})
s=cq.importers.importStep(str(P/'STEP/UBI_COLD_REVIEW_named_assembly.step')).val()
assert s.isValid() and len(s.Solids())==7
b=s.BoundingBox();size=[b.xlen,b.ylen,b.zlen]
assert all(abs(x-y)<1e-5 for x,y in zip(size,[1158,176.8,120.6]))
part_volume=sum(p['volume_mm3'] for p in meta['parts'])
assembly_volume=s.Volume(VOLUME_INTEGRATION_TOL)
volume_difference=assembly_volume-part_volume
assert abs(volume_difference)<1e-4
volume_integration={'OCC_adaptive_integration_tolerance':VOLUME_INTEGRATION_TOL,'assembly_volume_mm3':assembly_volume,'sum_of_individual_part_volumes_mm3':part_volume,'difference_mm3':volume_difference,'relative_difference':abs(volume_difference)/part_volume,'default_integration_difference_mm3':s.Volume()-sum(default_part_volumes),'interpretation':'Default OCC integration had a numerical quadrature difference; accurate integration of the unchanged saved STEP agrees.'}
overlaps=[]
ids=list(shapes)
for i,pid in enumerate(ids):
    for qid in ids[i+1:]:
        v=shapes[pid].intersect(shapes[qid]).Volume(VOLUME_INTEGRATION_TOL)
        assert v<1e-4,(pid,qid,v)
        overlaps.append({'parts':[pid,qid],'interference_volume_mm3':v})
raw=cq.importers.importStep(str(P/'STEP/B4_RAW_UNPERFORATED_REFERENCE.step')).val()
assert raw.isValid() and raw.Volume()>shapes['R01'].Volume()
curve=np.loadtxt(P/'CALCULATED_PORT_3D_CURVE_REVIEW_ONLY.csv',delimiter=',',skiprows=1)
C=np.asarray(meta['port_axis_point_C_mm']);u=np.asarray(meta['port_axis_outward_unit'])
error_cone=max(abs(math.hypot(p[1],p[2])-(60.3-30.15*p[0]/274)) for p in curve)
error_pipe=max(abs(np.linalg.norm((p-C)-np.dot(p-C,u)*u)-23.2) for p in curve)
assert max(error_cone,error_pipe)<1e-8
wall_crossing=[]
for ss in [-.3,-1,-2,-3]:
    p=C+ss*u
    assert raw.isInside(cq.Vector(*p),1e-7)
    assert not shapes['R01'].isInside(cq.Vector(*p),1e-7)
    wall_crossing.append({'axis_s_mm':ss,'point_mm':p.tolist(),'raw_shell_material':True,'cut_shell_material':False})
joint_bore_notes=[
    {'joint':'R04 cap / R01 cone at x0','outer_OD_mm':120.6,'cap_inner_OD_mm':2*math.sqrt((128.703-2)**2-(128.703-15)**2),'cone_inner_OD_mm':120.6-4*math.hypot(1,30.15/274),'status':'Bore/rim edges do not fully align; cap profile is a new review choice, not released weld preparation.'},
    {'joint':'R01 cone / R05 tail at x274','outer_OD_mm':60.3,'cone_inner_OD_mm':60.3-4*math.hypot(1,30.15/274),'tail_inner_OD_mm':56.3,'status':'Normal cone thickness produces a small radial step at square axial end.'},
    {'joint':'R03 inlet / R06 admission flare','outer_OD_mm':46.4,'inlet_inner_OD_mm':42.4,'flare_inner_OD_mm':46.4-4*math.hypot(1,13.3/30),'status':'Inner edges differ; normal-wall cone and cylindrical wall share OD only.'},
    {'joint':'R05 tail / R07 exhaust flare','outer_OD_mm':60.3,'tail_inner_OD_mm':56.3,'flare_inner_OD_mm':60.3-4*math.hypot(1,12.35/63),'status':'Inner edges differ; no welding/edge-preparation compliance claim.'},
    {'joint':'R01 cone / R02 branch saddle','status':'External saddle trimmed to cone OD and hole cut by branch OD. Intended edge-contact joining geometry; weld fit/preparation not released.'},
    {'joint':'R02 branch / R03 straight miter','status':'Equal OD/wall miter on one common plane; nominal interface, no process allowance.'}
]
r=PdfReader(P/'DRAWINGS/UBI_cold_geometry_review.pdf');assert len(r.pages)==1
box=r.pages[0].mediabox;assert abs(float(box.width)*25.4/72-420)<1e-6 and abs(float(box.height)*25.4/72-297)<1e-6
assert meta['operating_engine_complete'] is False
assert any(p['status']=='DESIGNER_SELECTED' for p in meta['parameters'])
check={'fresh_STEP_valid_solid_count':7,'fresh_STEP_envelope_mm':size,'volume_integration_audit':volume_integration,'all21_pairwise_interference_checks_pass':True,'pairwise_interference':overlaps,'raw_cone_and_cut_cone_distinct':True,'port_curve_cone_max_residual_mm':error_cone,'port_curve_cylinder_max_residual_mm':error_pipe,'port_through_shell_axis_samples':wall_crossing,'joint_inner_edge_alignment_notes':joint_bore_notes,'source_and_designer_choices_explicit':True,'PDF_A3_pass':True,'review_only':True,'pass':True}
meta['fresh_export_verification']=check;meta['mass_estimate']={'density_assumption_kg_m3':7850,'all_seven_cold_shapes_kg':sum(p['nominal_mass_kg_at7850'] for p in meta['parts']),'scope':'Chosen cold metal geometry only; welding/fittings/fuel/ignition/engine mounts not included.'}
(P/'source_vs_designer_parameters.json').write_text(json.dumps(meta,indent=2),encoding='utf8')
(P/'fresh_export_verification.json').write_text(json.dumps(check,indent=2),encoding='utf8')
print('COLD_REVIEW_FRESH_VERIFICATION_PASS',json.dumps({'solid_count':7,'bounds_mm':size,'volume_integration_audit':volume_integration,'port_residual_mm':[error_cone,error_pipe],'cold_metal_mass_kg_at7850':meta['mass_estimate']['all_seven_cold_shapes_kg'],'interference_pairs':21,'scope':meta['scope']}))
