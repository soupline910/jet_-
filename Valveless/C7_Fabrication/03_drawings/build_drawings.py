#!/usr/bin/env python3
"""Regenerate nominal C7 review drawings. Geometry is sourced only from master.

Dependencies: reportlab, ezdxf, fontTools, PyMuPDF, Pillow. No Blender/render farm.
Python coordinates and DXF coordinates are mm. Sheet drawing coordinates are mm.
"""
from __future__ import annotations

import base64
import csv
import hashlib
import html
import io
import json
import math
from pathlib import Path
import sys

import ezdxf
import fitz
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont as FTFont
from PIL import Image, ImageDraw, ImageFont
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MASTER_PATH = ROOT / '01_parameters/master.json'
EXPECTED_MASTER_SHA = '8ca402aa73bad6076f3a043d9ae8d182d15407c93b94ac2c8b6397743f480146'
MM = 72 / 25.4
BLACK = '#15232b'
BLUE = '#135b84'
GREEN = '#19705b'
ORANGE = '#a04a12'
GRAY = '#64717a'
PALE = '#eef3f6'
RED = '#9d2c29'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_csv(path):
    with Path(path).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def write_json(path, obj):
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def n(v, precision=3):
    if v is None:
        return 'HOLD'
    if isinstance(v, str):
        return v
    return f'{v:.{precision}f}'.rstrip('0').rstrip('.')


def pxy(r, angle):
    return (r * math.cos(angle), r * math.sin(angle))


def font_prepare():
    """Convert a local CFF CJK subset to embedded TrueType; no font download."""
    assets = HERE / 'assets'
    assets.mkdir(exist_ok=True)
    out = assets / 'NotoSansKR_EngineeringSubset.ttf'
    source = Path('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc')
    text = Path(__file__).read_text(encoding='utf-8')
    for path in [MASTER_PATH, *sorted((ROOT / '04_manufacturing').glob('*.csv'))]:
        text += path.read_text(encoding='utf-8-sig')
    chars = set(map(ord, text)) | set(range(32, 127)) | set(map(ord, '±°Ø×≤≥→−–…απ√Δμ'))
    key = hashlib.sha256(''.join(map(chr, sorted(chars))).encode()).hexdigest()
    cache = assets / 'font_subset_key.txt'
    if not out.exists() or not cache.exists() or cache.read_text() != key:
        src = FTFont(source, fontNumber=1)
        cmap = {cp: name for cp, name in src.getBestCmap().items() if cp in chars}
        order = ['.notdef'] + sorted(set(cmap.values()) - {'.notdef'})
        glyphset = src.getGlyphSet()
        glyphs = {}
        for name in order:
            pen = TTGlyphPen(None)
            glyphset[name].draw(Cu2QuPen(pen, max_err=0.7, reverse_direction=True))
            glyphs[name] = pen.glyph()
        fb = FontBuilder(src['head'].unitsPerEm, isTTF=True)
        fb.setupGlyphOrder(order)
        fb.setupCharacterMap(cmap)
        fb.setupGlyf(glyphs)
        fb.setupHorizontalMetrics({name: src['hmtx'].metrics[name] for name in order})
        fb.setupHorizontalHeader(ascent=src['hhea'].ascent, descent=src['hhea'].descent)
        fb.setupNameTable({'familyName': 'Noto Sans KR Engineering', 'styleName': 'Regular',
                           'uniqueFontIdentifier': 'C7 Noto CJK KR subset',
                           'fullName': 'Noto Sans KR Engineering', 'psName': 'NotoSansKREngineering'})
        fb.setupOS2(sTypoAscender=src['OS/2'].sTypoAscender,
                    sTypoDescender=src['OS/2'].sTypoDescender,
                    usWinAscent=src['OS/2'].usWinAscent, usWinDescent=src['OS/2'].usWinDescent)
        fb.setupPost()
        fb.setupMaxp()
        fb.save(out)
        cache.write_text(key)
    license_path=assets/'Noto_CJK_SIL_Open_Font_License.txt'
    if not license_path.exists():
        license_path.write_text(Path('/usr/share/doc/fonts-noto-cjk/copyright').read_text())
    pdfmetrics.registerFont(TTFont('KR', str(out)))
    return out


class Sheet:
    def __init__(self, number, title, scale='NTS', size=(420, 297)):
        self.number, self.title, self.scale = number, title, scale
        self.w, self.h = size
        self.items = []
        self.texts = []
        self.layout_warnings = []

    def line(self, x1, y1, x2, y2, color=BLACK, width=.25, dash=None):
        self.items.append(('line', (x1, y1, x2, y2), color, width, dash))

    def poly(self, points, fill=None, color=BLACK, width=.3, close=True, dash=None):
        self.items.append(('poly', list(points), fill, color, width, close, dash))

    def rect(self, x, y, w, h, fill=None, color=BLACK, width=.25):
        self.poly([(x, y), (x+w, y), (x+w, y+h), (x, y+h)], fill, color, width)

    def circle(self, x, y, r, color=BLACK, width=.3, fill=None, dash=None):
        self.items.append(('circle', (x, y, r), color, width, fill, dash))

    def arc(self, x, y, r, a0, a1, color=BLACK, width=.3, dash=None):
        self.items.append(('arc', (x, y, r, a0, a1), color, width, dash))

    def text(self, x, y, text, size=2.7, color=BLACK, align='left', rotate=0):
        self.items.append(('text', (x, y, str(text), size, color, align, rotate)))
        self.texts.append(str(text))

    def wrap(self, x, y, text, width, size=2.7, leading=None, color=BLACK):
        leading = leading or size*1.55
        line = ''
        cy = y
        for paragraph in str(text).split('\n'):
            for ch in paragraph:
                candidate = line+ch
                if pdfmetrics.stringWidth(candidate, 'KR', size*MM)/MM > width and line:
                    self.text(x, cy, line, size, color)
                    cy -= leading
                    line = ch
                else:
                    line = candidate
            self.text(x, cy, line, size, color)
            cy -= leading
            line = ''
        return cy

    def arrow(self, x1, y1, x2, y2, color=BLUE, width=.23, head=1.8):
        self.line(x1, y1, x2, y2, color, width)
        a = math.atan2(y2-y1, x2-x1)
        pts = [(x2, y2), (x2-head*math.cos(a)+head*.36*math.sin(a),
                          y2-head*math.sin(a)-head*.36*math.cos(a)),
               (x2-head*math.cos(a)-head*.36*math.sin(a),
                y2-head*math.sin(a)+head*.36*math.cos(a))]
        self.poly(pts, color, color, .1)

    def hdim(self, x1, x2, ref_y, y, label, size=2.6):
        self.line(x1, ref_y, x1, y+1.5, BLUE, .15)
        self.line(x2, ref_y, x2, y+1.5, BLUE, .15)
        self.arrow(x1, y, x2, y)
        self.arrow(x2, y, x1, y)
        self.text((x1+x2)/2, y+1.5, label, size, BLUE, 'center')

    def vdim(self, y1, y2, ref_x, x, label, size=2.6):
        self.line(ref_x, y1, x+1.5, y1, BLUE, .15)
        self.line(ref_x, y2, x+1.5, y2, BLUE, .15)
        self.arrow(x, y1, x, y2)
        self.arrow(x, y2, x, y1)
        self.text(x-2, (y1+y2)/2, label, size, BLUE, 'center', 90)

    def leader(self, point, labelpoint, text, color=BLUE, size=2.7):
        self.arrow(labelpoint[0], labelpoint[1]-1, point[0], point[1], color)
        self.text(labelpoint[0], labelpoint[1]+1, text, size, color)

    def table(self, x, top, widths, headers, rows, row_h=13, size=2.35):
        total = sum(widths)
        self.rect(x, top-row_h, total, row_h, PALE)
        boundaries = [x]
        for w in widths:
            boundaries.append(boundaries[-1]+w)
        bottom = top-row_h*(len(rows)+1)
        self.rect(x, bottom, total, row_h*(len(rows)+1), None)
        for xx in boundaries[1:-1]:
            self.line(xx, bottom, xx, top, GRAY, .15)
        for i in range(len(rows)+1):
            self.line(x, top-row_h*i, x+total, top-row_h*i, GRAY, .15)
        for i, val in enumerate(headers):
            self.wrap(boundaries[i]+2, top-4, val, widths[i]-4, size, size*1.35)
        for j, row in enumerate(rows):
            for i, val in enumerate(row):
                last=self.wrap(boundaries[i]+2, top-row_h*(j+1)-4, val,
                               widths[i]-4, size, size*1.35)+size*1.35
                if last < top-row_h*(j+2)+1:
                    self.layout_warnings.append({'row':j,'column':i,'text':val,'last_baseline':last,
                                                  'cell_bottom':top-row_h*(j+2)})
        return bottom

    def frame(self, master_sha, rev, part='ASSEMBLY', process='공정/열간 미승인'):
        self.rect(8, 8, self.w-16, self.h-16, None, BLACK, .35)
        self.line(8, self.h-24, self.w-8, self.h-24, BLACK, .35)
        self.text(13, self.h-17, f'VALVELESS C7  |  {self.number:02d}  {self.title}', 4.3)
        self.text(self.w-13, self.h-17, '명목 제작 검토도', 3.2, BLUE, 'right')
        self.rect(8, 8, self.w-16, 25, None, BLACK, .35)
        self.line(8, 19, self.w-8, 19, BLACK, .2)
        self.text(12, 26, f'{rev}  |  {part}  |  단위 mm  |  축척 {self.scale}', 2.65)
        self.text(self.w-12, 26, f'시트 {self.number:02d}/23  |  NOT AS BUILT', 2.65, RED, 'right')
        self.text(12, 12.2, f'MASTER SHA256 {master_sha[:24]}…  |  치수: 명목 설계값 / 실측 아님', 2.3)
        self.text(self.w-12, 12.2, process+'  |  HOT RELEASE = FALSE', 2.3, RED, 'right')

    def render_pdf(self, c):
        c.setPageSize((self.w*MM, self.h*MM))
        for item in self.items:
            kind = item[0]
            c.saveState()
            if kind == 'text':
                x,y,txt,size,color,align,rotate = item[1]
                c.setFillColor(color)
                c.setFont('KR', size*MM)
                c.translate(x*MM, y*MM)
                c.rotate(rotate)
                getattr(c, {'left':'drawString','center':'drawCentredString','right':'drawRightString'}[align])(0,0,txt)
            elif kind == 'line':
                _, xy, col, width, dash = item
                c.setStrokeColor(col); c.setLineWidth(width*MM)
                if dash: c.setDash([d*MM for d in dash])
                c.line(*[v*MM for v in xy])
            elif kind == 'poly':
                _,pts,fill,col,width,close,dash = item
                c.setStrokeColor(col); c.setLineWidth(width*MM)
                if fill: c.setFillColor(fill)
                if dash: c.setDash([d*MM for d in dash])
                path=c.beginPath(); path.moveTo(pts[0][0]*MM,pts[0][1]*MM)
                for x,y in pts[1:]: path.lineTo(x*MM,y*MM)
                if close: path.close()
                c.drawPath(path, stroke=1, fill=bool(fill))
            elif kind == 'circle':
                _, (x,y,r),col,width,fill,dash=item
                c.setStrokeColor(col); c.setLineWidth(width*MM)
                if fill: c.setFillColor(fill)
                if dash: c.setDash([d*MM for d in dash])
                c.circle(x*MM,y*MM,r*MM,stroke=1,fill=bool(fill))
            elif kind == 'arc':
                _,(x,y,r,a0,a1),col,width,dash=item
                c.setStrokeColor(col); c.setLineWidth(width*MM)
                if dash: c.setDash([d*MM for d in dash])
                c.arc((x-r)*MM,(y-r)*MM,(x+r)*MM,(y+r)*MM,a0,a1-a0)
            c.restoreState()
        c.showPage()

    def render_svg(self, path, font_b64):
        s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}mm" height="{self.h}mm" viewBox="0 0 {self.w} {self.h}">',
             '<defs><style>@font-face {font-family:C7KR;src:url(data:font/ttf;base64,'+font_b64+') format("truetype")} text{font-family:C7KR,sans-serif}</style></defs>',
             f'<rect width="{self.w}" height="{self.h}" fill="white"/>']
        for item in self.items:
            kind = item[0]
            if kind == 'text':
                x,y,txt,size,col,align,rotate = item[1]
                anchor={'left':'start','center':'middle','right':'end'}[align]
                transform=f' transform="rotate({-rotate} {x} {self.h-y})"' if rotate else ''
                s.append(f'<text x="{x}" y="{self.h-y}" font-size="{size}" fill="{col}" text-anchor="{anchor}"{transform}>{html.escape(txt)}</text>')
                continue
            if kind == 'line':
                _,xy,col,width,dash=item
                x1,y1,x2,y2=xy
                attr=f'x1="{x1}" y1="{self.h-y1}" x2="{x2}" y2="{self.h-y2}"'
                tag='line'; fill=None
            elif kind == 'circle':
                _,(x,y,r),col,width,fill,dash=item
                attr=f'cx="{x}" cy="{self.h-y}" r="{r}"';tag='circle'
            elif kind == 'poly':
                _,pts,fill,col,width,close,dash=item
                attr='points="'+' '.join(f'{x},{self.h-y}' for x,y in pts)+'"'
                tag='polygon' if close else 'polyline'
            elif kind == 'arc':
                _,(x,y,r,a0,a1),col,width,dash=item
                ax,ay=pxy(r,math.radians(a0));bx,by=pxy(r,math.radians(a1))
                large=1 if a1-a0>180 else 0
                attr=f'd="M {x+ax} {self.h-y-ay} A {r} {r} 0 {large} 0 {x+bx} {self.h-y-by}"'
                tag='path'; fill=None
            ds=' stroke-dasharray="'+','.join(map(str,dash))+'"' if dash else ''
            s.append(f'<{tag} {attr} stroke="{col}" stroke-width="{width}" fill="{fill or "none"}"{ds}/>')
        s.append('</svg>')
        path.write_text('\n'.join(s),encoding='utf-8')


class Drawings:
    def __init__(self):
        self.master = json.loads(MASTER_PATH.read_text())
        self.master_sha = sha(MASTER_PATH)
        if self.master_sha != EXPECTED_MASTER_SHA:
            raise ValueError('Master changed: root revision and generator lock update required')
        self.g = self.master['gaspath']
        self.f = self.master['fabrication']
        self.svc = self.master['service_interface']
        self.tol = self.master['proposed_cold_tolerances']
        self.rev = self.master['revision']
        self.t = self.f['wall_nominal_mm']
        self.rho = self.f['material_density_kg_m3_at_20C']
        self.az=self.g['chamber']['z_mm']
        self.by=self.g['chamber']['y_mm']
        self.cx=self.g['return_bend']['junction_x_mm']
        self.ledger = []
        self.sheets = []
        self.parts = {}
        self.man = ROOT / '04_manufacturing'
        self.joints = read_csv(self.man / 'joint_map.csv')
        self.inspection = read_csv(self.man / 'cold_inspection_sheet.csv')
        self.bom_source = read_csv(self.man / 'part_list.csv')
        self.man_dev = json.loads((self.man / 'geometric_developments.json').read_text())
        if self.man_dev.get('root_master_sha256')!=self.master_sha:
            raise ValueError('Manufacturing source does not match frozen master; await its regeneration')
        self.cad_path = ROOT / '02_cad/drawing_features.json'
        self.catalog_path = ROOT / '02_cad/part_catalog.json'
        self.cad = json.loads(self.cad_path.read_text()) if self.cad_path.exists() else None
        if not self.cad or self.cad.get('master_sha256')!=self.master_sha:
            raise ValueError('CAD drawing_features do not match frozen master; await their regeneration')
        self.catalog = json.loads(self.catalog_path.read_text()) if self.catalog_path.exists() else None
        if self.catalog and self.catalog.get('master_sha256')!=self.master_sha:
            raise ValueError('Existing exact CAD catalog is stale; await its regeneration')
        self.jointref={}
        for row in self.joints:
            parts=set(row['parts'].replace('V7-','').split('+'))
            for cid,joint in self.cad['joints'].items():
                if parts==set(joint['part_ids']):self.jointref[row['joint_id'].replace('V7-','')]=cid
        self.derive()

    def dim(self, id, part, description, value, source, formula=None, unit='mm', status='NOMINAL_NOT_MEASURED'):
        self.ledger.append({'id':id,'part':part,'description_KO':description,
                            'value':value,'unit':unit,'master_refs':source,
                            'formula':formula,'status':status,'master_sha256':self.master_sha})
        return value

    def derive(self):
        mapping={'P001':'chamber','P002':'rear_transition','P003':'return_bend',
                 'P004':'tail','P005':'intake_transition','P006':'intake_straight'}
        for pid,key in mapping.items():
            a=self.g[key]; pref=f'gaspath.{key}'
            p={'id':pid,'key':key,'master_ref':pref,'t':self.t}
            if key=='return_bend':
                p.update(ri=a['inner_diameter_mm']/2,ro=a['inner_diameter_mm']/2+self.t,
                         clr=a['centerline_radius_mm'],angle=a['angle_deg'])
                p['length']=math.radians(p['angle'])*p['clr']
                p['volume']=math.pi*(p['ro']**2-p['ri']**2)*p['length']
                self.dim('D-P003-CLR',pid,'曲管 중심선 반경',p['clr'],[pref+'.centerline_radius_mm'])
                self.dim('D-P003-ANG',pid,'곡관 굽힘각',p['angle'],[pref+'.angle_deg'],unit='deg')
                self.dim('D-P003-SPAN',pid,'다리 중심 간격',2*p['clr'],[pref+'.centerline_radius_mm'],'2*CLR')
                self.dim('D-P003-ARC',pid,'완성 중심선 호길이',p['length'],[pref+'.centerline_radius_mm',pref+'.angle_deg'],'CLR*angle_rad')
            else:
                p.update(x0=a['x0_mm'],x1=a['x1_mm'],y=a['y_mm'],z=a['z_mm'])
                p['length']=p['x1']-p['x0']
                self.dim(f'D-{pid}-L',pid,'축방향 순길이',p['length'],[pref+'.x0_mm',pref+'.x1_mm'],'x1-x0')
                self.dim(f'D-{pid}-X0',pid,'시작 조립 X',p['x0'],[pref+'.x0_mm'])
                self.dim(f'D-{pid}-X1',pid,'끝 조립 X',p['x1'],[pref+'.x1_mm'])
                if 'inner_diameter_mm' in a:
                    p.update(ri=a['inner_diameter_mm']/2,ro=a['inner_diameter_mm']/2+self.t)
                    p['wrap']=2*math.pi*(p['ri']+self.f['neutral_fraction']*self.t)
                    p['net_area']=p['length']*p['wrap']
                    p['volume']=math.pi*(p['ro']**2-p['ri']**2)*p['length']
                    self.dim(f'D-{pid}-WRAP',pid,'기하 중립면 전개 둘레',p['wrap'],[pref+'.inner_diameter_mm','fabrication.wall_nominal_mm','fabrication.neutral_fraction'],'pi*(ID+2*K*t)')
                    self.dim(f'D-{pid}-BLANK-L',pid,'트림 포함 축방향 블랭크',p['length']+2*self.f['trim_allowance_mm'],[pref,'fabrication.trim_allowance_mm'],'L+2*a')
                    self.dim(f'D-{pid}-BLANK-W',pid,'트림 포함 둘레방향 블랭크',p['wrap']+2*self.f['trim_allowance_mm'],[pref,'fabrication.trim_allowance_mm'],'pi*(ID+2*K*t)+2*a')
                else:
                    p.update(ri0=a['inner_diameter_x0_mm']/2,ri1=a['inner_diameter_x1_mm']/2)
                    p['k']=(p['ri1']-p['ri0'])/p['length']
                    p['radial']=self.t*math.sqrt(1+p['k']**2)
                    p['ro0']=p['ri0']+p['radial'];p['ro1']=p['ri1']+p['radial']
                    p['rm0']=p['ri0']+self.f['neutral_fraction']*p['radial']
                    p['rm1']=p['ri1']+self.f['neutral_fraction']*p['radial']
                    p['slant']=math.hypot(p['length'],p['ri1']-p['ri0'])
                    dr=abs(p['ri1']-p['ri0'])
                    p['sector_inner']=min(p['rm0'],p['rm1'])*p['slant']/dr
                    p['sector_outer']=max(p['rm0'],p['rm1'])*p['slant']/dr
                    p['theta']=2*math.pi*dr/p['slant']
                    p['net_area']=p['theta']/2*(p['sector_outer']**2-p['sector_inner']**2)
                    p['volume']=math.pi*p['length']/3*(p['ro0']**2+p['ro0']*p['ro1']+p['ro1']**2-p['ri0']**2-p['ri0']*p['ri1']-p['ri1']**2)
                    p['step']=p['radial']-self.t
                    for suffix,desc,val,formula,unit in [
                        ('S','내면 모선 길이',p['slant'],'hypot(L,delta_inner_radius)','mm'),
                        ('DR','법선두께의 반경방향 증가',p['radial'],'t*sqrt(1+(dr/dx)^2)','mm'),
                        ('STEP','콘-원통 외면 반경 단차',p['step'],'radial_increment-t','mm'),
                        ('RIN','전개 섹터 안쪽 반경',p['sector_inner'],'r_mid_small*slant/abs(dr)','mm'),
                        ('ROUT','전개 섹터 바깥쪽 반경',p['sector_outer'],'r_mid_large*slant/abs(dr)','mm'),
                        ('THETA','전개 섹터 중심각',math.degrees(p['theta']),'360*abs(dr)/slant','deg')]:
                        self.dim(f'D-{pid}-{suffix}',pid,desc,val,[pref,'fabrication.wall_nominal_mm','fabrication.neutral_fraction'],formula,unit)
                    for end in ['0','1']:
                        self.dim(f'D-{pid}-ID{end}',pid,f'X{end} 내경',2*p['ri'+end],[pref+f'.inner_diameter_x{end}_mm'])
                        self.dim(f'D-{pid}-OD{end}',pid,f'X{end} 끝면 외경',2*p['ro'+end],[pref,'fabrication.wall_nominal_mm'],'ID+2*t*sqrt(1+k*k)')
            if 'ri' in p:
                self.dim(f'D-{pid}-ID',pid,'내경',2*p['ri'],[pref+'.inner_diameter_mm'])
                self.dim(f'D-{pid}-OD',pid,'외경',2*p['ro'],[pref+'.inner_diameter_mm','fabrication.wall_nominal_mm'],'ID+2*t')
            p['mass']=p['volume']*1e-9*self.rho
            self.parts[pid]=p
            self.dim(f'D-{pid}-T',pid,'명목 법선 판두께',self.t,['fabrication.wall_nominal_mm'],status='PROPOSED_STOCK_NOT_STRUCTURAL_MINIMUM')
        v=self.svc
        self.parts['P007']={'id':'P007','length':v['end_z_mm']-v['tip_z_mm'],
                            'ri':v['inner_diameter_mm']/2,'ro':v['outer_diameter_mm']/2}
        p=self.parts['P007'];p['t']=p['ro']-p['ri'];p['volume']=math.pi*(p['ro']**2-p['ri']**2)*p['length'];p['mass']=p['volume']*1e-9*self.rho
        self.parts['P008']={'id':'P008','length':v['cap_z1_mm']-v['cap_z0_mm'],'ro':v['cap_diameter_mm']/2}
        p=self.parts['P008'];p['volume']=math.pi*p['ro']**2*p['length'];p['mass']=p['volume']*1e-9*self.rho
        for key in ['axis_x_mm','axis_y_mm','tip_z_mm','end_z_mm','cap_z0_mm','cap_z1_mm',
                    'outer_diameter_mm','inner_diameter_mm','cap_diameter_mm','nominal_chamber_hole_diameter_mm']:
            self.dim('D-SVC-'+key,'P007/P008',key,v[key],['service_interface.'+key],status='NOMINAL_GEOMETRY_ATTACHMENT_SEAL_HOLD')
        chamber=self.parts['P001']; b=self.parts['P003'];tail=self.parts['P004']
        ymin=min(p['y']-max(p.get('ro',0),p.get('ro0',0),p.get('ro1',0))
                 for p in self.parts.values() if 'y' in p)
        zmin=min(p['z']-max(p.get('ro',0),p.get('ro0',0),p.get('ro1',0))
                 for p in self.parts.values() if 'z' in p)
        self.overall={'xmin':self.g['return_bend']['junction_x_mm']-b['clr']-b['ro'],
                      'xmax':tail['x1'],'ymin':ymin,
                      'ymax':self.g['return_bend']['center_y_mm']+b['clr']+b['ro'],
                      'zmin':zmin,'zmax':v['cap_z1_mm']}
        for axis in 'xyz':
            self.dim('D-GA-'+axis.upper(),'ASSEMBLY','총조립 '+axis+' 외형범위',self.overall[axis+'max']-self.overall[axis+'min'],['gaspath','fabrication.wall_nominal_mm','service_interface'],'max_bound-min_bound')

    def sheet(self,num,title,scale='NTS',size=(420,297),part='ASSEMBLY'):
        s=Sheet(num,title,scale,size)
        s.frame(self.master_sha,self.rev,part)
        self.sheets.append(s)
        return s

    def part_header(self,s,pid,subtitle):
        if subtitle.startswith(pid+' '):subtitle=subtitle[len(pid)+1:]
        s.text(18,257,f'{pid}  {subtitle}',4.1,BLUE)
        s.text(18,248,'재료 후보: '+self.f['material_candidate']+'  |  가공/열간 승인 없음',2.6)

    def center(self,s,x1,y1,x2,y2):
        s.line(x1,y1,x2,y2,GRAY,.14,(6,1,1,1))

    def cylinder(self,s,pid,origin,scale,section=False):
        p=self.parts[pid];x,y=origin;L=p['length']*scale;ri=p['ri']*scale;ro=p['ro']*scale
        s.rect(x,y-ro,L,2*ro,PALE if section else None)
        if section:
            s.rect(x,y-ri,L,2*ri,'#ffffff',BLACK,.22)
        else:
            s.line(x,y-ri,x+L,y-ri,GRAY,.18,(2,1));s.line(x,y+ri,x+L,y+ri,GRAY,.18,(2,1))
        self.center(s,x-6,y,x+L+6,y)

    def endring(self,s,cx,cy,ri,ro,scale=1):
        s.circle(cx,cy,ro*scale,BLACK,.35,PALE)
        s.circle(cx,cy,ri*scale,BLACK,.25,'#ffffff')
        self.center(s,cx-ro*scale-5,cy,cx+ro*scale+5,cy)
        self.center(s,cx,cy-ro*scale-5,cx,cy+ro*scale+5)

    def cone(self,s,pid,origin,scale=1):
        p=self.parts[pid];x,y=origin;L=p['length']*scale
        for sign in [1,-1]:
            s.poly([(x,y+sign*p['ri0']*scale),(x+L,y+sign*p['ri1']*scale),
                    (x+L,y+sign*p['ro1']*scale),(x,y+sign*p['ro0']*scale)],PALE,BLACK,.3)
        self.center(s,x-6,y,x+L+6,y)

    def plan(self,s,origin,scale=.25,labels=True):
        ox,oy=origin
        def tr(x,y): return ox+x*scale,oy+y*scale
        for pid in ['P001','P002','P004','P005','P006']:
            p=self.parts[pid];x0,y=tr(p['x0'],p['y']);x1,_=tr(p['x1'],p['y'])
            if 'ri' in p:
                ro=p['ro']*scale;ri=p['ri']*scale
                s.rect(x0,y-ro,x1-x0,2*ro,None)
                s.line(x0,y-ri,x1,y-ri,GRAY,.15,(2,1));s.line(x0,y+ri,x1,y+ri,GRAY,.15,(2,1))
            else:
                s.poly([(x0,y-p['ro0']*scale),(x1,y-p['ro1']*scale),
                        (x1,y+p['ro1']*scale),(x0,y+p['ro0']*scale)],None)
                for sign in [-1,1]:
                    s.line(x0,y+sign*p['ri0']*scale,x1,y+sign*p['ri1']*scale,GRAY,.15,(2,1))
            self.center(s,x0-2,y,x1+2,y)
            if labels:
                s.text((x0+x1)/2,y+(max(p.get('ro0',0),p.get('ro1',0),p.get('ro',0))*scale)+4,pid,2.6,BLUE,'center')
        a=self.g['return_bend'];p=self.parts['P003'];cx,cy=tr(a['junction_x_mm'],a['center_y_mm'])
        for r in [p['clr']+p['ro'],p['clr']-p['ro']]: s.arc(cx,cy,r*scale,90,270)
        for r in [p['clr']+p['ri'],p['clr']-p['ri']]: s.arc(cx,cy,r*scale,90,270,GRAY,.16,(2,1))
        s.arc(cx,cy,p['clr']*scale,90,270,GRAY,.15,(6,1,1,1))
        for yy in a['endpoint_y_mm']:
            xx,yyy=tr(a['junction_x_mm'],yy)
            s.line(xx,yyy-p['ro']*scale,xx,yyy+p['ro']*scale)
        sx,sy=tr(self.svc['axis_x_mm'],self.svc['axis_y_mm'])
        s.circle(sx,sy,self.svc['outer_diameter_mm']/2*scale,ORANGE,.25)
        if labels: s.text(cx-p['clr']*scale-5,cy,'P003',2.6,BLUE,'right')
        return tr

    def normal_detail(self,s,pid,origin):
        p=self.parts[pid];x,y=origin
        s.text(x,y+40,'법선두께 상세 10:1',2.8,BLUE)
        k=abs(p['k']);L=24;scale=10;dr=p['radial']*scale
        s.poly([(x,y),(x+L,y+k*L),(x+L,y+k*L+dr),(x,y+dr)],PALE)
        xx=x+9; yy=y+k*9
        nx=-k/math.sqrt(1+k*k);ny=1/math.sqrt(1+k*k)
        s.arrow(xx,yy,xx+nx*10*self.t,yy+ny*10*self.t)
        s.arrow(xx+nx*10*self.t,yy+ny*10*self.t,xx,yy)
        s.text(x+31,y+17,'t⊥ = '+n(self.t)+' mm',2.8,BLUE)
        s.text(x+31,y+10,'반경 증가 = '+n(p['radial'],6),2.7)
        s.text(x+31,y+3,'외면 단차 = '+n(p['step'],6),2.7,ORANGE)
        s.text(x,y-8,'콘 외면: r외 = r내 + t√(1+k²); 양단 X직각 트림',2.55)

    def build_basis(self):
        s=self.sheet(1,'도면목록 / 설계 기준과 상태')
        s.text(18,257,'C5 minimum_change 내부 유로를 보존한 명목 금속 몸체',4.2,BLUE)
        s.wrap(18,246,'실제 부품을 계측한 도면이 아니다. 치수와 전개는 동결 master의 설계값이다. '
               '재료·성형·용접·서비스 밀봉은 제작 검토 제안이며 열간 운전, 추력, 수명 또는 임무 성능을 승인하지 않는다.',384,3.0)
        rows=[['01–03','설계기준 / 총조립 3면도 / 등각 및 단면'],['04–11','개별 부품 P001 연소실 ~ P008 서비스 캡'],
              ['12–14','용접 위치 / 이음 등록부 / 서비스·미선정 연료 계면'],['15–18','BOM / 실측 기록 / 공정 보류 / 개정·출처'],
              ['19–23','1:1 전개 P001 / P002 / P004 / P005 / P006']]
        s.table(18,218,[35,200],['시트','내용'],rows,row_h=13,size=2.8)
        s.text(268,214,'기준 상태',3.6,BLUE)
        s.wrap(268,205,'단위: mm, 각도: deg\n좌표: 오른손 X/Y/Z, +Z 위\n양 개구의 외향 법선: +X\n내부 유로: C5 minimum_change\nP001–P006: 법선 명목 '+n(self.t)+' mm\n재료: 310S 후보, 열간 미승인\n공차: 냉간 형상 검토 목표\n실측값/구조 최소벽: 미제공',128,2.75,5.9)
        s.text(18,126,'용지와 사용법',3.5,BLUE)
        s.wrap(18,117,'01–18은 A3. 19는 420×500 mm, 21은 1350×297 mm, 22는 420×330 mm 주문형 용지이며 20/23은 A3이다. '
               '19–23 전개 PDF는 실제 크기(100%) 인쇄 후 100 mm 검정 바를 실측한다. '
               '페이지 맞춤/축소 인쇄는 1:1가 아니다. PNG는 열람용 미리보기다. DXF $INSUNITS=4(mm).',384,2.9)
        s.text(18,89,'필수 보류 지점',3.5,RED)
        s.wrap(18,80,'실제 판두께·절단폭·중립면 이동·용접 수축 쿠폰 / U곡관 납품 가능 규격과 성형 후 최소벽·타원도 / '
               'WPS와 검사 절차 / 스텁·캡 고정 및 밀봉 / 연료·노즐·점화·공급압력 / 지지 하중과 팽창 이동량. '
               '전개 디지털 검증은 절단기 승인이나 HOT RELEASE가 아니다.',384,2.85,color=RED)
        s.text(18,46,'현재 임무 요구: '+n(self.master['user_requirements']['confirmed_total_cart_mass_kg'])+' kg, '+n(self.master['user_requirements']['confirmed_speed_m_s'])+' m/s, '+n(self.master['user_requirements']['confirmed_duration_s'])+' s. 기하만으로 충족을 입증하지 않음.',2.8)

    def build_ga(self):
        s=self.sheet(2,'총조립 정투영 / 기준면 / 개구 방향','1:4')
        tr=self.plan(s,(30,209),.25)
        s.text(18,261,'평면도 XY  |  +Z에서 관찰',3.0,BLUE)
        ydim=249
        stations=[self.cx,self.parts['P001']['x0'],self.parts['P001']['x1'],self.parts['P006']['x0'],self.parts['P006']['x1'],self.parts['P004']['x1']]
        for i,xx in enumerate(stations):
            label=('C: X' if i==0 else '')+n(xx)
            x,y=tr(xx,0);s.line(x,175,x,253,GRAY,.13,(2,1));s.text(x,ydim,label,2.35,BLUE,'center')
        x0,_=tr(self.overall['xmin'],0);x1,_=tr(self.overall['xmax'],0)
        s.hdim(x0,x1,179,167,'전체 X '+n(self.overall['xmax']-self.overall['xmin'])+' [D-GA-X]')
        s.text(154,156,'주황 화살표는 개구 외향 법선(+X); 실제 순간 유동은 양방향',2.7,ORANGE)
        a1=tr(self.cx,self.by);a2=tr(self.cx,self.g['tail']['y_mm'])
        s.vdim(a1[1],a2[1],a1[0],22,'축간 '+n(2*self.parts['P003']['clr']))
        for pid,txt in [('P006','흡입 개구 +X'),('P004','배기 개구 +X')]:
            p=self.parts[pid];x,y=tr(p['x1'],p['y']);s.arrow(x+1,y,x+13,y,ORANGE);s.text(x+2,y-12,txt,2.55,ORANGE)
        s.text(18,147,'정면도 XZ  |  −Y에서 관찰 / 겹침 투영',3.0,BLUE)
        scale=.25;ox=30;oy=107
        for pid in ['P004','P001','P002','P005','P006']:
            p=self.parts[pid];x=ox+p['x0']*scale
            if 'ri' in p:self.cylinder(s,pid,(x,oy),scale)
            else:self.cone(s,pid,(x,oy),scale)
        b=self.parts['P003'];cx=ox+(self.g['return_bend']['junction_x_mm']-b['clr'])*scale
        s.arc(cx,oy,b['ro']*scale,90,270);s.line(cx,oy+b['ro']*scale,ox+self.cx*scale,oy+b['ro']*scale);s.line(cx,oy-b['ro']*scale,ox+self.cx*scale,oy-b['ro']*scale)
        sv=self.svc;s.rect(ox+(sv['axis_x_mm']-sv['outer_diameter_mm']/2)*scale,oy+(sv['tip_z_mm']-self.az)*scale,sv['outer_diameter_mm']*scale,(sv['end_z_mm']-sv['tip_z_mm'])*scale,None,ORANGE)
        s.rect(ox+(sv['axis_x_mm']-sv['cap_diameter_mm']/2)*scale,oy+(sv['cap_z0_mm']-self.az)*scale,sv['cap_diameter_mm']*scale,(sv['cap_z1_mm']-sv['cap_z0_mm'])*scale,ORANGE,ORANGE)
        self.center(s,24,oy,389,oy);s.text(340,oy+3,'A: Z'+n(self.az),2.5,BLUE)
        s.vdim(oy+(self.overall['zmin']-self.az)*scale,oy+(self.overall['zmax']-self.az)*scale,ox+sv['axis_x_mm']*scale,22,'전체 Z '+n(self.overall['zmax']-self.overall['zmin']))
        s.text(18,76,'우측면도 YZ  |  +X에서 관찰',3.0,BLUE)
        yzx,yzz,yzs=90,53,.25
        def endtr(yy,zz):return (yzx+yy*yzs,yzz+(zz-self.az)*yzs)
        body_radius=max(max(p.get('ro',0),p.get('ro0',0),p.get('ro1',0))
                        for pid,p in self.parts.items() if pid in ['P001','P002','P005','P006'])
        bx,bz=endtr(self.by,self.az)
        # Every projected exterior boundary is included. The continuous U180
        # projects to a stadium; its left end is behind the larger body envelope.
        s.circle(bx,bz,body_radius*yzs,BLACK,.3)
        uro=self.parts['P003']['ro']
        y_intersection=self.by+math.sqrt(body_radius*body_radius-uro*uro)
        for sign in [-1,1]:
            a0=endtr(y_intersection,self.az+sign*uro)
            a1=endtr(self.g['tail']['y_mm'],self.az+sign*uro)
            s.line(*a0,*a1,BLACK,.3)
        for pid in ['P006','P004']:
            p=self.parts[pid];xx,zz=endtr(p['y'],p['z'])
            self.endring(s,xx,zz,p['ri'],p['ro'],yzs)
        # P007 is between the rear and intake cones. The front intake cone
        # occludes its lower portion; selected dashed lines locate the cold tip.
        v=self.svc;sr=v['outer_diameter_mm']/2
        front_radius=max(self.parts['P005']['ro0'],self.parts['P005']['ro1'])
        def occlusion_z(yy):return self.az+math.sqrt(front_radius**2-(yy-self.by)**2)
        left=v['axis_y_mm']-sr;right=v['axis_y_mm']+sr
        mask=[endtr(left,v['end_z_mm']),endtr(right,v['end_z_mm'])]
        mask.extend(endtr(yy,occlusion_z(yy)) for yy in [right-(right-left)*i/24 for i in range(25)])
        s.poly(mask,'#ffffff','#ffffff',0)
        for yy in [left,right]:
            xz0=endtr(yy,v['tip_z_mm']);xzm=endtr(yy,occlusion_z(yy));xz1=endtr(yy,v['end_z_mm'])
            s.line(*xz0,*xzm,ORANGE,.16,(1,.7))
            s.line(*xzm,*xz1,ORANGE,.25)
        a0=endtr(left,v['tip_z_mm']);a1=endtr(right,v['tip_z_mm'])
        s.line(*a0,*a1,ORANGE,.16,(1,.7))
        capleft=v['axis_y_mm']-v['cap_diameter_mm']/2
        capx,capz=endtr(capleft,v['cap_z0_mm'])
        s.rect(capx,capz,v['cap_diameter_mm']*yzs,(v['cap_z1_mm']-v['cap_z0_mm'])*yzs,ORANGE,ORANGE,.22)
        tx,tz=endtr(v['axis_y_mm'],v['cap_z1_mm'])
        s.text(tx+4,tz-1,'P007/P008',2.2,ORANGE)
        s.text(154,75,'A: Z'+n(self.az)+'  /  B: Y'+n(self.by)+'  /  C: X'+n(self.cx),2.85,BLUE)
        s.wrap(154,66,'YZ 전체 외형: 최대 콘 외경 Ø'+n(2*body_radius,6)+' / 서비스 캡 끝 Z'+n(v['cap_z1_mm'])+'. '
               '전면 흡입·배기 개구와 U곡관 투영 포함. 내면·숨은 윤곽은 서비스 참조선 외 생략. '
               '전체 Y '+n(self.overall['ymax']-self.overall['ymin'])+' mm. 콘 법선두께/단차는 03/05/08 참조.',240,2.65)
        self.yz_projection={'view':'+X looking -X','paper_origin_mm':[yzx,yzz],'scale':yzs,
                 'body_center_YZ_mm':[self.by,self.az],'body_max_outer_radius_mm':body_radius,
                 'U_outer_radius_mm':uro,'U_envelope_visible_intersection_Y_mm':y_intersection,
                 'stub_Y_range_mm':[left,right],'stub_Z_range_mm':[v['tip_z_mm'],v['end_z_mm']],
                 'cap_Y_range_mm':[capleft,capleft+v['cap_diameter_mm']],
                 'cap_Z_range_mm':[v['cap_z0_mm'],v['cap_z1_mm']],
                 'front_cone_occluder_outer_radius_mm':front_radius,
                 'global_projected_bounds_YZ_mm':[[self.overall['ymin'],self.overall['zmin']],[self.overall['ymax'],self.overall['zmax']]],
                 'omission_note':'Internal/hidden contours omitted except dashed P007 cold tip reference',
                 'master_sha256':self.master_sha}

    def build_iso_sections(self):
        s=self.sheet(3,'등각 투영 / 유로 단면 / 콘 끝단','도면별')
        s.text(18,257,'등각 직교 투영 (NTS)  |  3축에 동일한 단축률 √(2/3) 적용',3.1,BLUE)
        scale=1/6
        ux=1/math.sqrt(2);uz=1/math.sqrt(6);zaxisfactor=math.sqrt(2/3)
        def tr(x,y,z):
            return (52+scale*ux*(x-y),157+scale*(uz*x+uz*y+zaxisfactor*(z-self.az)))
        for pid in ['P001','P002','P004','P005','P006']:
            p=self.parts[pid]
            for is_outer in [True,False]:
                rad0=p.get('ro0',p.get('ro')) if is_outer else p.get('ri0',p.get('ri'))
                rad1=p.get('ro1',p.get('ro')) if is_outer else p.get('ri1',p.get('ri'))
                for xx,rr in [(p['x0'],rad0),(p['x1'],rad1)]:
                    pts=[tr(xx,p['y']+rr*math.cos(a),p['z']+rr*math.sin(a)) for a in [i*math.tau/64 for i in range(65)]]
                    s.poly(pts,None,BLACK if is_outer else GRAY,.23 if is_outer else .13,False,None if is_outer else (2,1))
                if is_outer:
                    # Surface-normal/view-direction tangency gives true projected
                    # cone/cylinder generators. Picking Y extrema does not.
                    vx,vy,vz=-1/math.sqrt(3),-1/math.sqrt(3),1/math.sqrt(3)
                    slope=(rad1-rad0)/p['length']
                    phi=math.atan2(vz,vy)
                    alpha=math.acos(slope*vx/math.hypot(vy,vz))
                    for aa in [phi-alpha,phi+alpha]:
                        aa0=tr(p['x0'],p['y']+rad0*math.cos(aa),p['z']+rad0*math.sin(aa));aa1=tr(p['x1'],p['y']+rad1*math.cos(aa),p['z']+rad1*math.sin(aa));s.line(*aa0,*aa1,BLACK,.25)
            mid=tr((p['x0']+p['x1'])/2,p['y'],p['z']+max(p.get('ro0',0),p.get('ro1',0),p.get('ro',0)))
            s.text(mid[0],mid[1]+4,pid,2.7,BLUE,'center')
        b=self.parts['P003'];a=self.g['return_bend']
        for aa in [0,math.pi/2,math.pi,3*math.pi/2]:
            pts=[]
            for i in range(97):
                q=math.pi/2+i*math.pi/96;r=b['clr']+b['ro']*math.cos(aa)
                pts.append(tr(a['junction_x_mm']+r*math.cos(q),a['center_y_mm']+r*math.sin(q),a['center_z_mm']+b['ro']*math.sin(aa)))
            s.poly(pts,None,BLACK,.25,False)
        s.text(26,170,'P003',2.7,BLUE)
        v=self.svc
        for z_level in [v['tip_z_mm'],v['end_z_mm'],v['cap_z1_mm']]:
            pts=[tr(v['axis_x_mm']+v['outer_diameter_mm']/2*math.cos(q),v['axis_y_mm']+v['outer_diameter_mm']/2*math.sin(q),z_level) for q in [i*math.tau/24 for i in range(25)]]
            s.poly(pts,None,ORANGE,.25,False)
        for q in [-math.pi/4,3*math.pi/4]:
            xx=v['axis_x_mm']+v['outer_diameter_mm']/2*math.cos(q)
            yy=v['axis_y_mm']+v['outer_diameter_mm']/2*math.sin(q)
            a0=tr(xx,yy,self.g['chamber']['z_mm']+self.parts['P001']['ro'])
            a1=tr(xx,yy,v['cap_z1_mm']);s.line(*a0,*a1,ORANGE,.3)
        s.text(267,238,'8개 독립 물리 부품',3.2,BLUE)
        s.wrap(267,228,'실선: 외형 / 파선: 내경 참조\n양 개구 외향 법선 +X\n원추는 접선 모선으로 표시\n스텁·캡은 냉간 서비스 형상',127,2.8)
        for dx,dy,label in [(14*ux,14*uz,'+X'),(-14*ux,14*uz,'+Y'),(0,14*zaxisfactor,'+Z')]:
            s.arrow(326,186,326+dx,186+dy,BLUE)
            s.text(326+dx+(2 if dx>=0 else -2),186+dy+2,label,2.5,BLUE,'left' if dx>=0 else 'right')
        s.text(18,137,'축 단면 A–A (기준면 B: Y'+n(self.by)+')  |  P002–P001–P005–P006, 1:2',3.0,BLUE)
        ox,oy,sc=22,95,.5
        for pid in ['P002','P001','P005','P006']:
            p=self.parts[pid];x=ox+(p['x0']-self.cx)*sc
            if 'ri' in p:self.cylinder(s,pid,(x,oy),sc,True)
            else:self.cone(s,pid,(x,oy),sc)
        s.text(331,115,'내경 정렬',3.0,BLUE)
        s.wrap(331,106,'P002 끝단 외면 단차 '+n(self.parts['P002']['step'],6)+' mm\nP005 끝단 외면 단차 '+n(self.parts['P005']['step'],6)+' mm\n'+n(self.t)+' mm는 법선 방향이다.\n반경 '+n(self.t)+' mm로 모델링 금지.',67,2.5)
        dims=[]
        for pid,label in [('P001','챔버'),('P004','곡관·배기관'),('P006','흡입관')]:
            p=self.parts[pid];dims.append(label+' ID'+n(2*p['ri'])+' / OD'+n(2*p['ro']))
        s.text(18,52,'대표 원형 단면치: '+'  |  '.join(dims),2.85)
        s.text(18,42,'스텁 결합 상세는 14. 절단면은 설명용이며 물리 금속의 삭제/변형을 뜻하지 않음.',2.7,GRAY)

    def build_cylinder_part(self,num,pid,title,scale,end_scale=1):
        s=self.sheet(num,title,f'주도 1:{n(1/scale)} / 단면 1:{n(1/end_scale)}',part=pid)
        self.part_header(s,pid,title)
        p=self.parts[pid];x,y=32,181
        self.cylinder(s,pid,(x,y),scale,True)
        if pid=='P001':
            hx=x+(self.svc['axis_x_mm']-p['x0'])*scale
            hw=self.svc['nominal_chamber_hole_diameter_mm']*scale
            s.rect(hx-hw/2,y+p['ri']*scale,hw,(p['ro']-p['ri'])*scale,'#ffffff','#ffffff',0)
            for xx in [hx-hw/2,hx+hw/2]:s.line(xx,y+p['ri']*scale,xx,y+p['ro']*scale)
            s.leader((hx,y+p['ro']*scale),(x+55,y+p['ro']*scale+18),'Ø'+n(self.svc['nominal_chamber_hole_diameter_mm'])+' 관통 / +Z / HOLD',ORANGE)
        s.hdim(x,x+p['length']*scale,y-p['ro']*scale,y-p['ro']*scale-16,
               n(p['length'])+' ±'+n(self.tol['tail_length_plus_minus'] if pid=='P004' else self.tol['inlet_length_plus_minus'] if pid=='P006' else self.tol['chamber_length_plus_minus'])+' [D-'+pid+'-L]')
        if pid=='P004':ecx,ecy=355,128
        else:ecx,ecy=310,181
        self.endring(s,ecx,ecy,p['ri'],p['ro'],end_scale)
        s.leader((ecx+p['ro']*end_scale*.707,ecy+p['ro']*end_scale*.707),(ecx+35,ecy+32),'OD '+n(2*p['ro']))
        s.leader((ecx+p['ri']*end_scale*.707,ecy-p['ri']*end_scale*.707),(ecx+35,ecy-34),'ID '+n(2*p['ri']))
        s.text(260,112,'단면: t⊥ '+n(self.t)+' mm (명목)',2.9,BLUE)
        rows=[['축방향 위치','X'+n(p['x0'])+' → X'+n(p['x1'])],['중심선','Y'+n(p['y'])+', Z'+n(p['z'])],
              ['순치수 전개',n(p['length'])+' × '+n(p['wrap'],6)],['판재/공정','법선 '+n(self.t)+' mm 310S 후보; 롤 성형 / TIG 제안'],
              ['양단','완성 X직각 절단; 루트 갭·용접 수축 쿠폰 HOLD']]
        s.table(18,119 if pid!='P004' else 135,[42,192],['항목','명목 / 상태'],rows,row_h=13,size=2.65)
        if pid=='P001':
            s.text(263,98,'서비스 포트 참조',3.0,ORANGE)
            s.wrap(263,89,'구멍 명목 Ø'+n(self.svc['nominal_chamber_hole_diameter_mm'])+' / 축 +Z\nX'+n(self.svc['axis_x_mm'])+', Y'+n(self.svc['axis_y_mm'])+'\n구멍은 원통과 교차하는 3D 곡선이다.\n성형 후 위치 확인; 고정·밀봉 HOLD.\n전개 DXF에 구멍 절단선 없음.',128,2.65)
        else:
            s.wrap(263,79 if pid=='P004' else 94,'내경 공차는 냉간 기하 목표. 실제 입고 두께와 성형 후 최소벽은 별도로 기록한다. '
                   '길이방향 이음의 방위·루트 갭은 쿠폰 및 지그 계획에서 확정한다.',128,2.7)

    def build_cone_part(self,num,pid,title):
        s=self.sheet(num,title,'주도 1:1 / 상세 10:1',part=pid)
        self.part_header(s,pid,title)
        p=self.parts[pid];x,y=44,176
        self.cone(s,pid,(x,y),1)
        s.hdim(x,x+p['length'],y-max(p['ro0'],p['ro1']),104,
               '축길이 '+n(p['length'])+' ±'+n(self.tol['cone_axial_length_plus_minus']))
        s.vdim(y-p['ri0'],y+p['ri0'],x,x-18,'ID '+n(2*p['ri0']))
        s.vdim(y-p['ri1'],y+p['ri1'],x+p['length'],x+p['length']+18,'ID '+n(2*p['ri1']))
        self.endring(s,271,177,p['ri1'],p['ro1'])
        cone_name='후단콘' if pid=='P002' else '흡입콘'
        s.text(271,177+p['ro1']+5,'X='+n(p['x1'])+' mm 끝면 단면('+cone_name+')',2.8,BLUE,'center')
        s.text(271,177-p['ro1']-8,'전체 축방향 정투영 아님',2.8,BLUE,'center')
        s.leader((271+p['ro1']*.707,177+p['ro1']*.707),(340,226),'OD '+n(2*p['ro1'],6))
        s.text(334,211,'X0 OD '+n(2*p['ro0'],6),2.65)
        s.text(334,203,'X1 OD '+n(2*p['ro1'],6),2.65)
        s.wrap(334,191,'모든 끝면 X직각.\n양단 내경 정렬 우선.\n외면 반경단차를\n내부 스텝으로 전가 금지.',62,2.7)
        self.normal_detail(s,pid,(24,52))
        s.wrap(155,88,'전개는 법선 두께의 기하 중립면 K='+n(self.f['neutral_fraction'])+'를 사용한다. '
               '실제 중립축 이동·성형 스프링백·루트 갭·수축은 쿠폰으로 확정한다. '
               '성형 후 X'+n(p['x0'])+' 및 X'+n(p['x1'])+'에서 끝면을 마무리한다. '
               '전개 반경/중심각과 트림은 시트 '+('20' if pid=='P002' else '22')+' 참조.',241,2.8)

    def build_bend(self):
        s=self.sheet(6,'P003 연속 U180 곡관','주도 1:2 / 단면 1:1',part='P003')
        self.part_header(s,'P003','연속 맨드릴 U180 곡관 / 구매·외주 확인 필요')
        p=self.parts['P003'];cx,cy,sc=160,186,.5
        for r in [p['clr']-p['ro'],p['clr']+p['ro']]:s.arc(cx,cy,r*sc,90,270)
        for r in [p['clr']-p['ri'],p['clr']+p['ri']]:s.arc(cx,cy,r*sc,90,270,GRAY,.18,(2,1))
        s.arc(cx,cy,p['clr']*sc,90,270,GRAY,.15,(6,1,1,1))
        for yy in [-p['clr'],p['clr']]:s.line(cx,cy+(yy-p['ro'])*sc,cx,cy+(yy+p['ro'])*sc)
        s.vdim(cy-p['clr']*sc,cy+p['clr']*sc,cx,186,'축간 '+n(2*p['clr'])+' ±'+n(self.tol['bend_leg_spacing_plus_minus']))
        s.leader((cx-p['clr']*sc,cy),(48,175),'CLR '+n(p['clr'])+' ±'+n(self.tol['bend_clr_plus_minus']))
        s.text(35,235,n(p['angle'])+'° ±'+n(self.tol['bend_angle_plus_minus_deg'])+'°',3.1,BLUE)
        self.endring(s,286,188,p['ri'],p['ro'])
        s.leader((307,209),(336,226),'OD '+n(2*p['ro']))
        s.leader((307,167),(336,146),'ID '+n(2*p['ri']))
        rows=[['기준 위치','중심 ('+n(self.cx)+','+n(self.g['return_bend']['center_y_mm'])+','+n(self.az)+'); 금속 X≤'+n(self.cx)+'; 양단 접선 X'+n(self.cx)],
              ['완성 중심선 길이',n(p['length'],6)+' mm; 발주 절단재 길이가 아님'],
              ['성형 후 내경','평균 '+n(2*p['ri'])+' ±'+n(self.tol['bend_id_mean_plus_minus'])+'; 기록 목표 최소 '+n(self.tol['bend_id_minimum_recording_target'])+'; 타원도 ≤'+n(self.tol['bend_ovality_max_percent'])+'%'],
              ['실제 벽두께','명목 '+n(self.t)+' mm; 성형 후 최소벽 수치 합격기준 미정 HOLD'],
              ['제작 상태','일체형 U180 1개; 분절 엘보 대체 금지 / 대안은 개정 필요']]
        s.table(18,123,[48,332],['항목','명목 / 검사 요구'],rows,row_h=14,size=2.7)
        s.text(18,43,'토러스면은 전개 가능 면이 아니다. 곡관용 평판 전개 또는 소재 절단길이를 허위 생성하지 않는다.',2.85,RED)

    def build_service_parts(self):
        v=self.svc;p=self.parts['P007'];s=self.sheet(10,'P007 냉간 서비스 스텁','5:1',part='P007')
        self.part_header(s,'P007','OD'+n(2*p['ro'])+' / ID'+n(2*p['ri'])+' / 길이'+n(p['length'])+' — 기능성 분사기 아님')
        x,y,sc=83,110,5
        s.rect(x-p['ro']*sc,y,2*p['ro']*sc,p['length']*sc,PALE)
        for sign in [-1,1]:s.line(x+sign*p['ri']*sc,y,x+sign*p['ri']*sc,y+p['length']*sc,GRAY,.2,(2,1))
        self.center(s,x,y-7,x,y+p['length']*sc+7)
        s.vdim(y,y+p['length']*sc,x+p['ro']*sc,123,'L '+n(p['length'])+' [Z'+n(v['tip_z_mm'])+'→'+n(v['end_z_mm'])+']')
        self.endring(s,228,185,p['ri'],p['ro'],sc)
        s.leader((228+10.6,185+10.6),(274,226),'OD '+n(2*p['ro']))
        s.leader((228+5.3,185-5.3),(274,153),'ID '+n(2*p['ri']))
        s.wrap(180,125,'관벽 '+n(p['t'])+' mm는 OD/ID에서 계산된다. 몸체 판재 '+n(self.t)+' mm 규칙을 이 스텁에 적용하지 않는다. '
               '관재/봉재 공급형태와 실제 가공·고정 방법은 확인 필요.\n'
               '위치: 축 (X'+n(v['axis_x_mm'])+',Y'+n(v['axis_y_mm'])+'), +Z. 내부 끝 Z'+n(v['tip_z_mm'])+', 외부 끝 Z'+n(v['end_z_mm'])+'.\n'
               '성형된 챔버 내면 상단 Z'+n(self.az+self.parts['P001']['ri'])+'에서 '+n(self.az+self.parts['P001']['ri']-v['tip_z_mm'])+' mm 돌출. 챔버 외면 상단 Z'+n(self.az+self.parts['P001']['ro'])+'부터 끝단까지 '+n(v['end_z_mm']-self.az-self.parts['P001']['ro'])+' mm.',211,2.9)
        s.text(18,54,'HOLD: 고정·밀봉·냉간 누설계획 확정 전 포트 가공 보류. 운전 노즐/분사압력/연료 유량 사양 없음.',2.85,RED)
        s=self.sheet(11,'P008 냉간 서비스 캡','10:1',part='P008');self.part_header(s,'P008','OD'+n(v['cap_diameter_mm'])+' × '+n(self.parts['P008']['length'])+' 디스크 / 영구 냉간 밀봉 후보 HOLD')
        p=self.parts['P008'];sc=10
        s.circle(102,184,p['ro']*sc,BLACK,.35,PALE);self.center(s,62,184,142,184);self.center(s,102,144,102,224)
        s.hdim(102-p['ro']*sc,102+p['ro']*sc,154,135,'Ø '+n(2*p['ro']))
        s.rect(223,154,p['length']*sc,2*p['ro']*sc,PALE);self.center(s,215,184,242,184)
        s.hdim(223,223+p['length']*sc,214,232,'t '+n(p['length']))
        s.text(267,206,'조립 Z'+n(v['cap_z0_mm'])+' → '+n(v['cap_z1_mm']),3.1,BLUE)
        s.wrap(267,192,'명목 디스크 접촉 형상이다.\n외주 연속 TIG edge-seal 영구 냉간 폐쇄 후보.\n비드·용입·쿠폰·누설계획 HOLD.\n탈착식 캡 또는 나사식 체결로 해석하지 않는다.',127,2.9)
        s.wrap(18,96,'이 디스크가 존재하는 CAD 형상만으로 기밀 체결 또는 내압 성능을 보증할 수 없다. '
               '캡의 고정·밀봉 설계와 냉간 누설 시험계획을 확정하여 별도 개정한 후 가공한다. '
               '운전용 연료·점화 부품으로 전용하지 않는다.',378,3.0,color=RED)

    def build_welds(self):
        s=self.sheet(12,'조립 / 용접 위치 지도','1:4')
        tr=self.plan(s,(29,198),.25)
        s.text(18,257,'완성 내경 정렬 / 공정용 이음은 미승인 제안',3.6,BLUE)
        locs=[('JC04',self.cx,self.by,(31,140)),('JC01',self.parts['P001']['x0'],self.by,(73,133)),('JC02',self.parts['P001']['x1'],self.by,(127,137)),
              ('JC03',self.parts['P006']['x0'],self.by,(180,139)),('JC05',self.cx,self.g['tail']['y_mm'],(67,255))]
        for jid,x,y,lab in locs:s.leader(tr(x,y),lab,jid+' / '+self.jointref[jid])
        s.leader(tr(self.svc['axis_x_mm'],self.svc['axis_y_mm']),(102,251),'JS01-HOLD / JS02-HOLD',ORANGE)
        s.text(18,111,'길이방향 이음',3.5,BLUE)
        rows=[]
        for jid,pid in [('JL01','P001'),('JL02','P002'),('JL03','P004'),('JL04','P005'),('JL05','P006')]:
            p=self.parts[pid]
            rows.append([jid,pid,'길이 '+n(p.get('slant',p['length']))+' mm',
                         '모선 맞대기; 방위/순서/루트 갭은 지그·쿠폰에서 확정'])
        s.table(18,102,[33,24,55,268],['이음','부품','완성 이음선','공정 제안 / 상태'],rows,row_h=10.6,size=2.45)
        s.text(18,37,'U180 일체형 기본안에는 JC06-OPTION이 없다. 용접 비드/루트 갭이 형상에 숨겨져 있지 않음.',2.5,RED)
        s=self.sheet(13,'용접 이음 등록부 / 순서·검사 보류')
        s.text(18,257,'WPS 미승인  |  전류·이동속도·가스유량·루트 갭 수치 미설정',3.4,RED)
        rows=[]
        for row in self.joints:
            if row['joint_id'].endswith('JC06-OPTION'):continue
            jid=row['joint_id'].replace('V7-','')
            rows.append([jid+(' / '+self.jointref[jid] if jid in self.jointref else ''),row['parts'].replace('V7-',''),
                         row['assembly_location_mm'],row['prep_proposal'],row['inspection']])
        s.table(18,247,[30,42,77,139,92],['이음 / CAD','부품','조립 위치 / 완성치','준비 / 맞춤 제안','검사 / 기록'],rows,row_h=15,size=2.45)
        s.wrap(18,43,'내면 단차와 루트 돌출 각 ≤'+n(self.tol['joint_internal_mismatch_max'])+' mm는 냉간 기하 관리 목표다. '
               '해당 값은 용접 코드의 합격 기준, 열간 피로·크리프 수명 또는 밀봉 시험 합격을 뜻하지 않는다.',380,2.6,color=RED)

    def build_service_interface(self):
        s=self.sheet(14,'서비스 계면 / 연료·점화 미선정','서비스 단면 5:1 / 계통 NTS')
        v=self.svc;sc=5;cx=82;zbase=53
        refz=v['tip_z_mm']-4
        def zz(z):return zbase+(z-refz)*sc
        # Local chamber top walls and the fitted stub. Width is deliberately cropped.
        p=self.parts['P001'];ri=p['ri'];ro=p['ro'];y0=self.g['chamber']['z_mm']
        s.rect(29,zz(y0+ri),106,(ro-ri)*sc,PALE)
        s.rect(cx-v['outer_diameter_mm']/2*sc,zz(y0+ri),v['outer_diameter_mm']*sc,(ro-ri)*sc,'#ffffff','#ffffff',0)
        s.rect(cx-v['outer_diameter_mm']/2*sc,zz(v['tip_z_mm']),v['outer_diameter_mm']*sc,(v['end_z_mm']-v['tip_z_mm'])*sc,PALE)
        s.rect(cx-v['inner_diameter_mm']/2*sc,zz(v['tip_z_mm']),v['inner_diameter_mm']*sc,(v['end_z_mm']-v['tip_z_mm'])*sc,'#ffffff')
        s.rect(cx-v['cap_diameter_mm']/2*sc,zz(v['cap_z0_mm']),v['cap_diameter_mm']*sc,(v['cap_z1_mm']-v['cap_z0_mm'])*sc,ORANGE,BLACK)
        self.center(s,cx,zz(v['tip_z_mm']-2),cx,zz(v['cap_z1_mm']+2))
        levels=[(v['tip_z_mm'],'내부 끝'),(y0+ri,'내면 상단'),(y0+ro,'외면 상단'),
                (v['end_z_mm'],'스텁 끝/캡 밑면'),(v['cap_z1_mm'],'캡 윗면')]
        for z,name in levels:
            label=name+' Z'+n(z)
            s.line(109,zz(z),146,zz(z),BLUE,.15);s.text(149,zz(z)-.8,label,2.6,BLUE)
        s.text(22,243,'축 X'+n(v['axis_x_mm'])+' / Y'+n(v['axis_y_mm'])+' / +Z',3.0,BLUE)
        s.text(22,234,'중심선 절단면; 구멍 테두리는 3D 교선',2.6)
        s.text(22,46,'삽입 '+n(y0+ri-v['tip_z_mm'])+' mm / 외면부터 '+n(v['end_z_mm']-y0-ro)+' mm / 스텁 벽 '+n(self.parts['P007']['t'])+' mm',2.55)
        s.text(239,251,'실제 운전 계통: 미선정 / HOLD',3.4,RED)
        boxes=[(244,210,'연료 종류 / 물성','미정'),(244,169,'탱크·차단·공급','압력 / 유량 / 배압 미정'),
               (244,128,'분사기 / 노즐','모델 / 분무각 / 입도 / 곡선 미정'),(244,87,'연소·점화 계면','위치 / 점화기 / 체결 / 밀봉 미정')]
        for x,y,a,b in boxes:
            s.rect(x,y,147,29,PALE,RED,.3);s.text(x+5,y+18,a,3.1,RED);s.text(x+5,y+7,b,2.7)
        for yy in [210,169,128]:s.arrow(317,yy,317,yy-12,RED)
        s.wrap(230,65,'왼쪽 P007/P008 냉간 서비스 형상은 오른쪽 작동 분사기를 대신하지 않는다. '
               '실제 연료·노즐 선정 전 압력/오리피스/분사각/연료 유량 수치를 정하지 않는다.',168,2.8,color=RED)

    def catalog_parts(self):
        if not self.catalog:return {}
        raw=self.catalog.get('parts',[])
        if isinstance(raw,dict):return raw
        return {p.get('part_id',p.get('id')):p for p in raw}

    def build_bom(self):
        s=self.sheet(15,'부품 명세 / 제작·구매 상태')
        s.text(18,257,'물리 부품 8개  |  310S는 후보 재료  |  실제 공급·재료 로트 확인 필요',3.4,BLUE)
        cats=self.catalog_parts();rows=[];self.bom_report=[]
        for row in self.bom_source:
            pid=row['part_id'].replace('V7-','')
            if pid not in self.parts:continue
            p=self.parts[pid]
            cat=cats.get(pid,cats.get('V7-'+pid,{}))
            mass=cat.get('nominal_mass_kg',cat.get('mass_kg'))
            mass_text=n(mass,5) if mass is not None else n(p['mass'],5)+'*'
            self.bom_report.append({'part_id':pid,'quantity':int(row['quantity']),'name_KO':row['name_KO'],
                       'nominal_mass_kg':mass if mass is not None else p['mass'],
                       'mass_source':'EXACT_CAD_BOOLEAN_VOLUME' if mass is not None else 'GROSS_ANALYTIC_SHELL_BEFORE_SERVICE_HOLE',
                       'material_candidate':row['material_candidate'],'process_status':row['status'],
                       'master_sha256':self.master_sha})
            rows.append([pid,row['quantity'],row['name_KO'],row['finished_internal_dimensions_mm'],
                         mass_text,row['make_or_buy'],row['status']])
        s.table(18,246,[19,12,39,88,27,101,94],['ID','수량','이름','명목 완성치 mm','질량 kg','제작 / 구매 제안','상태 / 제한'],rows,row_h=18.5,size=2.6)
        if all(row['mass_source']=='EXACT_CAD_BOOLEAN_VOLUME' for row in self.bom_report):
            mass=sum(row['nominal_mass_kg']*row['quantity'] for row in self.bom_report)
            s.text(18,66,'정확 CAD 8개 부품 명목 질량 합계: '+n(mass,8)+' kg  |  서비스 관통구멍 제거 포함, 용접 비드·부착물·가공 감육 제외.',2.7)
            s.text(18,56,'체적 × 명목 밀도 '+n(self.rho)+' kg/m³. 실제 완성 중량 기록: __________________ kg',2.85)
        else:
            s.text(18,66,'* 해석 표면의 총 셸 질량. 서비스 관통구멍 제거 전 값이며 용접/가공 감육/부착물/트림·스크랩 제외.',2.7)
            s.text(18,56,'주요 6개 셸 명목 합계: '+n(sum(self.parts[k]['mass'] for k in ['P001','P002','P003','P004','P005','P006']),6)+' kg. 실제 완성 중량 기록: __________________ kg',2.85)
        s.text(18,44,'지그/지지대·연료·점화·탱크·차량은 이 BOM의 물리 부품 합계에 포함하지 않음. 구매 견적 미확정.',2.8,RED)

    def build_inspection(self):
        s=self.sheet(16,'냉간 기하 검사 / 실측 기록지')
        s.text(18,257,'부품/로트 __________  검사자 __________  날짜 __________  온도 ______ °C  계기/분해능 __________',3.0)
        p=self.parts;t=self.tol
        rows=[['P001','내경 / 길이',f"{n(2*p['P001']['ri'])} ±{n(t['chamber_id_plus_minus'])} / {n(p['P001']['length'])} ±{n(t['chamber_length_plus_minus'])}",'축 3곳, 0/90° 내경; 양단 길이','________ / ________'],
              ['P002','양끝 내경 / 축길이',f"{n(2*p['P002']['ri0'])}→{n(2*p['P002']['ri1'])} / {n(p['P002']['length'])} ±{n(t['cone_axial_length_plus_minus'])}",'내경 게이지 / X직각 끝면 지그','________ / ________'],
              ['P003','CLR / 각도',f"{n(p['P003']['clr'])} ±{n(t['bend_clr_plus_minus'])} / {n(p['P003']['angle'])} ±{n(t['bend_angle_plus_minus_deg'])}°",'접선 지그 / 템플릿 / CMM','________ / ________'],
              ['P003','다리 간격',f"{n(2*p['P003']['clr'])} ±{n(t['bend_leg_spacing_plus_minus'])}",'양 접선 중심축 간격','__________________'],
              ['P003','평균 ID / 최소 ID',f"{n(2*p['P003']['ri'])} ±{n(t['bend_id_mean_plus_minus'])} / 기록목표 ≥{n(t['bend_id_minimum_recording_target'])}",'0/45/90/135/180° 단면','__________________'],
              ['P003','타원도',f"(Dmax−Dmin)/{n(2*p['P003']['ri'])} ≤{n(t['bend_ovality_max_percent'])}%",'Dmax/Dmin 원자료와 위치 기록','__________________'],
              ['P004','내경 / 길이',f"{n(2*p['P004']['ri'])} ±{n(t['tail_id_plus_minus'])} / {n(p['P004']['length'])} ±{n(t['tail_length_plus_minus'])}",'양단/중앙 내경 / 길이','________ / ________'],
              ['P005','양끝 내경 / 축길이',f"{n(2*p['P005']['ri0'])}→{n(2*p['P005']['ri1'])} / {n(p['P005']['length'])} ±{n(t['cone_axial_length_plus_minus'])}",'내경 게이지 / X직각 끝면 지그','________ / ________'],
              ['P006','내경 / 길이',f"{n(2*p['P006']['ri'])} ±{n(t['inlet_id_plus_minus'])} / {n(p['P006']['length'])} ±{n(t['inlet_length_plus_minus'])}",'축 3곳, 0/90° 내경; 길이','________ / ________'],
              ['조립','개구 위치 X',f"흡입{n(p['P006']['x1'])} / 배기{n(p['P004']['x1'])} 각 ±{n(t['assembly_mouth_axial_position_plus_minus'])}",'냉각·클램프 해제 후 기준면 측정','________ / ________'],
              ['조립','끝면 직각 / 직진',f"{n(t['straight_end_squareness_mm_per_100mm'])}/100 / 배기관 {n(t['straight_axis_straightness_over_tail_mm'])}/{n(p['P004']['length'])}",'정반/축 지그 / 원시 편차 기록','________ / ________'],
              ['P007/8','축 / 높이',f"X{n(self.svc['axis_x_mm'])} Y{n(self.svc['axis_y_mm'])} ±{n(t['service_axis_position_plus_minus'])}; Z{n(self.svc['tip_z_mm'])}/{n(self.svc['end_z_mm'])}/{n(self.svc['cap_z1_mm'])}",'포트 가공 HOLD; 실제 고정계면 대조','__________________']]
        s.table(18,246,[24,45,107,106,98],['대상','항목','제안 냉간 관리목표 mm','방법 / 기록 위치','실측값 / 기록번호'],rows,row_h=15.5,size=2.65)
        s.text(18,47,'이 공차는 열간·음향 성능 자격이 아니다. 실제 판두께와 곡관 성형 후 최소벽은 다음 시트에 별도 기록한다.',2.7,RED)
        s=self.sheet(17,'재료 / 공정 / 밀봉 검사와 보류 기록')
        s.text(18,257,'기하 목표 달성과 실제 공정·열간 승인 상태를 따로 기록한다.',3.3,RED)
        ids={'I01','I02','I04','I13','I14','I15','I17','I18','I19','I20'}
        rows=[]
        for row in self.inspection:
            if row['inspection_id'] not in ids:continue
            rows.append([row['inspection_id'],row['feature'],row['proposed_cold_target'],
                         row['record'],'미측정 / HOLD\n기록: __________'])
        s.table(18,246,[16,37,153,100,74],['ID','항목','제안 / HOLD 조건','필요 원자료 / 기록','실측 / 판정'],rows,row_h=18.5,size=2.55)
        s.wrap(18,48,'누설 시험의 차압·시간·누설률 기준은 미정이다. C5/C6 계산의 압력값을 시험 압력으로 전용하지 않는다. '
               '지원 지그의 상온 이동을 열간 지지 설계 승인으로 해석하지 않는다.',380,2.75,color=RED)

    def build_provenance(self):
        s=self.sheet(18,'개정 / 출처 / 재생성 / 디지털 검증')
        s.text(18,257,self.rev+' — 최초 명목 몸체 제작 검토 개정',3.6,BLUE)
        rows=[['권위 파일','01_parameters/master.json',self.master_sha],
              ['이전 내부 유로','../C5_Integrated_Pulsejet/shared/parameters.json',self.master['source']['parameters_sha256']],
              ['제조 제안','04_manufacturing/geometric_developments.json',sha(self.man/'geometric_developments.json')],
              ['용접/검사','04_manufacturing/joint_map.csv / cold_inspection_sheet.csv','별도 source_manifest.json에 파일별 전체 SHA256'],
              ['CAD 계약','02_cad/drawing_features.json / part_catalog.json','생성 시 존재하는 계약을 cad_contract_check.json에 대조 기록'],
              ['도면 생성기','03_drawings/build_drawings.py',sha(__file__)]]
        s.table(18,244,[34,150,196],['역할','경로 (C7 기준)','SHA256 / 상태'],rows,row_h=16,size=2.4)
        s.text(18,135,'재생성',3.5,BLUE)
        s.text(18,126,'python3 Valveless/C7_Fabrication/03_drawings/build_drawings.py',3.0)
        s.wrap(18,115,'치수 원장 dimension_ledger.json/.csv에는 부품, 단위, master 경로, 계산식과 원본 해시가 들어 있다. '
               '도면 표시값은 보통 소수 3자리, 전체 계산값은 원장에 보존한다. DXF는 mm 원좌표의 LINE/ARC 엔티티다. '
               'SVG에는 한글 TrueType 부분집합을 포함하고 PDF에도 글꼴을 포함한다.',380,2.85)
        s.text(18,85,'검증 범위',3.5,BLUE)
        s.wrap(18,76,'도면 페이지 수/용지 크기, 한글 텍스트 추출, 1:1 패턴 변환, DXF 단위와 순/트림 치수, '
               '콘 법선 두께/외면 단차, 제조 전개 대조와 CAD 계약 값 대조를 디지털 확인한다. '
               '실물 공차·조립성·밀봉·강도·고온 변형·작동·추력·소음·임무 지속시간은 이 검증의 범위 밖이다.',380,2.85,color=RED)
        s.text(18,44,'실제 제작 변경, 재료 대체, 두 90° 곡관 대안, 연료/점화 포트 추가는 master 개정과 전체 재생성이 필요하다.',2.75)

    def pattern_geometry(self,pid):
        p=self.parts[pid];a=self.f['trim_allowance_mm']
        if 'wrap' in p:
            L,W=p['length'],p['wrap']
            return {'type':'rectangle','net':{'x0':0,'y0':0,'x1':L,'y1':W},
                    'trim':{'x0':-a,'y0':-a,'x1':L+a,'y1':W+a},
                    'bbox':[-a,-a,L+a,W+a],'area_net':L*W}
        r,R,h=p['sector_inner'],p['sector_outer'],p['theta']/2
        ri,ro=r-a,R+a
        hi=h+math.asin(a/ri);ho=h+math.asin(a/ro)
        inner_start=pxy(ri,-hi);inner_end=pxy(ri,hi)
        outer_start=pxy(ro,-ho);outer_end=pxy(ro,ho)
        candidates=[*inner_start,*inner_end,*outer_start,*outer_end]
        # Arc extrema, not sampled vertices.
        pts=[inner_start,inner_end,outer_start,outer_end]
        for rr,hh in [(ri,hi),(ro,ho)]:
            for aa in [-math.pi,-math.pi/2,0,math.pi/2,math.pi]:
                if -hh<=aa<=hh:pts.append(pxy(rr,aa))
        return {'type':'annular_sector','net':{'ri':r,'ro':R,'h':h},
                'trim':{'ri':ri,'ro':ro,'hi':hi,'ho':ho,
                        'inner_start':inner_start,'inner_end':inner_end,
                        'outer_start':outer_start,'outer_end':outer_end},
                'bbox':[min(q[0] for q in pts),min(q[1] for q in pts),
                        max(q[0] for q in pts),max(q[1] for q in pts)],
                'area_net':p['net_area']}

    def pattern_dxf(self,pid,geom):
        dest=HERE/'flat_patterns';dest.mkdir(exist_ok=True)
        doc=ezdxf.new('R2010');doc.units=ezdxf.units.MM
        doc.header['$INSUNITS']=4;doc.header['$MEASUREMENT']=1
        for name,color in [('NET_GEOMETRY',5),('TRIM_ALLOWANCE',30),('DIMENSIONS',3),('TEXT',7)]:
            doc.layers.new(name,dxfattribs={'color':color})
        m=doc.modelspace()
        def rect(q,layer):
            points=[(q['x0'],q['y0']),(q['x1'],q['y0']),(q['x1'],q['y1']),(q['x0'],q['y1'])]
            for p1,p2 in zip(points,points[1:]+points[:1]):m.add_line(p1,p2,dxfattribs={'layer':layer})
        if geom['type']=='rectangle':
            rect(geom['net'],'NET_GEOMETRY');rect(geom['trim'],'TRIM_ALLOWANCE')
        else:
            for layer,key in [('NET_GEOMETRY','net'),('TRIM_ALLOWANCE','trim')]:
                q=geom[key]
                if key=='net':ri,ro,hi,ho=q['ri'],q['ro'],q['h'],q['h']
                else:ri,ro,hi,ho=q['ri'],q['ro'],q['hi'],q['ho']
                for rr,hh in [(ri,hi),(ro,ho)]:m.add_arc((0,0),rr,math.degrees(-hh)%360,math.degrees(hh)%360,dxfattribs={'layer':layer})
                for sign in [-1,1]:m.add_line(pxy(ri,sign*hi),pxy(ro,sign*ho),dxfattribs={'layer':layer})
        bb=geom['bbox']
        m.add_text(f'{pid} | mm | 1:1 | {self.rev}',dxfattribs={'height':3,'layer':'TEXT'}).set_placement((bb[0],bb[3]+12))
        m.add_text('NOMINAL REVIEW - NOT MACHINE READY - HOT HOLD',dxfattribs={'height':2.5,'layer':'TEXT'}).set_placement((bb[0],bb[3]+7))
        m.add_text('NET_GEOMETRY / TRIM_ALLOWANCE = '+n(self.f['trim_allowance_mm'])+'mm normal offset; no kerf compensation',dxfattribs={'height':2.5,'layer':'TEXT'}).set_placement((bb[0],bb[1]-12))
        # 100mm validation bar is a separate dimension layer, never cut geometry.
        yy=bb[1]-20
        m.add_line((bb[0],yy),(bb[0]+100,yy),dxfattribs={'layer':'DIMENSIONS'})
        for xx in [bb[0],bb[0]+100]:m.add_line((xx,yy-2),(xx,yy+2),dxfattribs={'layer':'DIMENSIONS'})
        m.add_text('100 mm SCALE CHECK',dxfattribs={'height':2.5,'layer':'DIMENSIONS'}).set_placement((bb[0],yy-6))
        doc.saveas(dest/f'{pid}_flat_1to1_mm.dxf')

    def build_patterns(self,export_dxf=True):
        self.patterns={}
        specs=[(19,'P001',(420,500)),(20,'P002',(420,297)),(21,'P004',(1350,297)),
               (22,'P005',(420,330)),(23,'P006',(420,297))]
        for num,pid,size in specs:
            p=self.parts[pid];g=self.pattern_geometry(pid);self.patterns[pid]=g
            if export_dxf:self.pattern_dxf(pid,g)
            s=self.sheet(num,f'{pid} 정확 전개 / NET + '+n(self.f['trim_allowance_mm'])+' mm TRIM','1:1 / 100%',size,pid)
            if pid in ['P002','P005']:
                s.wrap(230,s.h-34,'실제 크기 인쇄: 100% / 페이지 맞춤 금지\n검정 바를 실측 / 명목 검토용',165,2.7,4.2,RED)
            else:
                s.text(18,s.h-33,'실제 크기 인쇄: 100% / 페이지 맞춤 금지  |  검정 바를 실측  |  절단폭·용접수축 보정 전 명목 검토용',3.0,RED)
            bb=g['bbox']
            # Exact 1 drawing-mm = 1 paper-mm: translation only.
            if pid=='P001':ox,oy=37-bb[0],85-bb[1]
            elif pid=='P004':ox,oy=32-bb[0],63-bb[1]
            elif pid in ['P002','P005']:ox,oy=43-bb[0],40-bb[1]
            else:ox,oy=42-bb[0],99-bb[1]
            if g['type']=='rectangle':
                q=g['net'];r=g['trim']
                s.rect(ox+r['x0'],oy+r['y0'],r['x1']-r['x0'],r['y1']-r['y0'],None,ORANGE,.3)
                s.rect(ox,oy,q['x1'],q['y1'],None,BLUE,.3)
                s.hdim(ox,ox+q['x1'],oy,oy-12,'순길이 '+n(q['x1']))
                s.vdim(oy,oy+q['y1'],ox,ox-13,'순둘레 '+n(q['y1'],6))
                s.text(ox+3,oy+6,'NET_GEOMETRY',3.0,BLUE)
                if pid=='P004':
                    s.text(715,274,'블랭크 '+n(bb[2]-bb[0])+' × '+n(bb[3]-bb[1],6)+' mm  |  용지 1350 × 297 mm',3.0,ORANGE)
                    notes_x,notes_y,notes_w=1030,47,293
                elif pid=='P001':notes_x,notes_y,notes_w=37,70,365
                else:notes_x,notes_y,notes_w=255,216,139
            else:
                for key,color in [('net',BLUE),('trim',ORANGE)]:
                    q=g[key]
                    ri,ro=q['ri'],q['ro'];hi=q.get('hi',q.get('h'));ho=q.get('ho',q.get('h'))
                    s.arc(ox,oy,ri,math.degrees(-hi),math.degrees(hi),color,.3)
                    s.arc(ox,oy,ro,math.degrees(-ho),math.degrees(ho),color,.3)
                    for sign in [-1,1]:
                        a=pxy(ri,sign*hi);b=pxy(ro,sign*ho)
                        s.line(ox+a[0],oy+a[1],ox+b[0],oy+b[1],color,.3)
                s.text(230,241,'전개 중립면 기하',3.2,BLUE)
                s.text(230,230,'R안 '+n(p['sector_inner'],6)+' mm',3.0)
                s.text(230,219,'R밖 '+n(p['sector_outer'],6)+' mm',3.0)
                s.text(230,208,'중심각 '+n(math.degrees(p['theta']),6)+'°',3.0)
                s.text(230,197,'모선 '+n(p['slant'],6)+' mm',3.0)
                av=n(self.f['trim_allowance_mm'])
                s.text(230,182,'TRIM: 경계 법선 바깥으로 '+av+' mm',2.75,ORANGE)
                s.wrap(230,172,'트림 동심호: R밖+'+av+' / R안−'+av+'.\n양 모선은 평행하게 '+av+' mm 이동.\n따라서 트림 모선은 원점에 모이지 않는다.\n단순 섹터각 확대와 혼동하지 않는다.',163,2.75)
                s.text(230,137,'블랭크 외접치 '+n(bb[2]-bb[0],6)+' × '+n(bb[3]-bb[1],6),2.75,ORANGE)
                notes_x,notes_y,notes_w=230,119,163
            notes='법선 '+n(self.t)+' mm / 기하 K='+n(self.f['neutral_fraction'])+'. 실제 판두께·성형 중립축·절단폭·용접 수축은 미측정. NET은 완성 기하 기준, TRIM은 제거 여유이며 이음 겹침이 아니다. 포트 절단선 없음. 가공 승인 HOLD.'
            s.wrap(notes_x,notes_y,notes,notes_w,2.5,3.9,RED)
            # Sheet calibration bar; exact 100 mm, no scaling.
            bx,by=(s.w-155,48) if pid!='P004' else (45,46)
            s.line(bx,by,bx+100,by,BLACK,.7)
            s.line(bx,by-2,bx,by+2);s.line(bx+100,by-2,bx+100,by+2)
            s.text(bx+50,by+4,'100 mm 인쇄 검정 바',2.7,BLACK,'center')
            g['sheet_number']=num;g['paper_mm']=list(size);g['paper_translation_mm']=[ox,oy]
            g['master_sha256']=self.master_sha

    def build(self,export_patterns=True):
        self.build_basis();self.build_ga();self.build_iso_sections()
        self.build_cylinder_part(4,'P001','P001 연소실 원통',.5,.5)
        self.build_cone_part(5,'P002','P002 후단 전이콘')
        self.build_bend()
        self.build_cylinder_part(7,'P004','P004 배기 직관',.25,1)
        self.build_cone_part(8,'P005','P005 흡입 전이콘')
        self.build_cylinder_part(9,'P006','P006 흡입 직관',1,1)
        self.build_service_parts();self.build_welds();self.build_service_interface()
        self.build_bom();self.build_inspection();self.build_provenance();self.build_patterns(export_patterns)

    def save_data(self):
        write_json(HERE/'dimension_ledger.json',{'schema':'C7_drawing_dimensions_v1','units':'mm unless specified',
                    'master_path':'../01_parameters/master.json','master_sha256':self.master_sha,'dimensions':self.ledger})
        with (HERE/'dimension_ledger.csv').open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=self.ledger[0].keys());w.writeheader()
            for row in self.ledger:
                q=dict(row);q['master_refs']=';'.join(q['master_refs']);w.writerow(q)
        write_json(HERE/'flat_pattern_geometry.json',self.patterns)
        write_json(HERE/'YZ_projection_features.json',self.yz_projection)
        write_json(HERE/'bom.json',{'master_sha256':self.master_sha,'parts':self.bom_report,
                    'total_nominal_mass_kg':sum(row['nominal_mass_kg']*row['quantity'] for row in self.bom_report),
                    'excludes':['weld filler/beads','formed stock variation','mounts','fuel/ignition/feed','cart','trim/purchase scrap']})
        with (HERE/'bom.csv').open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=self.bom_report[0].keys());w.writeheader();w.writerows(self.bom_report)
        write_json(HERE/'joint_id_cross_reference.json',{'master_sha256':self.master_sha,
                    'manufacturing_to_CAD':self.jointref,
                    'longitudinal_seams':'JL01..JL05 process lines, not separate physical BRep joints',
                    'excluded':'JC06-OPTION absent from the continuous U180 baseline'})
        rows=[]
        for row in self.inspection:
            q=dict(row);q.update(measured_value='',instrument_id='',inspector='',date='',record_id='',disposition='HOLD_UNMEASURED')
            rows.append(q)
        with (HERE/'inspection_measurement_sheet.csv').open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
        sources=[MASTER_PATH,self.man/'geometric_developments.json',self.man/'joint_map.csv',
                 self.man/'cold_inspection_sheet.csv',self.man/'part_list.csv',Path(__file__)]
        if self.cad_path.exists():sources.append(self.cad_path)
        if self.catalog_path.exists():sources.append(self.catalog_path)
        write_json(HERE/'source_manifest.json',{'master_sha256':self.master_sha,
                   'files':[{'path':str(p.relative_to(ROOT.parent)),'sha256':sha(p)} for p in sources]})
        write_json(HERE/'sheet_index.json',{'master_sha256':self.master_sha,'sheet_count':len(self.sheets),
                  'sheets':[{'sheet':s.number,'title_KO':s.title,'scale':s.scale,'paper_mm':[s.w,s.h],
                             'pdf':f'sheets/{s.number:02d}.pdf','svg':f'sheets/{s.number:02d}.svg',
                             'png':f'previews/{s.number:02d}.png'} for s in self.sheets]})

    def export(self,font_path):
        sheets=HERE/'sheets';sheets.mkdir(exist_ok=True)
        previews=HERE/'previews';previews.mkdir(exist_ok=True)
        pdfpath=HERE/'C7_Valveless_Fabrication_Review_KO.pdf'
        c=canvas.Canvas(str(pdfpath),pageCompression=1)
        c.setTitle('Valveless C7 명목 제작 검토 도면 | NOT AS BUILT')
        c.setAuthor('C7 frozen master derived engineering drawings')
        font_b64=base64.b64encode(font_path.read_bytes()).decode()
        for s in self.sheets:
            s.render_pdf(c)
            single=canvas.Canvas(str(sheets/f'{s.number:02d}.pdf'),pageCompression=1)
            single.setTitle(f'{s.number:02d} {s.title} | {self.rev}');s.render_pdf(single);single.save()
            s.render_svg(sheets/f'{s.number:02d}.svg',font_b64)
        c.save()
        doc=fitz.open(pdfpath)
        extracted=[]
        for i,page in enumerate(doc):
            extracted.append(f'\n=== SHEET {i+1:02d} ===\n'+page.get_text())
            pix=page.get_pixmap(matrix=fitz.Matrix(100/72,100/72),alpha=False)
            pix.save(str(previews/f'{i+1:02d}.png'))
        (HERE/'pdf_text_extracted.txt').write_text('\n'.join(extracted),encoding='utf-8')
        thumbs=[]
        font=ImageFont.truetype(str(font_path),20)
        for i in range(len(self.sheets)):
            im=Image.open(previews/f'{i+1:02d}.png').convert('RGB');im.thumbnail((470,330))
            cell=Image.new('RGB',(500,370),'white');cell.paste(im,((500-im.width)//2,25+(330-im.height)//2))
            ImageDraw.Draw(cell).text((12,2),f'{i+1:02d}  {self.sheets[i].title}',font=font,fill='#15232b')
            thumbs.append(cell)
        contact=Image.new('RGB',(2000,math.ceil(len(thumbs)/4)*370),'#d7e1e5')
        for i,im in enumerate(thumbs):contact.paste(im,((i%4)*500,(i//4)*370))
        contact.save(previews/'CONTACT_SHEETS.png')
        return pdfpath


def main():
    font=font_prepare()
    d=Drawings();d.build();d.save_data();pdf=d.export(font)
    print(json.dumps({'pdf':str(pdf),'sheets':len(d.sheets),'dimensions':len(d.ledger),
                      'patterns':list(d.patterns),'master_sha256':d.master_sha},ensure_ascii=False))


if __name__=='__main__':
    main()
