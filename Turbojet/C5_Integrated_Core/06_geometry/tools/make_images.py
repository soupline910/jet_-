"""Source-backed dimensions, actual mesh sections, and assumed air ledger plots."""
from pathlib import Path
import json,hashlib,math
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.font_manager import FontProperties
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1];raw=(ROOT.parent/'shared/parameters.json').read_bytes();p=json.loads(raw);sha=hashlib.sha256(raw).hexdigest()
font='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc';plt.rcParams.update({'font.family':FontProperties(fname=font).get_name(),'axes.unicode_minus':False,'font.size':10,'figure.facecolor':'#f3f5f0','axes.facecolor':'#f3f5f0','axes.edgecolor':'#8a9b8b','text.color':'#244735','axes.labelcolor':'#244735','xtick.color':'#607c66','ytick.color':'#607c66','savefig.facecolor':'#f3f5f0'})
# Explicitly register CJK fonts on hosts with an old Matplotlib font cache.
from matplotlib import font_manager
font_manager.fontManager.addfont(font)
plt.rcParams['font.family']=FontProperties(fname=font).get_name()
colors={'case':'#697e89','air':'#1385b7','rotor':'#cf921d','liner':'#d85827','fuel':'#228957','hot':'#8c6d73'}
names={'minimal_change':'최소 변경 후보','performance_candidate':'성능 우선 후보'}
fig=plt.figure(figsize=(16,11));gs=fig.add_gridspec(3,2,height_ratios=[1.15,1.15,1.1],hspace=.4,wspace=.28)
for k,v in enumerate(names):
    g=p['geometry']['variants'][v];j=json.loads((ROOT/'candidate'/v/'actual_mesh_sections.json').read_text());ax=fig.add_subplot(gs[k,:])
    for row in j['sections']['meridional_y0']:
        segments=[[[a[0]*1000,a[2]*1000],[b[0]*1000,b[2]*1000]] for a,b in row['segments_m']]
        ax.add_collection(LineCollection(segments,colors=colors.get(row['material'],'#607a70'),linewidths=.8))
    L=g['case']['x1_m']*1000;R=(g['case']['inner_radius_m']+g['case']['wall_thickness_m'])*1000
    ax.set(xlim=(-18,L+18),ylim=(-R-25,R+40),ylabel='반경 / 단면 높이 (mm)',xlabel='축방향 X (mm)');ax.set_aspect('equal',adjustable='box');ax.axhline(0,color='#bccabb',lw=.7,ls='--')
    ax.set_title(f"{names[v]} · 저장된 360° 메시의 Y=0 교선 / L {L:g} · 본체 Ø{2*R:g} · 압축기 Ø{2*g['compressor']['exit_radius_m']*1000:g} mm",loc='left',fontsize=12)
    ax.annotate('',xy=(0,R+16),xytext=(L,R+16),arrowprops={'arrowstyle':'|-|','color':'#52735c','lw':1});ax.text(L/2,R+20,f'{L:g} mm (조건부 배치)',ha='center',fontsize=9)
    xd=g['combustor']['dome_x0_m']*1000;xe=g['combustor']['liner_end_x_m']*1000;ax.axvline(xd,color='#e5a281',ls=':',lw=.8);ax.axvline(xe,color='#e5a281',ls=':',lw=.8)
    ax.text((xd+xe)/2,0,'연소기 / 실제 라이너 구멍\n화염 안정·냉각 검증 없음',ha='center',va='center',fontsize=8,color='#9a4b2c')
v='performance_candidate';j=json.loads((ROOT/'candidate'/v/'actual_mesh_sections.json').read_text())
for k,key in enumerate(['dome_mid','outer_dilution_row']):
    ax=fig.add_subplot(gs[2,k])
    for row in j['sections'][key]:
        seg=[[[a[1]*1000,a[2]*1000],[b[1]*1000,b[2]*1000]] for a,b in row['segments_m']]
        ax.add_collection(LineCollection(seg,colors=colors.get(row['material'],'#607a70'),linewidths=.8))
    R=(p['geometry']['variants'][v]['case']['inner_radius_m']+p['geometry']['variants'][v]['case']['wall_thickness_m'])*1000
    ax.set(xlim=(-R-8,R+8),ylim=(-R-8,R+8),xlabel='Y (mm)',ylabel='Z (mm)');ax.set_aspect('equal');ax.set_title('성능 우선 · '+{'dome_mid':'돔 실제 횡단면 / 8개 공기 포트','outer_dilution_row':'외측 희석공 행 실제 횡단면'}[key],loc='left',fontsize=10)
fig.suptitle('C5 · 조건부 치수와 실제 저장 메시 단면',x=.08,ha='left',fontsize=18,y=.98);fig.text(.08,.025,'SI 메시(m) × 1000 → mm. 그림의 치수·벽·간극은 설계 가정이며 제작·가공 공차 발행값이 아닙니다.\n'+p['revision']+' / parameters SHA-256 '+sha,fontsize=8,color='#657e65');fig.savefig(ROOT/'images/dimensions_and_sections.png',dpi=180,bbox_inches='tight');plt.close(fig)
# Hole layout is the actual frozen full-circumference coordinate table, not a flow prediction.
v='performance_candidate';g=p['geometry']['variants'][v];b=g['combustor'];fig,(ax,bar)=plt.subplots(2,1,figsize=(15,8),gridspec_kw={'height_ratios':[3,1]});zcolors={'primary':'#b13a21','mixing':'#d18b31','dilution':'#277db4','cooling':'#46905c'}
for row in b['hole_rows']:
    y=np.asarray([row['phase_deg']+360*i/row['count'] for i in range(row['count'])])%360;x=np.repeat(row['x_m']*1000,row['count'])
    mark='o' if row['surface']!='inner' else 's';ax.scatter(x,y,s=(row['diameter_m']*1000)**2*2.0,color=zcolors[row['zone']],marker=mark,alpha=.8,edgecolors='white',linewidth=.4)
ax.set(xlabel='축방향 X (mm)',ylabel='원주 각도 (°)',ylim=(-10,370),title='성능 우선 후보 · 232개 실제 Boolean 구멍 배치 (원: 돔/외측, 사각형: 내측)');ax.grid(alpha=.15)
f=p['variants'][v]['combustor']['air_fraction_targets'];start=0
for key,label,color in [('primary','1차','#b13a21'),('mixing','혼합','#d18b31'),('dilution','희석','#277db4'),('cooling','냉각','#46905c'),('seal_overboard','밀봉/누설','#93a58d')]:
    value=f[key]*100;bar.barh(0,value,left=start,color=color,height=.65);bar.text(start+value/2,0,(f'{label}\n{value:g}%' if value>5 else f'{value:g}%'),ha='center',va='center',color='white',fontsize=10 if value>5 else 7);start+=value
bar.set(xlim=(0,100),yticks=[],xlabel='연소기 입구 공기에 대한 목표 장부 (%)');bar.set_title('가정한 분배 목표 · 실제 유량/유선/화염 안정 또는 냉각 성능 측정값 아님',loc='left',fontsize=11)
fig.suptitle('C5 · 공기 분배와 실제 구멍을 구분해서 보기',x=.08,ha='left',fontsize=18);fig.text(.08,.015,'구멍 크기: 고정 Cd와 공통 정압차 가정으로 사이징. 3 mm 내측 공급 통로의 압력 구배·제트·냉각막·분무는 미검증.\n'+p['revision']+' / parameters SHA-256 '+sha,fontsize=8,color='#657e65');fig.tight_layout(rect=(0,.06,1,.93));fig.savefig(ROOT/'images/air_distribution.png',dpi=180);plt.close(fig)
# Actual saved-metal and saved-fluid section details of the new clearance cavities.
fig=plt.figure(figsize=(16,11));gs=fig.add_gridspec(3,2,height_ratios=[1,1,1.1],hspace=.45,wspace=.28)
for k,v in enumerate(names):
    g=p['geometry']['variants'][v];cav=g['backface_cavity'];cp=g['compressor'];sections=json.loads((ROOT/'candidate'/v/'actual_mesh_sections.json').read_text())['sections']['meridional_y0'];fluidsections=json.loads((ROOT/'candidate'/v/(v+'_fluid_full_annulus_sections.json')).read_text())['sections_y0']
    for j in range(2):
        ax=fig.add_subplot(gs[k,j])
        for row in sections:
            seg=[[[a[0]*1000,a[2]*1000],[b[0]*1000,b[2]*1000]] for a,b in row['segments_m']];ax.add_collection(LineCollection(seg,colors=colors.get(row['material'],'#607a70'),linewidths=1.1))
        for row in fluidsections:
            seg=[[[a[0]*1000,a[2]*1000],[b[0]*1000,b[2]*1000]] for a,b in row['segments_m']];ax.add_collection(LineCollection(seg,colors='#169cbb',linewidths=.6,linestyles='dashed'))
        rear=cp['backplate_x1_m']*1000;gap=cav['backface_gap_m']*1000
        if j==0:
            rr=cp['exit_radius_m']*1000;ax.set(xlim=(cp['backplate_x0_m']*1000-2,rear+7),ylim=(rr-5,rr+9));title='외주 간극과 실제 뒤판 공동'
        else:
            r0=cav['cavity_envelope_inner_radius_m']*1000+10;ax.set(xlim=(rear-1,rear+1.2),ylim=(r0,r0+5));title='실제 축방향 뒤판 간극 확대'
            yy=r0+2.5;ax.annotate('',xy=(rear,yy),xytext=(rear+gap,yy),arrowprops={'arrowstyle':'<->','color':'#254b39','lw':1.2});ax.text(rear+gap/2,yy+.55,f'{gap:g} mm',ha='center',fontsize=10)
        ax.set_title(names[v]+' · '+title,loc='left',fontsize=11);ax.set(xlabel='X (mm)',ylabel='R = Z (mm)');ax.grid(alpha=.13)
ax=fig.add_subplot(gs[2,:]);v='minimal_change';j=json.loads((ROOT/'candidate'/v/'actual_mesh_sections.json').read_text());jf=json.loads((ROOT/'candidate'/v/(v+'_fluid_full_annulus_sections.json')).read_text())
for row in j['sections']['meridional_y0']:
    seg=[[[a[0]*1000,a[2]*1000],[b[0]*1000,b[2]*1000]] for a,b in row['segments_m']];ax.add_collection(LineCollection(seg,colors=colors.get(row['material'],'#607a70'),linewidths=1.1))
for row in jf['sections_y0']:
    seg=[[[a[0]*1000,a[2]*1000],[b[0]*1000,b[2]*1000]] for a,b in row['segments_m']];ax.add_collection(LineCollection(seg,colors='#169cbb',linewidths=.8,linestyles='dashed'))
gx=p['geometry']['variants'][v];x0=gx['turbine_interface']['x1_m']*1000;x1=(gx['shaft']['x1_m']+gx['compressor']['tip_clearance_m'])*1000;ax.set(xlim=(x0-2,x1+4),ylim=(0,24),xlabel='X (mm)',ylabel='R = Z (mm)',title='최소 변경 · 실제 정지 중심체 블라인드 보어와 별도 공기 공동 / R8.3 mm, X474–485.3 mm (공통 값의 유도 치수)');ax.grid(alpha=.13)
fig.suptitle('C5 · 실제 저장 메시로 확인한 간극·공동·계산상 인터페이스',x=.08,ha='left',fontsize=17);fig.text(.08,.02,'실선: 실제 고체 / 파선: 실제 유체 체적 경계. R12 mm 축 밀봉 포트는 계산상 마감이며 물리적 밀봉 벽이 아닙니다.\n0.3 mm는 조건부 공통 설계값이며 열간 간극·베어링·지지·누설·풍손을 검증하지 않았습니다. '+p['revision']+' / SHA '+sha,fontsize=8,color='#657e65');fig.savefig(ROOT/'images/backface_cavity_sections.png',dpi=180,bbox_inches='tight');plt.close(fig)
# Caption the CAD-generated render panels, preserving their actual pixels.
for v,title in names.items():
    for suffix,label in [('physical_full360','360° 물리 고체'),('cutaway','표시용 절개 / 물리·CFD 유로로 사용 금지'),('fluid_full_annulus','실제 금속을 제외한 정지 코어 공기 체적'),('exploded','표시용 분해 배치 / 위치는 조립 치수 아님')]:
        path=ROOT/'images'/(v+'_'+suffix+'.png')
        if not path.exists():continue
        im=Image.open(path).convert('RGB');im=im.crop((0,85,im.width,1085)) if im.height==1160 else im;canvas=Image.new('RGB',(im.width,im.height+160),'#f3f5f0');canvas.paste(im,(0,85));draw=ImageDraw.Draw(canvas)
        draw.text((45,20),'C5 · '+title+' / '+label,font=ImageFont.truetype(font,29),fill='#244735')
        draw.text((45,im.height+100),'조건부 R&D 형상 · NGV/터빈은 경계 연결부 · 원자화기/매니폴드/고온 성능 미확정 · 제작 확정 도면 아님',font=ImageFont.truetype(font,18),fill='#806044')
        draw.text((45,im.height+128),p['revision']+' / parameters SHA-256 '+sha,font=ImageFont.truetype(font,15),fill='#6b806b');canvas.save(path)
print('C5_IMAGES_CREATED',sha)
