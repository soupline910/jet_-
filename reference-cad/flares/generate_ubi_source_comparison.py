"""Preserve original UBI flat callouts; compare to finished-OD neutral development.
Does not overwrite either definition or invent chamber/inlet interface geometry.
"""
from pathlib import Path
import json,math,csv
import numpy as np
import cadquery as cq
import ezdxf
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon,Arc,Rectangle
from matplotlib.collections import PolyCollection
from matplotlib import font_manager
from xml.sax.saxutils import escape
import source_shell_pipeline as shell

BASE=Path(__file__).resolve().parent
P=BASE/'ubi_flare_pack'
inputs=json.loads((BASE/'ubi_verified_flare_parts.json').read_text())
font='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
plt.rcParams['font.family']=font_manager.FontProperties(fname=font).get_name()
plt.rcParams['axes.unicode_minus']=False
plt.rcParams['font.size']=9
INK='#20374b';ORIG='#24806f';CALC='#247fad';GRAY='#6a8292'
manifest=[]

def sector_points(ri,ro,angle,center=(0,0)):
    a=np.linspace(-angle/2,angle/2,400)
    return np.concatenate([np.c_[ro*np.cos(a),ro*np.sin(a)],np.c_[ri*np.cos(a[::-1]),ri*np.sin(a[::-1])]])+np.asarray(center)

def original_export(raw):
    pid=raw['part_id'];src=raw['source_flat_pattern'];ri=src['inner_radius_mm'];ro=src['outer_radius_mm'];theta=math.radians(src['included_angle_deg'])
    calc={'pattern_type':'annular_sector','sector_inner_radius_mm':ri,'sector_outer_radius_mm':ro,'sector_angle_rad':theta}
    flat=shell._flat_geometry(calc)
    folder=P/'ORIGINAL_SOURCE'/pid;folder.mkdir(parents=True,exist_ok=True)
    name=pid+'_original_source_blank'
    doc=ezdxf.new('R2018');doc.units=4;doc.header['$MEASUREMENT']=1;doc.layers.new('CUT',dxfattribs={'color':7})
    m=doc.modelspace();attr={'layer':'CUT'}
    for radius in [ri,ro]:m.add_arc(flat['center'],radius,start_angle=-src['included_angle_deg']/2,end_angle=src['included_angle_deg']/2,dxfattribs=attr)
    for which in ['start','end']:m.add_line(flat['inner_'+which],flat['outer_'+which],dxfattribs=attr)
    doc.saveas(folder/(name+'.dxf'))
    os,oe,ie,ins=[flat[k] for k in ['outer_start','outer_end','inner_end','inner_start']]
    large=int(theta>math.pi)
    path=f'M {os[0]:.17g},{os[1]:.17g} A {ro:.17g},{ro:.17g} 0 {large} 1 {oe[0]:.17g},{oe[1]:.17g} L {ie[0]:.17g},{ie[1]:.17g} A {ri:.17g},{ri:.17g} 0 {large} 0 {ins[0]:.17g},{ins[1]:.17g} Z'
    svg=f'''<svg xmlns="http://www.w3.org/2000/svg" width="{flat['width']+2:.17g}mm" height="{flat['height']+2:.17g}mm" viewBox="-1 -1 {flat['width']+2:.17g} {flat['height']+2:.17g}">
<title>{pid} ORIGINAL SOURCE BLANK — quoted radii and angle, not calculated neutral development</title>
<desc>{escape(raw['source_figure_or_page'])}. Original R{ri}, R{ro}, angle {src['included_angle_deg']}deg. Cut-edge compensation, seam and trim convention unspecified in drawing. One SVG unit is one millimetre.</desc>
<path d="{path}" fill="none" stroke="black" stroke-width="0.18"/>
</svg>'''
    (folder/(name+'.svg')).write_text(svg,encoding='utf8')
    meta={'part_id':pid,'source_url':raw['source_url'],'source_figure_or_page':raw['source_figure_or_page'],'source_original_flat_callouts':src,'definition':'EXACT ORIGINAL QUOTED SECTOR. No substitution of calculated neutral radii/angle.','units':'mm','allowance_status':'Original seam/trim/kerf convention not specified in quoted drawing. No extra allowance invented.','flat_bounds_mm':[flat['width'],flat['height']],'manufacture_validated':False}
    (folder/'source_blank_metadata.json').write_text(json.dumps(meta,indent=2),encoding='utf8')
    return src,flat

def dimension(ax,a,b,label,offset,vertical=False):
    if vertical:
        x=max(a[0],b[0])+offset
        ax.plot([a[0],x],[a[1],a[1]],color=INK,lw=.6);ax.plot([b[0],x],[b[1],b[1]],color=INK,lw=.6)
        ax.annotate('',xy=(x,a[1]),xytext=(x,b[1]),arrowprops={'arrowstyle':'<->','color':INK,'lw':.8,'shrinkA':0,'shrinkB':0})
        ax.text(x+2,(a[1]+b[1])/2,label,color=INK,fontsize=9,va='center',bbox={'fc':'white','ec':'none','pad':1})
    else:
        y=max(a[1],b[1])+offset
        ax.plot([a[0],a[0]],[a[1],y],color=INK,lw=.6);ax.plot([b[0],b[0]],[b[1],y],color=INK,lw=.6)
        ax.annotate('',xy=(a[0],y),xytext=(b[0],y),arrowprops={'arrowstyle':'<->','color':INK,'lw':.8,'shrinkA':0,'shrinkB':0})
        ax.text((a[0]+b[0])/2,y+2,label,color=INK,fontsize=9,ha='center',bbox={'fc':'white','ec':'none','pad':1})

for raw in inputs['parts']:
    pid=raw['part_id'];part=shell.validate_part(raw);calc=shell.calculate_development(part);solid=shell.build_solid(part)
    src,flat=original_export(raw)
    folder=P/'DRAWINGS';folder.mkdir(exist_ok=True)
    ri,ro,theta=src['inner_radius_mm'],src['outer_radius_mm'],math.radians(src['included_angle_deg'])
    sourceS=ro-ri;sourceDr=sourceS*theta/(2*math.pi);sourceL=math.sqrt(sourceS**2-sourceDr**2)
    sourceOffset=part.thickness*sourceS/sourceL
    impliedSmall=2*ri*theta/(2*math.pi)+sourceOffset;impliedLarge=2*ro*theta/(2*math.pi)+sourceOffset
    comparison={'part_id':pid,'finished_OD_start_mm':2*part.outer_r0,'finished_OD_end_mm':2*part.outer_r1,'finished_axial_length_mm':part.length,'wall_normal_mm':part.thickness,'original_source_flat':src,'calculated_neutral_flat':{'inner_radius_mm':calc['sector_inner_radius_mm'],'outer_radius_mm':calc['sector_outer_radius_mm'],'included_angle_deg':calc['sector_angle_deg']},'original_flat_rolled_as_mid_surface_only':{'axial_length_mm':sourceL,'small_finished_OD_mm':impliedSmall,'large_finished_OD_mm':impliedLarge,'interpretation':'Calculation only, assumes quoted sector is neutral mid-surface, seam/trim zero; source does not confirm that convention.'},'source_flat_vs_calculated_delta':{'inner_radius_mm':ri-calc['sector_inner_radius_mm'],'outer_radius_mm':ro-calc['sector_outer_radius_mm'],'included_angle_deg':src['included_angle_deg']-calc['sector_angle_deg']},'release_status':'Do not mix original-source blank and calculated-neutral blank. Resolve forming basis before releasing a fabrication process.'}
    manifest.append(comparison)
    fig=plt.figure(figsize=(420/25.4,297/25.4),facecolor='white');bg=fig.add_axes([0,0,1,1]);bg.axis('off')
    bg.add_patch(Rectangle((0,.915),1,.085,color=INK))
    bg.text(.03,.964,pid+'  '+raw['name'].upper()+' — SOURCE / FORMING COMPARISON',color='white',fontsize=18,weight='bold',va='center')
    bg.text(.03,.932,'원본 치수 기반 완성 형상과 원본 전개 / 계산 중립면 전개를 분리한 부품 자료 | mm',color='#d7e6ef',fontsize=10,va='center')
    bg.text(.97,.95,'REV A / 2026-10-11\nPART GEOMETRY PROPOSAL',color='#ffca85',fontsize=10,ha='right',va='center')
    # Finished part axial section.
    ax=fig.add_axes([.055,.55,.42,.32]);ax.axis('off');ax.set_aspect('equal')
    L=part.length;R0=part.outer_r0;R1=part.outer_r1
    for sign in [-1,1]:
        ax.add_patch(Polygon([(0,sign*R0),(L,sign*R1),(L,sign*part.inner_r1),(0,sign*part.inner_r0)],fc='#b7ccd9',ec=INK,lw=1))
    ax.plot([-8,L+8],[0,0],color=GRAY,lw=.6,ls='-.')
    dimension(ax,(0,-R0),(L,-R1),f'L {L:g}',-18)
    dimension(ax,(0,-R0),(0,R0),f'Ø{2*R0:g} OD',-14,True)
    dimension(ax,(L,-R1),(L,R1),f'Ø{2*R1:g} OD',15,True)
    ax.text(L/2,R1+22,f'Normal wall t = {part.thickness:g} mm',ha='center',fontsize=10,color=INK,weight='bold')
    ax.set_xlim(-35,L+55);ax.set_ylim(-R1-35,R1+45)
    bg.text(.055,.877,'FINISHED SECTION / 완성 단면 — 원본 OD·L',color=INK,fontsize=10,weight='bold')
    # Editable CAD mesh rendered axonometrically from the same exact solid.
    ax3=fig.add_axes([.57,.59,.34,.275]);ax3.axis('off');ax3.set_aspect('equal')
    verts,tris=solid.tessellate(.08);v=np.array([[q.x,q.y,q.z] for q in verts]);projection=np.array([[.85,.63,0],[.18,-.25,.95]])
    look=np.cross(projection[0],projection[1]);look/=np.linalg.norm(look);polys=[]
    for tri in tris:
        q=v[list(tri)];n=np.cross(q[1]-q[0],q[2]-q[0]);n/=max(np.linalg.norm(n),1e-9);shade=.65+.25*abs(np.dot(n,[.1,-.4,.91]))
        polys.append((float(np.dot(q.mean(axis=0),look)),q@projection.T,np.asarray(matplotlib.colors.to_rgb(GRAY))*shade))
    polys.sort(key=lambda p:p[0]);ax3.add_collection(PolyCollection([p[1] for p in polys],facecolors=[p[2] for p in polys],edgecolors='none'))
    vp=v@projection.T;lo=vp.min(axis=0);hi=vp.max(axis=0);ax3.set_xlim(lo[0]-5,hi[0]+5);ax3.set_ylim(lo[1]-5,hi[1]+5)
    bg.text(.57,.877,'3D PART / hollow STEP — 실제 normal wall 2 mm',color=INK,fontsize=10,weight='bold')
    # Flat boundary overlay at a common cone apex. Both source definitions retained.
    axf=fig.add_axes([.055,.23,.43,.30]);axf.set_aspect('equal');axf.axis('off')
    points=sector_points(ri,ro,theta);pcalc=sector_points(calc['sector_inner_radius_mm'],calc['sector_outer_radius_mm'],calc['sector_angle_rad'])
    axf.plot(np.r_[points[:,0],points[0,0]],np.r_[points[:,1],points[0,1]],color=ORIG,lw=1.7,label='Original quoted sector')
    axf.plot(np.r_[pcalc[:,0],pcalc[0,0]],np.r_[pcalc[:,1],pcalc[0,1]],color=CALC,lw=1.25,ls='--',label='Calculated neutral surface')
    allp=np.concatenate([points,pcalc]);lo=allp.min(axis=0);hi=allp.max(axis=0);axf.set_xlim(lo[0]-20,hi[0]+25);axf.set_ylim(lo[1]-20,hi[1]+20)
    axf.text(.03,.95,f'Original: R{ri:g} / R{ro:g} / {src["included_angle_deg"]:g}°',transform=axf.transAxes,color=ORIG,fontsize=10,weight='bold',va='top')
    axf.legend(loc='lower left',fontsize=8,frameon=False)
    bg.text(.055,.542,'TWO FLAT DEFINITIONS / 전개값을 혼용하지 않음',color=INK,fontsize=10,weight='bold')
    tableax=fig.add_axes([.55,.25,.40,.27]);tableax.axis('off')
    rows=[['Inner R',f'{ri:g}',f'{calc["sector_inner_radius_mm"]:.4f}',f'{ri-calc["sector_inner_radius_mm"]:+.4f}'],['Outer R',f'{ro:g}',f'{calc["sector_outer_radius_mm"]:.4f}',f'{ro-calc["sector_outer_radius_mm"]:+.4f}'],['Angle °',f'{src["included_angle_deg"]:g}',f'{calc["sector_angle_deg"]:.4f}',f'{src["included_angle_deg"]-calc["sector_angle_deg"]:+.4f}']]
    t=tableax.table(cellText=rows,colLabels=['Value','Original','Neutral calc','Original − calc'],cellLoc='center',loc='upper center',colWidths=[.19,.19,.29,.33]);t.auto_set_font_size(False);t.set_fontsize(9);t.scale(1,1.65)
    for (row,col),cell in t.get_celld().items():cell.set_edgecolor('#cbd9e3');cell.set_facecolor('#edf3f7' if row==0 else 'white')
    tableax.text(0,.43,'중립면 = normal 두께의 1/2. seam/edge allowance = 0인 계산값.',fontsize=8,color=INK)
    tableax.text(0,.31,f'원본 전개를 중립면으로 가정하여 말면: L {sourceL:.3f}',fontsize=9,color=INK)
    tableax.text(0,.20,f'계산 OD {impliedSmall:.3f} → {impliedLarge:.3f}; 원본 완성 치수와 차이 존재',fontsize=9,color=INK)
    tableax.text(0,.06,'이 계산은 원본의 전개 convention을 확인하는 증거가 아닙니다.',fontsize=8,color=INK)
    # Source tracing and explicit designer tolerances.
    bg.text(.055,.19,'SOURCE',fontsize=9,color=INK,weight='bold')
    bg.text(.12,.19,raw['source_figure_or_page'],fontsize=8,color=INK)
    bg.text(.055,.166,'MATERIAL / SOURCE: '+raw['material'],fontsize=9,color=INK)
    bg.text(.055,.143,'DESIGNER PROPOSAL: finished OD/L ±0.5 mm; blank radii ±0.5 mm; blank angle ±0.25° (not quoted source tolerances).',fontsize=8,color=INK)
    bg.text(.055,.120,'STEP = finished OD/L with normal 2 mm wall. ORIGINAL_SOURCE DXF ≠ CALCULATED_NEUTRAL DXF. No holes or interfaces added.',fontsize=8,color=INK)
    bg.text(.03,.065,'부품 형상 자료입니다. 원본 전개와 계산 전개를 선택·검토한 뒤 제작 기준을 확정해야 합니다.',fontsize=11,color=INK,weight='bold')
    bg.text(.03,.037,'연소기 포트·흡입관 접합부·전체 엔진·성능·10분 운전은 본 부품 패키지에서 정의하거나 검증하지 않았습니다.',fontsize=9,color=INK)
    bg.text(.97,.018,pid+' / A3 LANDSCAPE / UNITS mm / SCALE: USE DIMENSIONS',ha='right',fontsize=8,color=INK)
    for ext in ['pdf','svg','png']:fig.savefig(folder/(pid+'_source_forming_comparison.'+ext),dpi=200,facecolor='white')
    plt.close(fig)

(P/'source_forming_comparison.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
with (P/'UBI_flare_BOM.csv').open('w',newline='',encoding='utf-8-sig') as f:
    w=csv.writer(f);w.writerow(['PART ID','Part','Qty','Source material','Normal thickness mm','Small OD mm','Large OD mm','Axial L mm','Release status'])
    for r in inputs['parts']:w.writerow([r['part_id'],r['name'],1,r['material'],r['wall_thickness_mm'],r['start_outer_diameter_mm'],r['end_outer_diameter_mm'],r['length_mm'],'Part proposal; forming definition unresolved'])
(P/'README_KO.md').write_text('''# UBI B.2/B.3 플레어 원본 기반 부품 자료

원본 논문은 Ana Teresa Rodrigues de Almeida Santos, *Design, Construction, and Testing of a Gasoline Valveless Pulsejet Engine* (2024)입니다. 원본 B.2/B.3의 실제 픽셀과 치수선 끝을 확인하여 표시 직경이 완성 **OD**임을 확인했습니다. 2 mm 판재는 원본 본문 printed p.32, 재료 EN 1.4835는 원본 자료에 근거합니다.

- UBI_B2: OD 46.40 → 73, 축방향 길이 30 mm.
- UBI_B3: OD 60.3 → 85, 축방향 길이 63 mm.

`CALCULATED_NEUTRAL`의 STEP는 이 완성 OD·길이를 사용하며, 두께 2 mm를 **원뿔 면에 수직인 실제 normal wall**로 적용합니다. 같은 폴더의 전개는 두께 중간 면을 중립면으로 가정한 기하 계산값입니다. seam/edge allowance 0은 계산을 위한 명시적 선택이며, 원본에 그러한 allowance가 지정되었다고 주장하지 않습니다.

`ORIGINAL_SOURCE`의 DXF/SVG는 원본에서 직접 표시한 전개값을 그대로 사용합니다. B2는 R55/R88/145.5°, B3는 R152/R215.8/69°입니다. 계산 중립면 전개로 교체하거나 보정하지 않았습니다. DXF는 mm 단위의 두 정확한 ARC와 두 LINE, SVG는 1 SVG unit=1 mm입니다. 레이저 kerf/절단 edge 보정은 추가하지 않았습니다.

`DRAWINGS`의 A3 PDF/SVG/PNG와 `source_forming_comparison.json`에서 두 전개의 차이를 확인하세요. 원본 전개와 계산 전개를 혼용하면 완성 OD·길이가 달라질 수 있습니다. 원본의 중립면·seam·trim convention은 확인되지 않았으므로 제작 공정의 기준을 확정해야 합니다.

제안 공차(완성 OD/길이 ±0.5 mm, 전개 R ±0.5 mm, 전개 각도 ±0.25°)는 설계자의 시제품 제작 목표이며 원본 공차의 복사가 아닙니다. 성형·용접 수축 보정과 실제 맞춤은 검증되지 않았습니다.

이 패키지는 **부품 두 개**의 확인된 형상 자료입니다. B4 연소기의 side-port 위치·프로파일, 전체 흡입관·접합부, 연료·시동·성능·10분 운전은 정의하지 않았습니다. 치수가 없는 hole을 임의로 추가하지 않았으며, 전체 엔진 완성 제작도면으로 발행하지 않습니다.

원본 URL: https://ubibliorum.ubi.pt/server/api/core/bitstreams/50e91576-4326-40c2-9f65-b00927c6e9b0/content
''',encoding='utf8')
print('ORIGINAL_SOURCE_SECTORS_AND_COMPARISON_SHEETS_COMPLETE',json.dumps(manifest))
