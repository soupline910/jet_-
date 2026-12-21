"""Verify exported frame geometry, units and drawing page size by fresh reimport."""
from pathlib import Path
import json,math
import cadquery as cq
import ezdxf
from pypdf import PdfReader

P=Path(__file__).resolve().parent/'frame_pack'
a=json.loads((P/'frame_dimensions_audit.json').read_text())
checks={}
s=cq.importers.importStep(str(P/'STEP/F000_named_assembly.step')).val()
b=s.BoundingBox();size=[b.xlen,b.ylen,b.zlen]
assert s.isValid() and len(s.Solids())==5
assert all(abs(x-y)<1e-5 for x,y in zip(size,[1500,500,30]))
assert abs(s.Volume()-sum(p['volume_mm3'] for p in a['parts']))<1e-4
checks.update(saved_step_valid=True,solid_count=5,saved_step_envelope_mm=size,saved_step_volume_mm3=s.Volume())
for p in a['parts']:
    s=cq.importers.importStep(str(P/'STEP'/(p['part_id']+'_'+p['name']+'.step'))).val()
    assert s.isValid() and len(s.Solids())==1
    assert abs(s.Volume()-p['volume_mm3'])<1e-5
for i,p in enumerate(a['parts']):
    for q in a['parts'][i+1:]:
        s=cq.importers.importStep(str(P/'STEP'/(p['part_id']+'_'+p['name']+'.step'))).val()
        t=cq.importers.importStep(str(P/'STEP'/(q['part_id']+'_'+q['name']+'.step'))).val()
        assert s.intersect(t).Volume()<1e-6
checks['part_interference_volume_pass']=True
for f in (P/'DXF').glob('*.dxf'):
    d=ezdxf.readfile(f);assert d.units==4;assert not d.audit().errors
checks['all_DXF_units_mm_and_audit_pass']=True
r=PdfReader(str(P/'F000_frame_cut_fit_sheet.pdf'))
assert len(r.pages)==1
b=r.pages[0].mediabox;page_mm=[float(b.width)*25.4/72,float(b.height)*25.4/72]
assert all(abs(x-y)<1e-6 for x,y in zip(page_mm,[420,297]))
checks['PDF_A3_mm']=page_mm
assert len(a['joints'])==6 and sum(len(j['segments']) for j in a['joints'])==24
types=[s['type'] for j in a['joints'] for s in j['segments']]
assert types.count('vertical corner fillet')==8 and types.count('coplanar flush seam')==16
checks['six_interfaces_24_segments_16_flush_8_fillet']=True
a['fresh_export_verification']=checks
(P/'frame_dimensions_audit.json').write_text(json.dumps(a,indent=2),encoding='utf8')
print('FRESH_FRAME_EXPORT_VERIFICATION_PASS',json.dumps(checks))
