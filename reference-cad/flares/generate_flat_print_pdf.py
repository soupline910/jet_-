"""A4 actual-size flat print sheets, with a 100 mm physical scale check."""
from pathlib import Path
import math,json
from reportlab.pdfgen import canvas
from reportlab.lib.units import mm
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import source_shell_pipeline as shell

B=Path(__file__).resolve().parent
P=B/'ubi_flare_pack'
inputs=json.loads((B/'ubi_verified_flare_parts.json').read_text())['parts']
out=P/'UBI_B2_B3_flat_print_1to1.pdf'
c=canvas.Canvas(str(out),pagesize=A4)
pdfmetrics.registerFont(TTFont('PrintSans','/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'))
pdfmetrics.registerFont(TTFont('PrintSansBold','/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'))
c.setTitle('UBI B2/B3 original-source and calculated-neutral flat patterns — 1:1 mm')
c.setAuthor('Source-driven CAD compilation; original source: UBI Santos 2024')
manifest=[]
for raw in inputs:
    part=shell.validate_part(raw);calc=shell.calculate_development(part)
    source=raw['source_flat_pattern']
    versions=[('ORIGINAL SOURCE — quoted sector',source['inner_radius_mm'],source['outer_radius_mm'],source['included_angle_deg']),('CALCULATED NEUTRAL — mid-wall t=2',calc['sector_inner_radius_mm'],calc['sector_outer_radius_mm'],calc['sector_angle_deg'])]
    for name,ri,ro,angle in versions:
        theta=math.radians(angle)
        flat=shell._flat_geometry({'pattern_type':'annular_sector','sector_inner_radius_mm':ri,'sector_outer_radius_mm':ro,'sector_angle_rad':theta})
        assert flat['height']<246 and flat['width']<180
        xoffset=(210-flat['width'])/2;yoffset=20
        cx,cy=flat['center'];cx+=xoffset;cy+=yoffset
        c.setFont('PrintSansBold',12);c.drawString(15*mm,285*mm,raw['part_id']+'  '+raw['name'])
        c.setFont('PrintSansBold',9);c.drawString(15*mm,278*mm,name)
        c.setFont('PrintSans',8);c.drawString(15*mm,272*mm,f'R inner {ri:.6f} mm / R outer {ro:.6f} mm / Angle {angle:.6f} deg')
        c.drawString(15*mm,267*mm,'Print ACTUAL SIZE / 100%. Disable Fit / Shrink. Never mix the two flat definitions.')
        p=c.beginPath()
        x=cx+ro*math.cos(-theta/2);y=cy+ro*math.sin(-theta/2)
        p.moveTo(x*mm,y*mm)
        pieces=math.ceil(angle/22.5)
        for i in range(pieces):p.arcTo((cx-ro)*mm,(cy-ro)*mm,(cx+ro)*mm,(cy+ro)*mm,startAng=-angle/2+i*angle/pieces,extent=angle/pieces)
        p.lineTo((cx+ri*math.cos(theta/2))*mm,(cy+ri*math.sin(theta/2))*mm)
        for i in range(pieces):p.arcTo((cx-ri)*mm,(cy-ri)*mm,(cx+ri)*mm,(cy+ri)*mm,startAng=angle/2-i*angle/pieces,extent=-angle/pieces)
        p.close()
        c.setLineWidth(.18*mm);c.drawPath(p,stroke=1,fill=0)
        c.setLineWidth(.25*mm);c.line(15*mm,12*mm,115*mm,12*mm)
        for x in [15,115]:c.line(x*mm,10*mm,x*mm,14*mm)
        c.setFont('PrintSansBold',8);c.drawString(120*mm,11*mm,'100 mm SCALE CHECK')
        c.setFont('PrintSans',7);c.drawString(15*mm,5*mm,'Geometric blank only; forming basis / seam / trim / kerf / weld compensation require review.')
        manifest.append({'part_id':raw['part_id'],'flat_definition':name,'page':len(manifest)+1,'sheet_mm':[210,297],'one_pdf_point_mm':25.4/72,'physical_scale_marker_mm':100,'flat_size_mm':[flat['width'],flat['height']],'placement_mm':[xoffset,yoffset],'paper_scale':'1:1','source_page':raw['source_figure_or_page']})
        c.showPage()
c.save()
(P/'flat_print_1to1_audit.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
print('FOUR_ACTUAL_SIZE_FLAT_PRINT_PAGES_CREATED',str(out))
