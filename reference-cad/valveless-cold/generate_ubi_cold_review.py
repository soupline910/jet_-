"""B1/B4-based cold geometry REVIEW ONLY. Designer choices are explicit.
No fuel/ignition holes, performance, acoustic or operating validation.
"""
from pathlib import Path
import math,json,csv
import numpy as np
import cadquery as cq
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon,Rectangle
from matplotlib.collections import PolyCollection
from matplotlib import font_manager
import source_shell_pipeline as shell

B=Path(__file__).resolve().parent;P=B/'ubi_cold_review_pack';P.mkdir(exist_ok=True)
for name in ['STEP','STL','DRAWINGS']:(P/name).mkdir(exist_ok=True)
SOURCE='https://ubibliorum.ubi.pt/server/api/core/bitstreams/50e91576-4326-40c2-9f65-b00927c6e9b0/content'
source_path=B.parent/'ubi_verified_parts.json'
if not source_path.exists():
    source_path=B/'ubi_verified_parts.json'
source=json.loads(source_path.read_text())
scope='GEOMETRY REVIEW ONLY / COLD ASSEMBLY / NOT A WORKING ENGINE DESIGN'
R0,R1,L,t=60.3,30.15,274,2
C=np.array(source['port_synthesis_review']['proposed_branch_axis_point_mm'],float)
u=np.array(source['port_synthesis_review']['proposed_branch_axis_outward_unit'],float)
J=C+(80-C[1])/u[1]*u
assert abs(C[1]-(R0-(R0-R1)*C[0]/L))<1e-10
assert abs(J[1]-80)<1e-10
parameters=[]
def param(name,value,status,basis):parameters.append({'parameter':name,'value':value,'status':status,'basis':basis})
param('chamber OD large/small mm',[120.6,60.3],'SOURCE','B4 PDF108/printed84; finished OD')
param('chamber axial L mm',274,'SOURCE','B4 PDF108/printed84')
param('body normal sheet wall mm',2,'SOURCE_INTERPRETED','Text printed32 bulk sheet; interpreted as normal wall in CAD')
param('branch OD mm',46.4,'SOURCE','B1 PDF105/printed81; diameter extension line')
param('branch axis reference x mm',161,'SOURCE_INTERPRETED','B1 rim-plane to branch-axis / cone-OD crossing')
param('branch outward angle deg',32,'DERIVED','180−B1 included148 degrees')
param('branch C mm',C.tolist(),'DERIVED','r(x)=60.3−30.15*x/274 at x161')
param('straight intake axis y mm',80,'SOURCE','B1 section/front view axes offset')
param('miter axis corner J mm',J.tolist(),'DERIVED','C+s*u with y=80')
param('intake wall mm',2,'DESIGNER_SELECTED','Review tube wall; source finished intake wall not established')
inlet_centerline_length=187.0
param('straight intake centerline L mm',inlet_centerline_length,'DESIGNER_SELECTED','Source187 is an edge-reference dimension; not claimed to be this centerline length')
param('miter plane normal',[math.cos(math.radians(16)),math.sin(math.radians(16)),0],'DESIGNER_SELECTED_GEOMETRY','Equal-angle miter between32-degree branch and axial straight pipe')
param('cap projection mm',15,'DERIVED','B1 chamber region289 − B4 cone274')
sphere_radius=(R0*R0+15*15)/(2*15)
param('cap profile','spherical','DESIGNER_SELECTED','Source shows cap but does not define its curve/profile')
param('cap outer sphere radius mm',sphere_radius,'DERIVED_FROM_DESIGNER_CHOICE','(60.3²+15²)/(2*15); NOT source sphere radius')
param('cap normal wall mm',2,'DESIGNER_SELECTED','Cold geometry closure only; forming/joint procedure not released')
param('straight exhaust L/OD mm',[806,60.3],'SOURCE','B1 PDF105/printed81')
param('straight exhaust wall mm',2,'DESIGNER_SELECTED','Bulk2mm sheet adopted for this review; dedicated tube-wall callout not found')
param('original angled-piece dimension mm',110,'SOURCE_NOT_APPLIED','B1 edge/miter reference, not asserted as centerline cut length')
param('original intake edge dimension mm',187,'SOURCE_NOT_APPLIED','B1 original callout retained separately from chosen centerline187')
param('all seam/fit/kerf/weld allowances mm',0,'DESIGNER_SELECTED_REVIEW','Nominal touching geometry only; fabrication allowances unresolved')

def frustum_spec(pid,length,d0,d1):
    return shell.validate_part({'part_id':pid,'type':'frustum','length_mm':length,'start_outer_diameter_mm':d0,'end_outer_diameter_mm':d1,'wall_thickness_mm':2,'source_url':SOURCE,'source_figure_or_page':'UBI original B4/B2/B3 part drawing; see per-part manifest','seam_allowance_mm':0})
rawcone=shell.build_solid(frustum_spec('B4_RAW',274,120.6,60.3))
cone_envelope=cq.Solid.makeCone(R0,R1,L,cq.Vector(0,0,0),cq.Vector(1,0,0))
start=C-60*u;end=J+60*u
cutter=cq.Solid.makeCylinder(23.2,float(np.linalg.norm(end-start)),cq.Vector(*start),cq.Vector(*u))
portcone=rawcone.cut(cutter)
n=np.array([math.cos(math.radians(16)),math.sin(math.radians(16)),0])
miter_plane=cq.Plane(origin=cq.Vector(*J),xDir=cq.Vector(0,0,1),normal=cq.Vector(*n))
positive_half=cq.Workplane(miter_plane).rect(1000,1000).extrude(1000).val()
negative_half=cq.Workplane(miter_plane).rect(1000,1000).extrude(-1000).val()
def annular_cylinder(ro,wall,start,axis,length):
    outer=cq.Solid.makeCylinder(ro,length,cq.Vector(*start),cq.Vector(*axis))
    inner=cq.Solid.makeCylinder(ro-wall,length,cq.Vector(*start),cq.Vector(*axis))
    return outer.cut(inner)
branch=annular_cylinder(23.2,2,start,u,float(np.linalg.norm(end-start))).cut(cone_envelope).cut(positive_half)
inlet_start=J-np.array([60,0,0]);straight_inlet=annular_cylinder(23.2,2,inlet_start,[1,0,0],60+inlet_centerline_length).cut(negative_half)
outer_sphere=cq.Solid.makeSphere(sphere_radius,cq.Vector(sphere_radius-15,0,0),angleDegrees1=-90,angleDegrees2=90)
inner_sphere=cq.Solid.makeSphere(sphere_radius-2,cq.Vector(sphere_radius-15,0,0),angleDegrees1=-90,angleDegrees2=90)
cap_half=cq.Workplane('XY').box(500,500,500).translate((-250,0,0)).val()
cap=outer_sphere.cut(inner_sphere).intersect(cap_half)
tail=annular_cylinder(30.15,2,[274,0,0],[1,0,0],806)
admission=shell.build_solid(frustum_spec('B2',30,46.4,73)).translate(cq.Vector(J[0]+inlet_centerline_length,80,0))
exhaust=shell.build_solid(frustum_spec('B3',63,60.3,85)).translate(cq.Vector(1080,0,0))
parts=[('R01','Port_cone_review',portcone,'SOURCE_DIMS_PLUS_DERIVED_PORT'),('R02','Branch_miter_tube_review',branch,'DESIGNER_WALL_AND_MITER'),('R03','Straight_inlet_miter_review',straight_inlet,'DESIGNER_CENTERLINE_LENGTH_AND_WALL'),('R04','Spherical_cap_designer_review',cap,'DESIGNER_PROFILE'),('R05','Straight_exhaust_review',tail,'SOURCE_L_OD_DESIGNER_WALL'),('R06','Admission_flare_reference',admission,'SOURCE_B2_DIMS_NORMAL_WALL'),('R07','Exhaust_flare_reference',exhaust,'SOURCE_B3_DIMS_NORMAL_WALL')]
colors={'R01':'#be7957','R02':'#347f9f','R03':'#347f9f','R04':'#c59c3d','R05':'#6f8290','R06':'#347f9f','R07':'#6f8290'}
cq.exporters.export(rawcone,str(P/'STEP/B4_RAW_UNPERFORATED_REFERENCE.step'))
assembly=cq.Assembly(name='UBI_COLD_GEOMETRY_REVIEW_ONLY');part_meta=[]
for pid,name,shape,status in parts:
    assert shape.isValid() and len(shape.Solids())==1 and shape.Volume()>0,(pid,shape.isValid(),len(shape.Solids()))
    cq.exporters.export(shape,str(P/'STEP'/(pid+'_'+name+'.step')))
    cq.exporters.export(shape,str(P/'STL'/(pid+'_'+name+'.stl')))
    color=matplotlib.colors.to_rgb(colors[pid]);assembly.add(shape,name=pid+'_'+name,color=cq.Color(*color))
    b=shape.BoundingBox();part_meta.append({'part_id':pid,'name':name,'status':status,'scope':scope,'envelope_mm':[b.xlen,b.ylen,b.zlen],'bounds_min_mm':[b.xmin,b.ymin,b.zmin],'bounds_max_mm':[b.xmax,b.ymax,b.zmax],'volume_mm3':shape.Volume(),'material_designation':'EN1.4835 body / EN1.4845 inlet reference; not a procurement release'})
assembly.save(str(P/'STEP/UBI_COLD_REVIEW_named_assembly.step'))
compound=cq.Compound.makeCompound([s for _,_,s,_ in parts])
# STL triangulation can inflate cached in-memory boxes. Measure fresh STEP B-rep.
saved=cq.importers.importStep(str(P/'STEP/UBI_COLD_REVIEW_named_assembly.step')).val();b=saved.BoundingBox()
assert abs(b.xlen-1158)<1e-5

# Near-wall cylinder/cone intersection curve, independently calculated for review annotation.
curve=[];slope=(R0-R1)/L;v=np.array([-u[1],u[0],0.]);w=np.array([0,0,1.])
for phi in np.linspace(0,2*math.pi,361):
    q=C+23.2*(math.cos(phi)*v+math.sin(phi)*w)
    A=u[1]**2-(slope*u[0])**2
    radius_at_q=R0-slope*q[0]
    coeffB=2*q[1]*u[1]+2*radius_at_q*slope*u[0]
    coeffC=q[1]**2+q[2]**2-radius_at_q**2
    roots=np.roots([A,coeffB,coeffC]);near=min(roots,key=lambda r:abs(r))
    assert abs(near.imag)<1e-9
    point=q+float(near.real)*u
    assert abs(math.hypot(point[1],point[2])-(R0-slope*point[0]))<1e-8
    curve.append(point)
curve=np.asarray(curve)
np.savetxt(P/'CALCULATED_PORT_3D_CURVE_REVIEW_ONLY.csv',curve,delimiter=',',header='X_mm,Y_mm,Z_mm',comments='')
audit={'scope':scope,'source_url':SOURCE,'coordinate_system':'B4 large rim x=0; small end x=274; +y toward inlet axis; z normal to B1 plane','parameters':parameters,'parts':part_meta,'saved_assembly_expected_envelope_mm':[b.xlen,b.ylen,b.zlen],'port_axis_point_C_mm':C.tolist(),'port_axis_outward_unit':u.tolist(),'port_curve_bounds_mm':{'min':curve.min(axis=0).tolist(),'max':curve.max(axis=0).tolist()},'port_contour_status':'Calculated from B1 interpreted pose; equality to original B4 laser profile NOT established.','source_vs_designer_mixed_only_as_explicit_review_choices':True,'operating_engine_complete':False,'remaining_gaps':['Original B4 side-port contour not independently dimensioned/verified','Original dome curve not supplied; spherical cap is a new choice','Finished intake wall and110/187 edge-reference miter interpretation unresolved','Fuel injector and ignition holes/positions absent','Seam allowances, forming compensation, welding procedure and engine interfaces absent','Acoustic tuning, thermal/structural suitability and performance/endurance not validated']}
(P/'source_vs_designer_parameters.json').write_text(json.dumps(audit,indent=2),encoding='utf8')
with (P/'source_vs_designer_parameters.csv').open('w',newline='',encoding='utf-8-sig') as f:
    wcsv=csv.writer(f);wcsv.writerow(['Parameter','Value','Classification','Basis'])
    for row in parameters:wcsv.writerow([row['parameter'],row['value'],row['status'],row['basis']])
with (P/'COLD_REVIEW_BOM.csv').open('w',newline='',encoding='utf-8-sig') as f:
    wcsv=csv.writer(f);wcsv.writerow(['PART ID','Name','QTY','Classification','Scope'])
    for pid,name,_,status in parts:wcsv.writerow([pid,name,1,status,scope])

font='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc';plt.rcParams['font.family']=font_manager.FontProperties(fname=font).get_name();plt.rcParams['axes.unicode_minus']=False
INK='#20374b'
fig=plt.figure(figsize=(420/25.4,297/25.4),facecolor='white');bg=fig.add_axes([0,0,1,1]);bg.axis('off')
bg.add_patch(Rectangle((0,.915),1,.085,color=INK));bg.text(.03,.963,'UBI B1 / B4 — COLD GEOMETRY REVIEW',color='white',fontsize=19,weight='bold',va='center')
bg.text(.03,.932,'원본 치수 + 해석 포트 + 명시적 새 설계 선택값 | 냉간 형상 검토용 | 단위 mm',color='#d7e6ef',fontsize=10,va='center')
bg.text(.97,.95,'REVIEW ONLY\nNOT A WORKING ENGINE DESIGN',color='#ffca85',fontsize=10,weight='bold',ha='right',va='center')

def render_mesh(ax,selection,zoom=None):
    ax.axis('off');ax.set_aspect('equal')
    look=np.array([.12,.85,1.]);look/=np.linalg.norm(look)
    right=np.array([1,0,-.12]);right/=np.linalg.norm(right)
    up=np.cross(look,right);up/=np.linalg.norm(up);project=np.stack([right,up])
    polys=[];allp=[]
    for pid,name,shape,status in selection:
        verts,tris=shape.tessellate(.16);va=np.array([[q.x,q.y,q.z] for q in verts]);allp.append(va@project.T)
        for tri in tris:
            q=va[list(tri)];normal=np.cross(q[1]-q[0],q[2]-q[0]);normal/=max(np.linalg.norm(normal),1e-10)
            shade=.62+.28*abs(np.dot(normal,[.1,.5,.86]));color=np.asarray(matplotlib.colors.to_rgb(colors[pid]))*shade
            polys.append((float(np.dot(q.mean(axis=0),look)),q@project.T,color))
    polys.sort(key=lambda p:p[0]);ax.add_collection(PolyCollection([p[1] for p in polys],facecolors=[p[2] for p in polys],edgecolors='none'))
    ap=np.concatenate(allp);lo=ap.min(axis=0);hi=ap.max(axis=0);margin=12 if zoom else 25
    ax.set_xlim(lo[0]-margin,hi[0]+margin);ax.set_ylim(lo[1]-margin,hi[1]+margin)
    if zoom:
        port2=curve@project.T;ax.plot(port2[:,0],port2[:,1],color='#fff4b4',lw=1.1)
    return project

ax3=fig.add_axes([.035,.665,.93,.235]);render_mesh(ax3,parts)
bg.text(.045,.885,'Named STEP: seven editable parts / 실제 hollow shell + miter + calculated port',color=INK,fontsize=10,weight='bold')
bg.text(.075,.675,'R04 새 구면 캡',color=colors['R04'],fontsize=9);bg.text(.28,.675,'R01 원추·포트 / R02·03 흡입관 / R06 플레어',color=INK,fontsize=9);bg.text(.76,.675,'R05 배기관 / R07 플레어',color=INK,fontsize=9)

ax=fig.add_axes([.035,.42,.67,.22]);ax.axis('off');ax.set_aspect('equal');ax.set_xlim(-85,1250);ax.set_ylim(-120,230)
ax.add_patch(Polygon([(0,60.3),(274,30.15),(274,-30.15),(0,-60.3)],fc='#f1dace',ec=INK,lw=1))
ax.add_patch(Polygon([(-15,0),(0,60.3),(0,-60.3)],fc='#f0deb0',ec=colors['R04'],lw=.8))
ax.add_patch(Rectangle((274,-30.15),806,60.3,fc='#d1dde5',ec=INK,lw=1))
ax.add_patch(Polygon([(1080,30.15),(1143,42.5),(1143,-42.5),(1080,-30.15)],fc='#d1dde5',ec=INK,lw=1))
ax.plot([C[0],J[0]],[C[1],J[1]],color=colors['R02'],lw=10,solid_capstyle='butt')
ax.add_patch(Rectangle((J[0],56.8),inlet_centerline_length,46.4,fc='#cce0e9',ec=colors['R03'],lw=1))
xf=J[0]+inlet_centerline_length;ax.add_patch(Polygon([(xf,56.8),(xf+30,43.5),(xf+30,116.5),(xf,103.2)],fc='#cce0e9',ec=colors['R06'],lw=1))
ax.plot([-25,1160],[0,0],color=INK,lw=.5,ls='-.')
def dimh(x0,x1,y,label,top0,top1):
    ax.plot([x0,x0],[top0,y],color=INK,lw=.6);ax.plot([x1,x1],[top1,y],color=INK,lw=.6);ax.annotate('',xy=(x0,y),xytext=(x1,y),arrowprops={'arrowstyle':'<->','lw':.8,'color':INK,'shrinkA':0,'shrinkB':0});ax.text((x0+x1)/2,y+8,label,ha='center',fontsize=8,color=INK,bbox={'fc':'white','ec':'none','pad':1})
dimh(-15,1143,185,'1158 source assembly overall',60.3,42.5);dimh(0,274,-85,'274 source cone',-60.3,-30.15);dimh(274,1080,-85,'806 source straight tail',-30.15,-30.15);dimh(1080,1143,-85,'63',-30.15,-42.5)
ax.plot(C[0],C[1],'o',color='#be3a26',ms=4);ax.annotate('C = (161,42.5841,0)',xy=C[:2],xytext=(70,140),color='#a14d34',fontsize=8,arrowprops={'arrowstyle':'->','color':'#a14d34'})
ax.text(565,60,'tail OD60.3; wall2 chosen',fontsize=8,color=INK);ax.text(400,132,'inlet axis y80; L187 centerline CHOSEN',fontsize=8,color=colors['R03'])
bg.text(.045,.637,'SIDE / XY plane — dimensions and choices; cap silhouette is schematic here',color=INK,fontsize=9,weight='bold')

detail=fig.add_axes([.745,.407,.22,.235]);render_mesh(detail,[parts[0],parts[1]],zoom=True)
bg.text(.745,.640,'PORT DETAIL / 계산 포트',color=INK,fontsize=10,weight='bold');bg.text(.745,.402,'원본 B4 laser profile과 동일함 미확인',color=INK,fontsize=8)

tableax=fig.add_axes([.045,.15,.68,.24]);tableax.axis('off')
rows=[['Chamber L/OD','274 / 120.6→60.3','SOURCE B4'],['C and angle','(161,42.5841,0) / 32°','B1 INTERPRETED → DERIVED'],['Port and miter','OD46.4 cylinder∩cone','NEW CALCULATED REVIEW'],['Inlet wall / straight L','2 / 187 centerline','DESIGNER SELECTED'],['Cap projection / profile','15 / spherical R128.703','DERIVED h / NEW PROFILE'],['Tail L/OD/wall','806 / 60.3 / 2','SOURCE L·OD / CHOSEN wall'],['Original 110 and187','edge/miter references','NOT centerline cut values'],['Fuel / ignition / mounts','not defined','MISSING, not added']]
table=tableax.table(cellText=rows,colLabels=['PARAMETER','VALUE mm / deg','SOURCE vs DESIGNER'],cellLoc='left',loc='center',colWidths=[.32,.35,.33]);table.auto_set_font_size(False);table.set_fontsize(8);table.scale(1,1.3)
for (row,col),cell in table.get_celld().items():cell.set_edgecolor('#cbd9e3');cell.set_facecolor('#edf3f7' if row==0 else 'white')
bg.text(.755,.345,'원본 큰 지름121은 B1 반올림값.',fontsize=8,color=INK);bg.text(.755,.318,'B4 부품값120.6을 사용했습니다.',fontsize=8,color=INK)
bg.text(.755,.277,'포트 3D 좌표 CSV는 검토용.',fontsize=8,color=INK);bg.text(.755,.250,'전개·레이저 cut file로 발행 안 함.',fontsize=8,color=INK)
bg.text(.755,.207,'새 캡·벽·길이 선택은 표시했으며,',fontsize=8,color=INK);bg.text(.755,.180,'100 N·10분 운전 근거가 아닙니다.',fontsize=8,color=INK)
bg.text(.03,.068,'COLD ASSEMBLY / 형상·접합 위치 검토안 — 제작·연소·성능 검증된 전체 엔진 도면 아님',color=INK,fontsize=11,weight='bold')
bg.text(.03,.039,'원본 포트 / dome profile / 110·187 miter references / forming & welding / fuel & ignition / engine interfaces remain unresolved.',color=INK,fontsize=8)
bg.text(.97,.018,'UBI-COLD / REV A / A3 / SOURCE + EXPLICIT DESIGNER CHOICES',ha='right',fontsize=8,color=INK)
for ext in ['pdf','svg','png']:fig.savefig(P/'DRAWINGS'/('UBI_cold_geometry_review.'+ext),dpi=200,facecolor='white')
plt.close(fig)
(P/'README_KO.md').write_text('''# UBI B1/B4 기반 냉간 형상 검토안

**GEOMETRY REVIEW ONLY / COLD ASSEMBLY / NOT A WORKING ENGINE DESIGN**

이 패키지는 원본 B1/B4 치수와 명시적 새 선택값으로 조립 외형과 접합 위치를 구체화한 검토용 STEP입니다. 작동 엔진 제작도면으로 발행하지 않습니다. 원본은 Santos (2024), UBI 논문의 B1 PDF105/printed81, B4 PDF108/printed84, B2/B3 및 printed32의 판재 자료입니다.

원추의 큰 rim 평면을 x=0, 작은 끝을 x=274로 둡니다. 원본 OD120.6→60.3과 축 길이274, 판재 normal2mm를 사용합니다. 원본 B1의161mm 기준 해석과148°로부터32°를 사용하여 C=(161,42.584124,0), u=(cos32°,sin32°,0)의 분기관 축을 계산했습니다. Ø46.4 cylinder와 원추의 교차를 새 포트 검토안으로 만들었습니다. 원본 B4의 laser profile과 동일하다고 확인하지 않았습니다.

`B4_RAW_UNPERFORATED_REFERENCE.step`는 포트 없는 원추 참고 형상입니다. 별도 R01은 계산 포트가 있는 새 검토안, R02/R03은 명시적 2mm 벽과 equal-angle miter를 적용한 흡입관, R04는 새로 선택한 구면 캡입니다. R05는 원본 길이806/OD60.3에2mm벽을 선택한 배기관, R06/R07은 원본 B2/B3 플레어 치수입니다. 이름 있는 조립체 STEP는7개 독립 솔리드를 포함합니다.

새 선택값은 `source_vs_designer_parameters.csv`와 JSON 및 A3 도면에 모두 분리 표시했습니다. 캡 projection15mm는289−274의 도면 차에서 유도했으나, 구면 형상 자체는 새 선택입니다. 구면을 선택했을 때 R=(60.3²+15²)/(2×15)=128.703mm입니다. 원본에는 sphere radius가 없습니다. 흡입관 finished wall은 미확인이고2mm는 선택값입니다. 원본187과110은 edge/miter reference이므로, 모델의 straight centerline187은 같은 값의 새 선택이며 원본 centerline 길이라고 주장하지 않습니다.

표시된 포트 좌표 CSV는 곡면상의3D 교차 검토용입니다. 판재 전개 hole이나 laser cut contour로 발행하지 않았습니다. 원본의 longitudinal seam 방향, fit/weld allowance, 실제 제작·용접·성형 공정은 미확정입니다.

인접 부품은 명목 외경과 끝면 위치로 배치했습니다. 구면 캡의 안쪽 rim과 원추 내경은 완전히 정렬되지 않으며, normal-wall 원추와 원통의 연결부에도 내경 단차가 있습니다. 계산 포트/분기관은 외벽 saddle edge 접촉, 분기관/직관은 동일 평면 miter입니다. 이는 접합 위치 검토이며 용접 준비·fit·허용오차의 제작 적합성을 입증하지 않습니다. 세부 내경 및 저장 STEP 재열기 검증은 `fresh_export_verification.json`에 기록합니다.

질량은 저장 STEP 금속 체적 × 가정 밀도 7850kg/m³인 형상 추정입니다. 용접재, 피팅, 연료·점화 부품, 엔진 장착부와 프레임은 포함하지 않습니다. `source_vs_designer_parameters.json`의 `mass_estimate` 값을 확인하십시오.

연료 인젝터, 점화 구멍과 위치, 시동 조건, 장착부는 추가하지 않았습니다. 공력·음향·열·강도·100N추력·10분 연속 운전을 검증하지 않았습니다. 형상을 그렸다는 사실과 작동 엔진 완성 가능성은 별개이며, 남은 항목은 JSON `remaining_gaps`에 기록했습니다.

원본 URL: https://ubibliorum.ubi.pt/server/api/core/bitstreams/50e91576-4326-40c2-9f65-b00927c6e9b0/content
''',encoding='utf8')
print('COLD_GEOMETRY_REVIEW_GENERATED',json.dumps({'bounds_mm':[b.xlen,b.ylen,b.zlen],'part_count':7,'scope':scope,'C_mm':C.tolist(),'J_mm':J.tolist()}))
