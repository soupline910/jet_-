"""Freshly reimport the two cited flare STEP/DXF files and check print scale."""
from pathlib import Path
import json,math
import cadquery as cq
import ezdxf
from pypdf import PdfReader
from pypdf.generic import ContentStream
import source_shell_pipeline as shell

B=Path(__file__).resolve().parent;P=B/'ubi_flare_pack'
rawparts=json.loads((B/'ubi_verified_flare_parts.json').read_text())['parts'];checks=[]
for raw in rawparts:
    pid=raw['part_id'];spec=shell.validate_part(raw);calc=shell.calculate_development(spec)
    folder=P/'CALCULATED_NEUTRAL'/pid
    s=cq.importers.importStep(str(folder/(pid+'.step'))).val();assert s.isValid() and len(s.Solids())==1
    b=s.BoundingBox();assert abs(b.xlen-spec.length)<1e-5
    assert abs(b.ylen-max(raw['start_outer_diameter_mm'],raw['end_outer_diameter_mm']))<1e-5
    expected=math.pi*spec.length/3*(spec.outer_r0**2+spec.outer_r0*spec.outer_r1+spec.outer_r1**2-spec.inner_r0**2-spec.inner_r0*spec.inner_r1-spec.inner_r1**2)
    assert abs(s.Volume()-expected)<1e-4
    assert abs(spec.radial_offset/math.hypot(1,(spec.outer_r1-spec.outer_r0)/spec.length)-2)<1e-10
    meta=json.loads((folder/'metadata.json').read_text());assert meta['source_flat_pattern_applied'] is False
    for definition,path,ri,ro,angle in [
        ('original',P/'ORIGINAL_SOURCE'/pid/(pid+'_original_source_blank.dxf'),raw['source_flat_pattern']['inner_radius_mm'],raw['source_flat_pattern']['outer_radius_mm'],raw['source_flat_pattern']['included_angle_deg']),
        ('calculated',folder/(pid+'_flat.dxf'),calc['sector_inner_radius_mm'],calc['sector_outer_radius_mm'],calc['sector_angle_deg'])]:
        d=ezdxf.readfile(path);assert d.units==4 and not d.audit().errors
        m=d.modelspace();arcs=list(m.query('ARC'));lines=list(m.query('LINE'))
        assert len(arcs)==2 and len(lines)==2
        radii=sorted(a.dxf.radius for a in arcs)
        assert all(abs(x-y)<1e-9 for x,y in zip(radii,[ri,ro]))
        assert all(abs((a.dxf.end_angle-a.dxf.start_angle)%360-angle)<1e-8 for a in arcs)
    for name in [pid+'_sheet.pdf',pid+'_source_forming_comparison.pdf']:
        f=folder/name if name.endswith('_sheet.pdf') else P/'DRAWINGS'/name
        r=PdfReader(f);assert len(r.pages)==1
        box=r.pages[0].mediabox;assert abs(float(box.width)*25.4/72-420)<1e-6 and abs(float(box.height)*25.4/72-297)<1e-6
    checks.append({'part_id':pid,'STEP_valid':True,'saved_STEP_envelope_mm':[b.xlen,b.ylen,b.zlen],'normal_wall_mm':2,'original_source_DXF_exact_callouts':True,'calculated_DXF_exact_development':True,'PDF_A3_pass':True,'source_flat_not_applied_to_calculated':True})

reader=PdfReader(P/'UBI_B2_B3_flat_print_1to1.pdf');assert len(reader.pages)==4
for p in reader.pages:
    # ReportLab serializes PDF numeric operands to finite decimal precision.
    box=p.mediabox;assert abs(float(box.width)*25.4/72-210)<1e-4 and abs(float(box.height)*25.4/72-297)<1e-4
    stream=ContentStream(p.get_contents(),reader)
    last=None;found=False;first_path=[]
    for args,op in stream.operations:
        if op==b'm':last=list(map(float,args))
        if op==b'l' and last:
            dest=list(map(float,args))
            if abs(last[1]-12*72/25.4)<1e-4 and abs(dest[1]-last[1])<1e-4 and abs((dest[0]-last[0])*25.4/72-100)<1e-4:found=True
            last=dest
    assert found,'Missing exact physical 100 mm PDF marker'
    for args,op in stream.operations:
        if op in [b'm',b'l',b'c',b'h']:first_path.append(op)
        if op==b'S':break
    assert first_path.count(b'm')==1 and first_path.count(b'h')==1 and first_path.count(b'c')>=8,'Flat must be one closed sector contour'
result={'parts':checks,'print_PDF_pages':4,'print_scale_1to1_A4':True,'every_page_100mm_physical_marker_pass':True,'pass':True}
(P/'fresh_export_verification.json').write_text(json.dumps(result,indent=2),encoding='utf8')
print('FRESH_UBI_FLARE_PACK_VERIFICATION_PASS',json.dumps(result))
