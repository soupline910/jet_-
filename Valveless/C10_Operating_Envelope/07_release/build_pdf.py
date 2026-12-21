#!/usr/bin/env python3
"""Build a readable Korean summary from the reviewed root Markdown, embed fonts."""
from pathlib import Path
import hashlib, html, json, re, shutil
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont as FTFont
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak
import pymupdf

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'07_release'; ASSET=OUT/'assets';ASSET.mkdir(exist_ok=True)
SOURCE=ROOT/'REPORT_KO.md'
body=SOURCE.read_text()
chars=set(map(ord,body))|set(range(32,127))|set(map(ord,'쪽 C10 유량·후압·열·접속 검토 요약 • ±°×≤≥→−–…απ√Δμ'))
src=FTFont('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',fontNumber=1)
cmap={cp:n for cp,n in src.getBestCmap().items() if cp in chars}
missing=sorted(chars-set(cmap)-{9,10,13})
if missing:raise RuntimeError('Missing font glyphs '+repr(missing))
order=['.notdef']+sorted(set(cmap.values())-{'.notdef'});gs=src.getGlyphSet();glyphs={}
for n in order:
 pen=TTGlyphPen(None);gs[n].draw(Cu2QuPen(pen,max_err=.7,reverse_direction=True));glyphs[n]=pen.glyph()
fb=FontBuilder(src['head'].unitsPerEm,isTTF=True);fb.setupGlyphOrder(order);fb.setupCharacterMap(cmap);fb.setupGlyf(glyphs)
fb.setupHorizontalMetrics({n:src['hmtx'].metrics[n] for n in order})
fb.setupHorizontalHeader(ascent=src['hhea'].ascent,descent=src['hhea'].descent)
fb.setupNameTable({'familyName':'Noto Sans KR C10','styleName':'Regular','uniqueFontIdentifier':'C10 Noto KR subset','fullName':'Noto Sans KR C10','psName':'NotoSansKRC10'})
fb.setupOS2(sTypoAscender=src['OS/2'].sTypoAscender,sTypoDescender=src['OS/2'].sTypoDescender,usWinAscent=src['OS/2'].usWinAscent,usWinDescent=src['OS/2'].usWinDescent)
fb.setupPost();fb.setupMaxp();font=ASSET/'NotoSansKRC10.ttf';fb.save(font)
shutil.copyfile('/usr/share/doc/fonts-noto-cjk/copyright',ASSET/'FONT_LICENSE.txt')
pdfmetrics.registerFont(TTFont('C10KR',str(font)))
W,H=A4;contentW=W-84
styles={'p':ParagraphStyle('p',fontName='C10KR',fontSize=9.3,leading=14.7,spaceAfter=7,wordWrap='CJK',textColor=colors.HexColor('#203344')),
 'h1':ParagraphStyle('h1',fontName='C10KR',fontSize=21,leading=28,spaceAfter=15,wordWrap='CJK',textColor=colors.HexColor('#102737')),
 'h2':ParagraphStyle('h2',fontName='C10KR',fontSize=13,leading=18,spaceBefore=15,spaceAfter=8,keepWithNext=True,wordWrap='CJK'),
 'h3':ParagraphStyle('h3',fontName='C10KR',fontSize=10.5,leading=16,spaceBefore=10,spaceAfter=6,keepWithNext=True,wordWrap='CJK'),
 'cell':ParagraphStyle('cell',fontName='C10KR',fontSize=7.7,leading=11.7,wordWrap='CJK')}
def inline(s):
 s=s.replace('**','').replace('`','')
 parts=[];cursor=0
 for m in re.finditer(r'\[([^\]]+)\]\(([^)]+)\)',s):
  parts.append(html.escape(s[cursor:m.start()]))
  label=html.escape(m.group(1));target=m.group(2)
  parts.append('<link href="'+html.escape(target,quote=True)+'" color="#156e8d">'+label+'</link>' if target.startswith(('https://','http://')) else label)
  cursor=m.end()
 parts.append(html.escape(s[cursor:]))
 return ''.join(parts)
story=[];lines=body.splitlines();i=0
while i<len(lines):
 s=lines[i].strip()
 if not s:i+=1;continue
 if s=='<!-- PAGEBREAK -->':story.append(PageBreak());i+=1;continue
 img=re.fullmatch(r'!\[([^\]]*)\]\(([^)]+)\)',s)
 if img:
  f=(ROOT/img.group(2)).resolve()
  from PIL import Image as PILImage
  with PILImage.open(f) as im:iw,ih=im.size
  scale=min(contentW/iw,490/ih)
  story.extend([Image(str(f),width=iw*scale,height=ih*scale),Spacer(1,6),Paragraph(inline(img.group(1)),styles['cell']),Spacer(1,8)])
  i+=1;continue
 if s.startswith('|'):
  rows=[]
  while i<len(lines) and lines[i].strip().startswith('|'):
   row=[x.strip() for x in lines[i].strip().strip('|').split('|')];i+=1
   if all(re.fullmatch(r':?-+:?',x) for x in row):continue
   rows.append([Paragraph(inline(x),styles['cell']) for x in row])
  n=len(rows[0]);table=Table(rows,colWidths=[contentW/n]*n,repeatRows=1,hAlign='LEFT')
  table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#dce9ed')),('VALIGN',(0,0),(-1,-1),'TOP'),('GRID',(0,0),(-1,-1),.35,colors.HexColor('#bdcdd3')),('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),6),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6)]));story.extend([table,Spacer(1,9)]);continue
 if s.startswith('#'):
  level=len(s)-len(s.lstrip('#'));story.append(Paragraph(inline(s.lstrip('# ')),styles['h'+str(min(3,level))]));i+=1;continue
 if s.startswith('- '):s='• '+s[2:]
 story.append(Paragraph(inline(s),styles['p']));i+=1
def page(canvas,doc):
 canvas.setFont('C10KR',8);canvas.setFillColor(colors.HexColor('#536875'))
 canvas.drawString(42,25,'C10 유량·후압·열·접속 검토 요약');canvas.drawRightString(W-42,25,str(doc.page)+' 쪽')
pdf=OUT/'C10_Operating_Envelope_KO.pdf'
SimpleDocTemplate(str(pdf),pagesize=A4,leftMargin=42,rightMargin=42,topMargin=42,bottomMargin=44,title='C10 무밸브 엔진 유량·후압·열·접속 검토',author='rocket-planer C10 engineering team').build(story,onFirstPage=page,onLaterPages=page)
doc=pymupdf.open(pdf);pre=OUT/'previews';pre.mkdir(exist_ok=True)
overflow=[];korean=0
for j,p in enumerate(doc):
 for b in p.get_text('dict')['blocks']:
  if b['type']!=0:continue
  for line in b['lines']:
   for span in line['spans']:
    x0,y0,x1,y1=span['bbox']
    if x0<20 or y0<10 or x1>W-20 or y1>H-10:overflow.append({'page':j+1,'text':span['text'],'bbox':span['bbox']})
    korean+=sum('\uac00'<=c<='\ud7a3' for c in span['text'])
 p.get_pixmap(matrix=pymupdf.Matrix(1.3,1.3)).save(pre/f'{j+1:02}.png')
receipt={'pages':len(doc),'Korean_glyphs_extracted':korean,'out_of_page_text':overflow,'source_sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),'pdf_sha256':hashlib.sha256(pdf.read_bytes()).hexdigest(),'font_sha256':hashlib.sha256(font.read_bytes()).hexdigest(),'missing_glyphs':missing,'generated_bullet_glyph_in_subset':0x2022 in cmap,'external_PDF_links':sum(len(p.get_links()) for p in doc),'text_checks_pass':korean>500 and not overflow and 0x2022 in cmap,'not_checked':'external URL access, actual physical results, font curve fidelity versus source'}
(OUT/'pdf_verification.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n');print(json.dumps(receipt,ensure_ascii=False));assert receipt['text_checks_pass']
