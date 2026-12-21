"""CAD-style document composition; geometry and dimensions mirror generate_concepts.py.
No operational manufacturing geometry is represented. Run with system Python.
"""
import os,json,math,sys,argparse
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Polygon, Circle, Arc
from matplotlib import font_manager
from PIL import Image, ImageDraw, ImageFont

HERE=os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from concept_paths import engine_path
FONT='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
FONTPROP=font_manager.FontProperties(fname=FONT)
plt.rcParams['font.family']=FONTPROP.get_name()
plt.rcParams['axes.unicode_minus']=False
plt.rcParams['font.size']=10
INK='#25394c';MUTED='#617489';AIR='#1682b8';RED='#df4d38';YELLOW='#efb620';SHELL='#84929f';FRAME='#536373';FUEL='#149c55'

def r(ax,x,y,w,h,face,alpha=.16,edge=None,lw=1.1):
    p=Rectangle((x,y),w,h,facecolor=face,edgecolor=edge or face,lw=lw,alpha=alpha)
    ax.add_patch(p); return p

def dim(ax,a,b,label,orient='h',offset=0,fontsize=10):
    if orient=='h':
        x0,y0=a;x1,y1=b;y=max(y0,y1)+offset
        ax.plot([x0,x0],[y0,y],color=INK,lw=.55);ax.plot([x1,x1],[y1,y],color=INK,lw=.55)
        ax.annotate('',xy=(x0,y),xytext=(x1,y),arrowprops={'arrowstyle':'<->','color':INK,'lw':.8,'shrinkA':0,'shrinkB':0})
        ax.text((x0+x1)/2,y+3,label,color=INK,ha='center',va='bottom',fontsize=fontsize,bbox={'facecolor':'white','edgecolor':'none','pad':1.5})
    else:
        x0,y0=a;x1,y1=b;x=max(x0,x1)+offset
        ax.plot([x0,x],[y0,y0],color=INK,lw=.55);ax.plot([x1,x],[y1,y1],color=INK,lw=.55)
        ax.annotate('',xy=(x,y0),xytext=(x,y1),arrowprops={'arrowstyle':'<->','color':INK,'lw':.8,'shrinkA':0,'shrinkB':0})
        ax.text(x+5,(y0+y1)/2,label,color=INK,ha='left',va='center',fontsize=fontsize,bbox={'facecolor':'white','edgecolor':'none','pad':1.5})

def arrow(ax,start,end,text,color=AIR):
    ax.annotate(text,xy=end,xytext=start,color=color,fontsize=9,ha='center',va='center',arrowprops={'arrowstyle':'->','color':color,'lw':1.2})

def base(title,subtitle,stem):
    fig=plt.figure(figsize=(15,11.5),facecolor='#f5f8fb')
    ax=fig.add_axes([0,0,1,1]);ax.axis('off')
    ax.add_patch(Rectangle((0,.907),1,.093,color='#122b43'))
    ax.text(.035,.961,title,color='white',fontsize=22,weight='bold',va='center')
    ax.text(.035,.925,subtitle,color='#dbe8f3',fontsize=10,va='center')
    ax.text(.965,.94,'CONCEPT ONLY\nNOT FOR FABRICATION',color='#ffcf82',fontsize=11,ha='right',va='center',weight='bold')
    footer='배치·유로 검토 | 표시 치수는 설계자 가정값 | 공기·연료 통로의 형상 검사이며 운전·성능 검증 아님' if stem.startswith('03') else '교육용 외형·배치 개념 | 표시 치수는 설계자가 선택한 가정값 | 100 N 성능 입증 자료 아님'
    ax.text(.035,.065,footer,color=INK,fontsize=11,weight='bold')
    ax.text(.035,.038,'연소·로터 공력·운전 조건·공차는 미검증. 단위: mm. 파랑=공기 / 빨강=연소부 / 노랑=회전체 / 초록=연료.',color=MUTED,fontsize=9)
    revision='REV C1 / 2026-10-20' if stem.startswith('03') else 'REV C0 / 2026-10-11'
    ax.text(.965,.021,stem+'  •  '+revision,ha='right',color=MUTED,fontsize=8)
    ax3=fig.add_axes([.025,.495,.615,.40]);ax3.axis('off')
    im=Image.open(engine_path(stem,'_cutaway.png'))
    ax3.imshow(im)
    ax.text(.04,.515,'3D CUTAWAY / 내부 구성 확인',color=INK,fontsize=10,weight='bold')
    return fig,ax

def summary(fig,lines,notes):
    ax=fig.add_axes([.667,.52,.30,.355]);ax.axis('off')
    ax.add_patch(Rectangle((0,0),1,1,facecolor='white',edgecolor='#dde6ee',lw=1.0))
    ax.text(.06,.94,'배치 검토 치수 / PACKAGING',fontsize=12,color=INK,weight='bold',va='top')
    y=.80
    for label,value in lines:
        ax.text(.06,y,label,fontsize=10,color=MUTED,va='center')
        ax.text(.94,y,value,fontsize=12,color=INK,ha='right',va='center',weight='bold')
        y-=.10
    y-=.025
    for note in notes:
        ax.text(.06,y,note,fontsize=9,color=INK,va='top');y-=.10

def setup_ortho(fig,rect,title,xlim,ylim):
    ax=fig.add_axes(rect,facecolor='white')
    ax.set_xlim(*xlim);ax.set_ylim(*ylim);ax.set_aspect('equal');ax.axis('off')
    ax.text(.005,.985,title,transform=ax.transAxes,color=INK,fontsize=10,weight='bold',va='top')
    return ax

def valveless():
    stem='01_valveless_concept'
    fig,back=base('01  밸브리스 펄스제트 — U형','Lockwood / Hiller 형태의 배치 개념 • 두 열린 끝의 방향을 확인하는 비교용 모델',stem)
    summary(fig,[('지지대 포함 외곽','1400 × 420 × 260'),('챔버 외경 × 길이','Ø120 × 300'),('흡입관 / 배기관 외경','Ø45 / Ø65')],['두 열린 끝: 같은 +X 방향','U형 중심선: 음향 조율값 아님','공용 받침대 1500 × 500: 별도 / 숨김'])
    # Plan view. y=-90 chamber, y=+90 long return tail.
    ax=setup_ortho(fig,[.035,.295,.93,.205],'TOP / 위에서 본 외형',(-150,1600),(-290,330))
    r(ax,0,-210,1400,420,FRAME,.04,FRAME,.8)
    for yy in [-210,186]: r(ax,0,yy,1400,24,FRAME,.14)
    ax.plot([0,1450],[0,0],color=MUTED,lw=.55,ls=(0,(10,4,2,4)))
    r(ax,170,-150,300,120,RED,.25)
    ax.add_patch(Polygon([[125,-122.5],[170,-150],[170,-30],[125,-57.5]],closed=True,facecolor=RED,edgecolor=RED,alpha=.25))
    ax.add_patch(Polygon([[470,-150],[540,-112.5],[540,-67.5],[470,-30]],closed=True,facecolor=RED,edgecolor=RED,alpha=.25))
    r(ax,540,-112.5,180,45,AIR,.28)
    r(ax,125,57.5,1275,65,SHELL,.28)
    angles=np.linspace(math.pi/2,3*math.pi/2,100)
    outer=np.c_[125+122.5*np.cos(angles),122.5*np.sin(angles)]
    inner=np.c_[125+57.5*np.cos(angles[::-1]),57.5*np.sin(angles[::-1])]
    ax.add_patch(Polygon(np.r_[outer,inner],facecolor=SHELL,edgecolor=SHELL,alpha=.28))
    dim(ax,(0,210),(1400,210),'1400 overall',offset=65)
    dim(ax,(1400,-210),(1400,210),'420',orient='v',offset=90)
    dim(ax,(170,-150),(470,-150),'300 chamber',offset=-80,fontsize=9)
    dim(ax,(470,-150),(470,-30),'Ø120',orient='v',offset=45,fontsize=9)
    arrow(ax,(820,-90),(970,-90),'+X',AIR)
    arrow(ax,(1200,90),(1350,90),'+X',SHELL)
    ax.text(790,-145,'흡입관 Ø45',color=AIR,fontsize=9)
    ax.text(960,135,'배기관 Ø65',color=INK,fontsize=9)
    ax.text(40,-260,'지지대 경계 포함',color=MUTED,fontsize=8)
    ax=setup_ortho(fig,[.035,.10,.93,.175],'SIDE / 측면 외형',(-150,1600),(-55,380))
    r(ax,0,0,1400,20,FRAME,.22)
    for x,z in [(308,134),(952,161.5)]:r(ax,x-10,20,20,z-20,FRAME,.22)
    r(ax,125,167.5,1275,65,SHELL,.16)
    r(ax,170,140,300,120,RED,.22)
    ax.add_patch(Polygon([[470,140],[540,177.5],[540,222.5],[470,260]],facecolor=RED,edgecolor=RED,alpha=.22))
    r(ax,540,177.5,180,45,AIR,.24)
    dim(ax,(1400,0),(1400,260),'260',orient='v',offset=90)
    ax.text(180,95,'연소 챔버 (개념)',color=RED,fontsize=9)
    ax.text(810,255,'배기관 Ø65 / 열린 끝 +X',color=INK,fontsize=9)
    save(fig,stem)

def valved():
    stem='02_valved_concept'
    fig,back=base('02  밸브식 펄스제트 — 직선형','흡입부의 별도 밸브 카세트와 챔버·배기관의 조립 관계를 보여 주는 개념',stem)
    summary(fig,[('지지대 포함 외곽','1100 × 200 × 240'),('챔버 외경 × 길이','Ø110 × 260'),('배기관 외경','Ø65'),('상징적 카세트 면','120 × 120')],['분리 가능한 카세트 객체 그룹','리드 크기·두께·작동 조건 미정','공용 받침대 1500 × 500: 별도 / 숨김'])
    ax=setup_ortho(fig,[.035,.295,.93,.205],'TOP / 위에서 본 외형',(-130,1290),(-205,245))
    r(ax,0,-100,1100,200,FRAME,.04,FRAME,.8)
    for yy in [-100,76]:r(ax,0,yy,1100,24,FRAME,.14)
    r(ax,0,-45,75,90,AIR,.22)
    r(ax,75,-60,35,120,AIR,.30)
    r(ax,110,-55,260,110,RED,.24)
    ax.add_patch(Polygon([[370,-55],[435,-32.5],[435,32.5],[370,55]],facecolor=RED,edgecolor=RED,alpha=.24))
    r(ax,435,-32.5,665,65,SHELL,.24)
    ax.plot([0,1100],[0,0],color=MUTED,lw=.55,ls=(0,(10,4,2,4)))
    dim(ax,(0,100),(1100,100),'1100 overall',offset=70)
    dim(ax,(1100,-100),(1100,100),'200',orient='v',offset=85)
    dim(ax,(110,-55),(370,-55),'260 chamber',offset=-80,fontsize=9)
    dim(ax,(370,-55),(370,55),'Ø110',orient='v',offset=38,fontsize=9)
    ax.text(650,72,'배기관 Ø65',color=INK,fontsize=9)
    ax.text(600,-100,'직선 축선 / 길이는 음향 조율값 아님',color=MUTED,fontsize=8)
    ax=setup_ortho(fig,[.035,.10,.75,.175],'SIDE / 측면 외형',(-130,1290),(-40,345))
    r(ax,0,0,1100,20,FRAME,.22)
    for x,z in [(242,124),(748,146.5)]:r(ax,x-10,20,20,z-20,FRAME,.22)
    r(ax,0,135,75,90,AIR,.22)
    r(ax,75,120,35,120,AIR,.3)
    r(ax,110,130,260,110,RED,.24)
    ax.add_patch(Polygon([[370,130],[435,152.5],[435,217.5],[370,240]],facecolor=RED,edgecolor=RED,alpha=.24))
    r(ax,435,152.5,665,65,SHELL,.24)
    dim(ax,(1100,0),(1100,240),'240',orient='v',offset=75)
    ax.text(130,75,'카세트 별도 그룹',color=AIR,fontsize=9)
    ax=setup_ortho(fig,[.82,.12,.15,.16],'CASSETTE FACE',(-40,190),(-35,190))
    r(ax,0,0,120,120,AIR,.15)
    for yy in [35,60,85]:ax.plot([13,107],[yy,yy],color=YELLOW,lw=2)
    for xx in [35,60,85]:ax.plot([xx,xx],[13,107],color=YELLOW,lw=2)
    dim(ax,(0,120),(120,120),'120',offset=22,fontsize=9)
    dim(ax,(120,0),(120,120),'120',orient='v',offset=22,fontsize=9)
    ax.text(60,-25,'상징 형상 / 리드 치수 아님',ha='center',fontsize=7,color=MUTED)
    save(fig,stem)

def turbojet():
    stem='03_turbojet_concept'
    fig,back=base('03  터보제트 — 공기·연료 유로 수정 C1','원심 압축기 둘레 → 열린 디퓨저 → 플리넘 → 앞판·라이너 공기구멍 / 별도 연료 매니폴드',stem)
    summary(fig,[('엔진 본체 길이 × 외경','650 × Ø180'),('연료 포트 포함 높이','198'),('압축기 / 터빈 직경','Ø140 / Ø120')],['임펠러 뒤 원판 유지 / 공기는 둘레로 배출','앞판·라이너에 실제 메시 구멍 적용','초록: 중공 매니폴드와 8개 분사기 위치','구멍·노즐 크기는 설명용 / 운전 설계 미정'])
    ax=setup_ortho(fig,[.035,.12,.78,.35],'AIR / FUEL PATH — 축·반경 개략 단면, 비제작도',(-110,760),(-100,330))
    r(ax,0,0,650,180,SHELL,.13)
    for xx in [0,80,160,220,390,460,650]:ax.plot([xx,xx],[0,180],color=SHELL,lw=.75)
    r(ax,0,5,80,170,AIR,.10)
    r(ax,142,20,8,140,YELLOW,.48)
    for sign in [-1,1]:
        ax.add_patch(Polygon([[94,90+sign*24],[134,90+sign*70],[142,90+sign*70],[142,90+sign*24]],facecolor=YELLOW,edgecolor=YELLOW,alpha=.45))
    r(ax,75,55,25,70,AIR,.16)
    for y in [6,160]:r(ax,130,y,4,14,AIR,.7)
    for y in [12,161]:r(ax,145,y,5,7,AIR,.7)
    for y in [3,174]:r(ax,134,y,86,3,AIR,.6)
    ax.add_patch(Polygon([[150,12],[220,49],[220,52],[150,15]],facecolor=AIR,edgecolor=AIR,alpha=.55))
    ax.add_patch(Polygon([[150,168],[220,131],[220,128],[150,165]],facecolor=AIR,edgecolor=AIR,alpha=.55))
    for y in [20,135]:r(ax,232,y,158,25,RED,.10)
    for y in [16,160]:
        for x0,x1 in [(232,276.5),(283.5,345),(355,390)]:r(ax,x0,y,x1-x0,4,RED,.65)
    for y in [45,131]:
        for x0,x1 in [(232,282),(288,346),(354,390)]:r(ax,x0,y,x1-x0,4,RED,.65)
    for y,h in [(16,9),(39,10),(131,10),(155,9)]:r(ax,228,y,4,h,RED,.75)
    for sign in [-1,1]:
        ring_y=90+sign*80;nozzle_y=90+sign*58
        ax.add_patch(Circle((214,ring_y),2,facecolor=FUEL,edgecolor=FUEL))
        ax.plot([214,218,244],[ring_y,nozzle_y,nozzle_y],color=FUEL,lw=1.8)
        ax.annotate('',xy=(252,nozzle_y),xytext=(241,nozzle_y),arrowprops={'arrowstyle':'->','color':FUEL,'lw':1.6})
    ax.plot([214,214],[170,198],color=FUEL,lw=2)
    ax.annotate('연료 공급 포트',xy=(214,198),xytext=(270,214),color=FUEL,fontsize=8,arrowprops={'arrowstyle':'->','color':FUEL,'lw':.8})
    for coords in [[(122,156),(138,170),(177,170),(221,151),(260,151)],[(270,171),(280,171),(280,150)],[(340,171),(350,171),(350,150)]]:
        ax.plot(*zip(*coords),color=AIR,lw=1.4)
        ax.annotate('',xy=coords[-1],xytext=coords[-2],arrowprops={'arrowstyle':'->','color':AIR,'lw':1.4})
    r(ax,390,30,70,120,YELLOW,.21)
    ax.add_patch(Polygon([[460,12],[650,35],[650,145],[460,168]],facecolor=SHELL,edgecolor=SHELL,alpha=.17))
    r(ax,80,82,405,16,YELLOW,.8)
    ax.plot([0,650],[90,90],color=INK,lw=.55,ls=(0,(10,4,2,4)))
    dim(ax,(0,180),(650,180),'650 overall',offset=125,fontsize=11)
    dim(ax,(0,0),(0,180),'Ø180',orient='v',offset=-67,fontsize=10)
    segments=[(0,80,'80','흡입부'),(80,160,'80','원심\n압축기'),(160,220,'60','디퓨저\n복귀 유로'),(220,390,'170','환형 연소기'),(390,460,'70','터빈'),(460,650,'190','배기부')]
    for start,end,lab,name in segments:
        dim(ax,(start,180),(end,180),lab,offset=57,fontsize=9)
        ax.text((start+end)/2,200,name,ha='center',color=INK,fontsize=8)
    ax.text(305,70,'공통 축 → 압축기·터빈 연결',color='#9d7600',ha='center',fontsize=8,weight='bold')
    ax.text(310,112,'환형 연소 공간',color=RED,ha='center',fontsize=9)
    ax.text(120,-20,'원심 압축기 Ø140',color=INK,ha='center',fontsize=9)
    ax.text(425,-20,'터빈 Ø120',color=INK,ha='center',fontsize=9)
    ax.text(325,-72,'80 + 80 + 60 + 170 + 70 + 190 = 650 mm',color=MUTED,ha='center',fontsize=9)
    ax=setup_ortho(fig,[.832,.19,.14,.24],'DOME / 앞판 배치 개념',(-105,105),(-135,145))
    ax.add_patch(Circle((0,0),90,edgecolor=SHELL,facecolor='none',lw=1))
    ax.add_patch(Circle((0,0),74,edgecolor=RED,facecolor='#f5c5bd',lw=1.2))
    ax.add_patch(Circle((0,0),41,edgecolor=RED,facecolor='white',lw=1))
    for i in range(8):
        angle=math.radians(15+45*i);p=(58*math.cos(angle),58*math.sin(angle))
        ax.add_patch(Circle(p,7,edgecolor=AIR,facecolor='white',lw=1))
        ax.add_patch(Circle(p,1.6,edgecolor=FUEL,facecolor=FUEL))
    ax.text(0,-108,'파랑 구멍 = 1차 공기',ha='center',color=AIR,fontsize=7)
    ax.text(0,-124,'초록 중심 = 분사기 위치',ha='center',color=FUEL,fontsize=7)
    save(fig,stem)

def turbojet_flow_and_fuel():
    fig=plt.figure(figsize=(15,10.6),facecolor='#f5f8fb')
    ax=fig.add_axes([0,0,1,1]);ax.axis('off')
    ax.add_patch(Rectangle((0,.88),1,.12,color='#122b43'))
    ax.text(.04,.95,'터보제트 C1 — 공기 통로와 연료 공급',fontsize=24,color='white',weight='bold',va='center')
    ax.text(.04,.90,'형상 연결을 설명하는 구성도 · 규격 연료 부품과 운전 조건은 아직 선정하지 않았습니다.',fontsize=11,color='#dbe8f3')
    ax.text(.04,.83,'공기 경로 — 뒤 원판을 관통하지 않고 임펠러 바깥 둘레로 나옵니다.',fontsize=15,color=INK,weight='bold')
    boxes=[(.04,'흡입구'),(.20,'원심 압축기'),(.36,'디퓨저·복귀로'),(.52,'플리넘'),(.68,'연소실'),(.84,'터빈·배기')]
    for x,label in boxes:
        ax.add_patch(Rectangle((x,.70),.12,.075,facecolor='white',edgecolor=AIR,lw=1.4))
        ax.text(x+.06,.737,label,ha='center',va='center',fontsize=11,color=INK)
        if x<.84:ax.annotate('',xy=(x+.16,.737),xytext=(x+.12,.737),arrowprops={'arrowstyle':'->','color':AIR,'lw':1.8})
    ax.text(.52,.655,'플리넘에서 공기가 나뉩니다:',fontsize=11,color=INK)
    for y,label in [(.61,'앞판 공기구멍 → 분사기 주변의 1차 공기'),(.56,'라이너 공기구멍 → 혼합·희석 공기'),(.51,'라이너 안팎 공간 → 냉각용 공기 경로 개념')]:
        ax.text(.55,y,'→ '+label,fontsize=11,color=AIR)
    ax.text(.04,.45,'연료 경로 — 액체연료 공급 구성 개념',fontsize=15,color=INK,weight='bold')
    components=[('탱크',.04),('필터',.19),('펌프·압력 제어',.34),('차단 밸브',.52),('외부 공급 포트',.69),('환형 매니폴드',.85)]
    for i,(label,x) in enumerate(components):
        width=.11 if i!=2 else .14
        ax.add_patch(Rectangle((x,.32),width,.075,facecolor='white',edgecolor=FUEL,lw=1.4))
        ax.text(x+width/2,.357,label,ha='center',va='center',fontsize=10,color=INK)
        if i<len(components)-1:
            ax.annotate('',xy=(components[i+1][1],.357),xytext=(x+width,.357),arrowprops={'arrowstyle':'->','color':FUEL,'lw':1.8})
    ax.annotate('8개 분사기 위치 → 연소실',xy=(.90,.32),xytext=(.68,.24),color=FUEL,fontsize=12,ha='center',arrowprops={'arrowstyle':'<-','color':FUEL,'lw':1.4})
    ax.text(.04,.19,'모델에 반영: 중공 공급 포트·매니폴드·분기관, 앞판과 라이너의 실제 메시 구멍.',fontsize=11,color=INK)
    ax.text(.04,.145,'미정: 실제 미립화 분사기, 연료 유량·공급 압력, 압축기 맵, 점화·시동·제어·밀봉·냉각 설계.',fontsize=11,color=INK)
    ax.text(.04,.10,'공기구멍과 분사기 위치·개수·크기는 설명용 배치값입니다. 성능이나 제작 적합성을 검증한 치수가 아닙니다.',fontsize=11,color=RED)
    ax.text(.04,.045,'정적 형상 통로 검사 ≠ 공기 유량·압력·연소·미립화·추력 시험. REV C1 / 2026-10-20',fontsize=10,color=MUTED)
    fig.savefig(engine_path('03_turbojet_concept','_flow_and_fuel.png'),dpi=220,facecolor=fig.get_facecolor())
    plt.close(fig)

def save(fig,stem):
    path=engine_path(stem,'_dimension_sheet.png')
    fig.savefig(path,dpi=220,facecolor=fig.get_facecolor())
    plt.close(fig)

def stamp_cutaways(selected='all'):
    bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
    for stem,title in [('01_valveless_concept','VALVELESS U-SHAPE'),('02_valved_concept','VALVED STRAIGHT'),('03_turbojet_concept','CENTRIFUGAL TURBOJET')]:
        if selected!='all' and selected not in stem:continue
        path=engine_path(stem,'_cutaway.png')
        im=Image.open(path).convert('RGBA')
        out=Image.new('RGB',(im.width,im.height+140),'#f5f8fb')
        out.paste(im,(0,80),im)
        dr=ImageDraw.Draw(out)
        dr.rectangle((0,0,im.width,80),fill='#122b43')
        dr.text((30,23),title,fill='white',font=ImageFont.truetype(bold,27))
        dr.text((im.width-800,25),'CONCEPT ONLY / NOT FOR FABRICATION',fill='#ffcf82',font=ImageFont.truetype(bold,23))
        dr.text((30,im.height+100),'Designer-selected packaging geometry. No thrust, RPM, acoustic or fabrication validation.',fill='#536373',font=ImageFont.truetype(bold,20))
        out.save(path)

if __name__=='__main__':
    # Compose using unstamped transparent cutaway first; then stamp standalone images.
    parser=argparse.ArgumentParser()
    parser.add_argument('--only',choices=['all','valveless','valved','turbojet'],default='all')
    selected=parser.parse_args().only
    for name,build in [('valveless',valveless),('valved',valved),('turbojet',turbojet)]:
        if selected in ('all',name):build()
    if selected in ('all','turbojet'):turbojet_flow_and_fuel()
    stamp_cutaways(selected)
    ims=[Image.open(engine_path(s,'_dimension_sheet.png')).convert('RGB') for s in ['01_valveless_concept','02_valved_concept','03_turbojet_concept']]
    thumbw=1100;thumbh=round(ims[0].height*thumbw/ims[0].width)
    contact=Image.new('RGB',(thumbw*3,thumbh),'white')
    for i,im in enumerate(ims):contact.paste(im.resize((thumbw,thumbh),Image.Resampling.LANCZOS),(i*thumbw,0))
    contact.save(os.path.join(HERE,'00_three_concepts_overview.png'))
    print('THREE_DIMENSION_SHEETS_AND_CUTAWAY_STAMPS_COMPLETE')
