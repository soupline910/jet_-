#!/usr/bin/env python3
"""Check actual saved PDF text, image drawing and page bounds; no physics claim."""
import hashlib,json
from pathlib import Path
import fitz
ROOT=Path(__file__).resolve().parents[1];out=ROOT/'08_integration/pdf_check';out.mkdir(exist_ok=True)
pdf=ROOT/'DESIGN_REVIEW_KO.pdf';doc=fitz.open(pdf);text='\n'.join(p.get_text() for p in doc)
(out/'extracted_text.txt').write_text(text)
issues=[]
for i,page in enumerate(doc):
    for block in page.get_text('dict')['blocks']:
        if 'lines' not in block:continue
        x0,y0,x1,y1=block['bbox']
        if x0<-.5 or y0<-.5 or x1>page.rect.width+.5 or y1>page.rect.height+.5:
            issues.append(dict(page=i+1,bbox=list(block['bbox'])))
required={s:s in text for s in [ROOT.parent.name,'P5-R1','INSUFFICIENT','냉간','질량','SHA-256']}
for i in sorted(set([0,min(3,len(doc)-1),len(doc)-1])):
    doc[i].get_pixmap(matrix=fitz.Matrix(1.3,1.3)).save(out/f'page_{i+1:02}.png')
images=sum(len(p.get_image_info()) for p in doc)
result=dict(status='PASS' if not issues and all(required.values()) and images>=5 else 'FAIL',
    pages=len(doc),text_characters=len(text),required_text=required,out_of_page_text_blocks=issues,images_drawn=images,
    pdf_sha256=hashlib.sha256(pdf.read_bytes()).hexdigest(),scope='PDF typography/navigation artifact QA only; images inspected separately')
(out/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False))
raise SystemExit(result['status']!='PASS')
