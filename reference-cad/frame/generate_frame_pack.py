"""Exact stock/cut/fit pack for an UNRATED, separate comparison frame.
No engine interfaces, operating engine geometry or qualified structural design.
Run: python generate_frame_pack.py
"""
from pathlib import Path
import math,json,csv
import cadquery as cq
import ezdxf
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from matplotlib.collections import PolyCollection
from matplotlib import font_manager

P=Path(__file__).resolve().parent/'frame_pack'
P.mkdir(exist_ok=True)
for sub in ['STEP','STL','DXF']:(P/sub).mkdir(exist_ok=True)
font='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
plt.rcParams['font.family']=font_manager.FontProperties(fname=font).get_name()
plt.rcParams['axes.unicode_minus']=False
plt.rcParams['font.size']=9
INK='#20374b';STEEL='#677f91';BLUE='#318ab3';ORANGE='#da7732'

parts=[]
for i,y in [(1,15),(2,485)]:
    shape=cq.Workplane('YZ').rect(30,30).rect(26,26).extrude(1500).translate((0,y,15)).val()
    parts.append({'part_id':f'F0{i}','name':'LONGITUDINAL_RAIL','cut_length_mm':1500,'stock':'RHS 30x30x2','material':'S235JR steel (designer selection)','qty':1,'shape':shape})
for i,x in [(3,0),(4,750),(5,1470)]:
    shape=cq.Workplane('XZ').rect(30,30).rect(26,26).extrude(-440).translate((x+15,30,15)).val()
    parts.append({'part_id':f'F0{i}','name':'CROSSBAR','cut_length_mm':440,'stock':'RHS 30x30x2','material':'S235JR steel (designer selection)','qty':1,'shape':shape})
compound=cq.Compound.makeCompound([p['shape'] for p in parts])
cq.exporters.export(compound,str(P/'STEP/F000_frame_assembly.step'))
assembly=cq.Assembly(name='F000_UNRATED_FRAME')
audit={'scope':'Separate support-frame stock/cut/fit layout. No rated load, anchorage, engine mounting, vibration or containment design.','units':'mm','designer_selected_dimensions':True,'nominal_stock_corners':'Sharp-corner CAD approximation; actual RHS corner radii follow purchased stock.','parts':[]}
for p in parts:
    name=p['part_id']+'_'+p['name']
    cq.exporters.export(p['shape'],str(P/'STEP'/f'{name}.step'))
    cq.exporters.export(p['shape'],str(P/'STL'/f'{name}.stl'))
    assembly.add(p['shape'],name=name,color=cq.Color(.35,.5,.65))
    b=p['shape'].BoundingBox();vol=p['shape'].Volume()
    meta={k:v for k,v in p.items() if k!='shape'}
    meta.update(bounds_min_mm=[b.xmin,b.ymin,b.zmin],bounds_max_mm=[b.xmax,b.ymax,b.zmax],volume_mm3=vol,nominal_mass_kg=vol*7.85e-6)
    audit['parts'].append(meta)
    assert abs(vol-p['cut_length_mm']*(30**2-26**2))<1e-5
assembly.save(str(P/'STEP/F000_named_assembly.step'))
b=compound.BoundingBox();audit['assembly_envelope_mm']=[b.xlen,b.ylen,b.zlen]
assert all(abs(a-b)<1e-6 for a,b in zip(audit['assembly_envelope_mm'],[1500,500,30]))
audit['nominal_diagonal_mm']=math.hypot(1500,500)
audit['nominal_total_mass_kg']=sum(p['nominal_mass_kg'] for p in audit['parts'])
audit['cut_tolerance_mm']=.5
audit['outside_assembly_tolerance_mm']=2
audit['maximum_diagonal_difference_mm']=3
audit['flatness_mm']=2
audit['tolerance_status']='Designer-selected prototype frame fit criteria; not a rated load standard.'
audit['weld_status']='PROPOSED joint geometry only; welding procedure and suitability require fabricator approval.'
audit['available_user_tools']=['argon/TIG welder','lathe','sheet cutter']
joints=[]
for i,(pid,x) in enumerate([('F03',0),('F04',750),('F05',1470)]):
    for k,y in enumerate([30,470]):
        jid=f'J{2*i+k+1:02d}'
        seams=[{'id':jid+'-T','type':'coplanar flush seam','start_mm':[x,y,30],'end_mm':[x+30,y,30]},
               {'id':jid+'-B','type':'coplanar flush seam','start_mm':[x,y,0],'end_mm':[x+30,y,0]}]
        for sign,xx in [('L',x),('R',x+30)]:
            coplanar=(xx in [0,1500])
            seams.append({'id':jid+'-'+sign,'type':'coplanar flush seam' if coplanar else 'vertical corner fillet','start_mm':[xx,y,0],'end_mm':[xx,y,30]})
        joints.append({'joint_id':jid,'part_ids':[pid,'F01' if y==30 else 'F02'],'interface_center_mm':[x+15,y,15],'proposed_nominal_weld_mm':2,'segments':seams})
audit['joints']=joints
audit['verification_pass']=True
(P/'frame_dimensions_audit.json').write_text(json.dumps(audit,indent=2),encoding='utf8')
with (P/'F000_BOM.csv').open('w',newline='',encoding='utf-8-sig') as f:
    w=csv.writer(f);w.writerow(['PART ID','Name','Qty','Stock','Cut length mm','Cut tolerance mm','Material','Nominal mass kg'])
    for p in audit['parts']:w.writerow([p['part_id'],p['name'],1,p['stock'],p['cut_length_mm'],'+/-0.5',p['material'],round(p['nominal_mass_kg'],3)])
with (P/'F000_joint_map.csv').open('w',newline='',encoding='utf-8-sig') as f:
    w=csv.writer(f);w.writerow(['Joint ID','Segment ID','Type','Start X','Start Y','Start Z','End X','End Y','End Z','Proposed size mm','Status'])
    for j in joints:
        for s in j['segments']:w.writerow([j['joint_id'],s['id'],s['type'],*s['start_mm'],*s['end_mm'],2,'PROPOSED; fabricator approval'])

def line(m,a,b,layer='GEOMETRY'):m.add_line(a,b,dxfattribs={'layer':layer})
def rect(m,x,y,w,h,layer='GEOMETRY'):
    m.add_lwpolyline([(x,y),(x+w,y),(x+w,y+h),(x,y+h)],close=True,dxfattribs={'layer':layer})
def dxf_dim(m,a,b,base):
    if a[1]==b[1]:m.add_linear_dim(base=base,p1=a,p2=b,angle=0,override={'dimtxt':12,'dimasz':8,'dimtad':1}).render()
    else:m.add_linear_dim(base=base,p1=a,p2=b,angle=90,override={'dimtxt':12,'dimasz':8,'dimtad':1}).render()
doc=ezdxf.new('R2018');doc.units=4
for name,color in [('GEOMETRY',7),('WELD_INTERFACE',1),('DIMENSIONS',3),('PART_IDS',5)]:doc.layers.new(name,dxfattribs={'color':color})
m=doc.modelspace()
rect(m,0,0,1500,30);rect(m,0,470,1500,30)
for pid,x in [('F03',0),('F04',750),('F05',1470)]:
    rect(m,x,30,30,440)
    m.add_text(pid,dxfattribs={'height':14,'layer':'PART_IDS'}).set_placement((x+36,235))
for pid,y in [('F01',6),('F02',477)]:m.add_text(pid,dxfattribs={'height':14,'layer':'PART_IDS'}).set_placement((650,y))
for j in joints:
    x,y,z=j['interface_center_mm'];m.add_circle((x,y),10,dxfattribs={'layer':'WELD_INTERFACE'})
    m.add_text(j['joint_id'],dxfattribs={'height':12,'layer':'WELD_INTERFACE'}).set_placement((x+15,y+12))
dxf_dim(m,(0,500),(1500,500),(0,600));dxf_dim(m,(1500,0),(1500,500),(1610,0))
dxf_dim(m,(0,0),(750,0),(0,-80));dxf_dim(m,(750,0),(1470,0),(0,-80));dxf_dim(m,(1470,0),(1500,0),(0,-80))
dxf_dim(m,(30,30),(30,470),(-80,0))
m.add_text('F000 FRAME CUT/FIT; mm; WELDS PROPOSED; NOT A RATED ENGINE STAND',dxfattribs={'height':18}).set_placement((0,690))
doc.saveas(P/'DXF/F000_top_layout_mm.dxf')
doc2=ezdxf.new('R2018');doc2.units=4;m=doc2.modelspace()
rect(m,0,0,30,30);rect(m,2,2,26,26)
dxf_dim(m,(0,30),(30,30),(0,45));dxf_dim(m,(30,0),(30,30),(45,0))
m.add_text('RHS 30x30x2; STOCK SECTION; NOMINAL SHARP CORNERS',dxfattribs={'height':3}).set_placement((-10,60))
doc2.saveas(P/'DXF/F010_stock_section_mm.dxf')

def dimension(ax,a,b,label,base,vertical=False,fs=8):
    if vertical:
        x=base; y0=a[1];y1=b[1]
        ax.plot([a[0],x],[y0,y0],color=INK,lw=.6);ax.plot([b[0],x],[y1,y1],color=INK,lw=.6)
        ax.annotate('',xy=(x,y0),xytext=(x,y1),arrowprops={'arrowstyle':'<->','lw':.8,'color':INK,'shrinkA':0,'shrinkB':0})
        ax.text(x+9,(y0+y1)/2,label,va='center',fontsize=fs,color=INK,bbox={'fc':'white','ec':'none','pad':1})
    else:
        x0=a[0];x1=b[0];y=base
        ax.plot([x0,x0],[a[1],y],color=INK,lw=.6);ax.plot([x1,x1],[b[1],y],color=INK,lw=.6)
        ax.annotate('',xy=(x0,y),xytext=(x1,y),arrowprops={'arrowstyle':'<->','lw':.8,'color':INK,'shrinkA':0,'shrinkB':0})
        ax.text((x0+x1)/2,y+7,label,ha='center',fontsize=fs,color=INK,bbox={'fc':'white','ec':'none','pad':1})

fig=plt.figure(figsize=(420/25.4,297/25.4),facecolor='white')
bg=fig.add_axes([0,0,1,1]);bg.axis('off')
bg.add_patch(Rectangle((0,.915),1,.085,color=INK))
bg.text(.03,.964,'F000  COMMON FRAME — CUT & FIT DRAWING',color='white',fontsize=19,weight='bold',va='center')
bg.text(.03,.930,'독립 받침 프레임 | 실제 중공 강관 · 부품 ID · 절단 치수 · 접합 위치 | 단위 mm',color='#d7e6ef',fontsize=10,va='center')
bg.text(.97,.95,'REV A / 2026-10-11\nWELD DETAILS: PROPOSED',color='#ffca85',fontsize=10,ha='right',va='center')
ax=fig.add_axes([.055,.55,.74,.335]);ax.axis('off');ax.set_aspect('equal');ax.set_xlim(-170,1690);ax.set_ylim(-140,660)
for p in audit['parts']:
    mn=p['bounds_min_mm'];mx=p['bounds_max_mm'];x,y=mn[:2];w,h=mx[0]-x,mx[1]-y
    ax.add_patch(Rectangle((x,y),w,h,fc='#d3e2ec',ec=INK,lw=1))
    if p['part_id'] in ['F01','F02']:ax.text(610,y+15,p['part_id'],va='center',fontsize=9,color=INK)
    else:ax.text(x+40,250,p['part_id'],va='center',fontsize=9,color=INK)
for j in joints:
    x,y,z=j['interface_center_mm'];ax.plot(x,y,'o',color=ORANGE,ms=4)
    ax.text(x+(35 if x<1400 else -75),y+(32 if y<100 else -55),j['joint_id'],color=ORANGE,fontsize=8)
dimension(ax,(0,500),(1500,500),'1500 ±2 overall',590)
dimension(ax,(1500,0),(1500,500),'500 ±2',1600,True)
dimension(ax,(30,30),(30,470),'440 ±0.5 cut',-115,True)
dimension(ax,(0,0),(750,0),'750 to F04 left face',-80)
dimension(ax,(750,0),(1470,0),'720',-80)
dimension(ax,(1470,0),(1500,0),'30',-80,fs=7)
ax.text(0,650,'TOP / plan — F04 left face X=750; center X=765',color=INK,fontsize=9,weight='bold')

sec=fig.add_axes([.825,.63,.145,.225]);sec.axis('off');sec.set_aspect('equal');sec.set_xlim(-10,60);sec.set_ylim(-10,65)
sec.add_patch(Rectangle((0,0),30,30,fc='#d3e2ec',ec=INK));sec.add_patch(Rectangle((2,2),26,26,fc='white',ec=INK))
dimension(sec,(0,30),(30,30),'30',42,fs=9);dimension(sec,(30,0),(30,30),'30',43,True,fs=9)
sec.text(0,59,'RHS 30 × 30 × 2',fontsize=10,weight='bold',color=INK)
sec.annotate('t = 2',xy=(2,15),xytext=(0,-7),fontsize=9,arrowprops={'arrowstyle':'->','color':INK},color=INK)
sec.text(0,-15,'nominal stock corners',fontsize=7,color=INK)

ax3=fig.add_axes([.03,.28,.53,.25]);ax3.axis('off');ax3.set_aspect('equal');ax3.patch.set_alpha(0)
project=np.array([[1,.7,0],[.22,.35,1.6]])
look=np.cross(project[0],project[1]);look/=np.linalg.norm(look)
polys=[];labels=[];all_projected=[]
for idx,p in enumerate(parts):
    verts,tris=p['shape'].tessellate(.3)
    arr=np.array([[v.x,v.y,v.z] for v in verts]);shift=np.array([0,-65 if idx==0 else 65 if idx==1 else 0,0 if idx<2 else 90])
    arr+=shift
    for tri in tris:
        face=arr[list(tri)];coords=face@project.T
        normal=np.cross(face[1]-face[0],face[2]-face[0]);normal/=max(np.linalg.norm(normal),1e-10)
        shade=.62+.28*abs(np.dot(normal,np.array([.2,-.4,.89])))
        color=np.array(matplotlib.colors.to_rgb(STEEL if idx<2 else BLUE))*shade
        polys.append((float(np.dot(face.mean(axis=0),look)),coords,color))
    all_projected.append(arr@project.T)
    b=p['shape'].BoundingBox();c=np.array([(b.xmin+b.xmax)/2,(b.ymin+b.ymax)/2,(b.zmin+b.zmax)/2])+shift
    labels.append((c@project.T,p['part_id']))
polys.sort(key=lambda p:p[0])
ax3.add_collection(PolyCollection([p[1] for p in polys],facecolors=[p[2] for p in polys],edgecolors='none'))
ap=np.concatenate(all_projected);lo=ap.min(axis=0);hi=ap.max(axis=0)
ax3.set_xlim(lo[0]-80,hi[0]+80);ax3.set_ylim(lo[1]-70,hi[1]+100)
for c,label in labels:ax3.text(c[0],c[1]+50,label,color=INK,fontsize=9,weight='bold',ha='center',bbox={'fc':'white','ec':'none','pad':.4})
bg.text(.055,.52,'EXPLODED / 부품 분리 — 조립 시 모든 아래 면 Z=0',color=INK,fontsize=10,weight='bold')

joint=fig.add_axes([.62,.295,.30,.235]);joint.axis('off');joint.set_aspect('equal');joint.set_xlim(-20,180);joint.set_ylim(-20,140)
joint.add_patch(Rectangle((0,0),130,30,fc='#d3e2ec',ec=INK,lw=1))
joint.add_patch(Rectangle((50,30),30,80,fc='#d3e2ec',ec=INK,lw=1))
joint.plot([50,80],[30,30],color=ORANGE,lw=3)
joint.annotate('Jxx-T: top flush seam',xy=(65,30),xytext=(90,100),fontsize=8,color=ORANGE,arrowprops={'arrowstyle':'->','color':ORANGE})
joint.plot([50,50],[30,45],color=ORANGE,lw=3)
joint.annotate('L/R: vertical side',xy=(50,32),xytext=(-15,120),fontsize=8,color=ORANGE,arrowprops={'arrowstyle':'->','color':ORANGE})
joint.text(-10,-12,'T/B = coplanar top/bottom seam\nL/R = vertical side (see joint map)',fontsize=8,color=INK,va='top')
bg.text(.62,.52,'JOINT MAP / 접합부 — J01…J06',color=INK,fontsize=10,weight='bold')

cols=['PART ID','QTY','STOCK','CUT LENGTH','MATERIAL']
data=[[p['part_id'],1,'30×30×2 RHS',str(p['cut_length_mm'])+' ±0.5','S235JR'] for p in audit['parts']]
tab=fig.add_axes([.055,.12,.46,.16]);tab.axis('off');t=tab.table(cellText=data,colLabels=cols,loc='center',cellLoc='center',colWidths=[.15,.10,.26,.25,.24]);t.auto_set_font_size(False);t.set_fontsize(8);t.scale(1,1.4)
for (row,col),cell in t.get_celld().items():
    cell.set_edgecolor('#cad8e3');cell.set_facecolor('#edf3f7' if row==0 else 'white')
bg.text(.555,.253,'FIT CRITERIA / 프레임 가정',fontsize=9,color=INK,weight='bold')
notes=['Square cuts; deburr. Cut length ±0.5 mm.','Outside 1500×500 ±2; plane flatness ≤2 mm.','Diagonal difference ≤3 mm (nominal diagonal 1581.139).','No feet, anchorage or engine interfaces are defined.','24 segments: 16 coplanar seams + 8 corner fillets.','Proposed weld 2 mm; approve TIG process for 2 mm wall.']
for i,txt in enumerate(notes):bg.text(.555,.228-i*.018,txt,fontsize=8,color=INK)
bg.text(.03,.065,'FRAME ONLY — No rated load, engine attachment, anchorage, vibration or containment verification.',color=INK,fontsize=10,weight='bold')
bg.text(.03,.039,'Weld sizes and stock grade are designer proposals. Actual RHS corner radii follow supplied stock. Obtain fabricator approval before welding.',color=INK,fontsize=8)
bg.text(.97,.018,'F000 / A3 LANDSCAPE / UNITS mm / SCALE: USE DIMENSIONS',ha='right',color=INK,fontsize=8)
for ext in ['png','pdf','svg']:fig.savefig(P/f'F000_frame_cut_fit_sheet.{ext}',dpi=200,facecolor='white')
plt.close(fig)

(P/'README_KO.md').write_text('''# 독립 공용 프레임 절단·맞춤 패키지

외곽은 **1500 × 500 × 30 mm**입니다. 부품은 S235JR 강재 30×30×2 중공 각관을 기준으로 선택했습니다. 두 세로 부재 F01/F02는 1500 mm, 세 가로 부재 F03/F04/F05는 440 mm입니다. F04의 왼쪽 면은 X=750, 중심은 X=765입니다.

STEP는 실제 중공 형상과 부품별 위치를 포함하며, 이름 있는 조립체 STEP와 개별 부품 STEP를 제공합니다. DXF는 mm 단위의 평면 배치와 강관 단면입니다. PDF/SVG/PNG에 절단표와 치수, 여섯 접합 위치를 표시합니다. STL은 시각화 용도입니다.

절단 길이 ±0.5 mm, 완성 외곽 ±2 mm, 평면도 2 mm, 대각선 차이 3 mm는 설계자가 선택한 시제품 맞춤 기준입니다. 주어진 조립 배치에서는 프레임 아래 면이 모두 Z=0입니다. 대각선의 명목 길이는 1581.139 mm입니다.

J01–J06은 각 가로 부재 양 끝의 **접합 면**이며, 용접 비드 한 줄을 뜻하지 않습니다. 각 접합부의 T/B는 같은 평면의 상·하부 이음선, L/R은 수직 측면입니다. F04의 양 측면은 모서리 필릿 위치이고, 양 끝 가로 부재의 외측 면은 프레임 끝면과 같은 평면입니다. 구체적인 선분 위치는 F000_joint_map.csv와 검증 JSON에 기록했습니다.

**용접 치수 2 mm와 재료 등급은 프레임 시제품을 위한 설계 제안입니다.** 모든 면을 단일 필릿 기호로 처리하지 않았습니다. 2 mm 벽의 실제 각관 모서리와 용접 공정에 맞는 제작자 승인 절차가 필요합니다. STEP의 날카로운 모서리는 명목 강관을 나타내며, 구입 강관의 실제 둥근 모서리 치수를 지정하지 않습니다.

이 패키지는 독립 프레임의 재료 절단과 맞춤을 구체화합니다. 하중, 엔진 장착, 바닥 고정, 진동, 파편 차폐를 검증한 엔진 시험대가 아닙니다. 발, 기둥, 엔진 접속부는 아직 정의하지 않았습니다.

보유 장비인 아르곤(TIG) 용접기를 고려했습니다. 용접 선분은 총 24개이며, 같은 평면의 이음선 16개와 수직 모서리 필릿 위치 8개로 나눕니다. 용접 공정의 전류·순서·가스 유량·소모재 조건은 본 절단·맞춤 자료에 지정하지 않습니다.
''',encoding='utf8')
print('FRAME_PACK_PASS',json.dumps({'bounds_mm':audit['assembly_envelope_mm'],'nominal_mass_kg':audit['nominal_total_mass_kg'],'part_count':len(parts),'joint_count':len(joints),'seam_segment_count':sum(len(j['segments']) for j in joints),'output':str(P)}))
