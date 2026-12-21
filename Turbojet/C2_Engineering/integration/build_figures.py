"""Generate explanatory engineering figures, not fabrication drawings."""
from pathlib import Path
import csv
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
FONT=FontProperties(fname='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc')
plt.rcParams.update({'axes.unicode_minus':False,'font.size':11,'svg.fonttype':'none'})

def text(ax,x,y,s,**kw):
    return ax.text(x,y,s,fontproperties=FONT,**kw)

def box(ax,x,y,w,h,label,color='#e8eff9'):
    ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0.015',
       facecolor=color,edgecolor='#40536b',linewidth=1.2))
    text(ax,x+w/2,y+h/2,label,ha='center',va='center',fontsize=10)

def arrow(ax,a,b,color='#315c85',dashed=False):
    ax.add_patch(FancyArrowPatch(a,b,arrowstyle='-|>',mutation_scale=14,
        color=color,linewidth=1.6,linestyle='--' if dashed else '-'))

def system():
    fig,ax=plt.subplots(figsize=(15,9),facecolor='white')
    ax.set(xlim=(0,15),ylim=(0,9));ax.axis('off')
    text(ax,.25,8.6,'C2 터보제트 시스템 인터페이스',fontsize=22,weight='bold',color='#153650')
    text(ax,.25,8.15,'기능·연결 요구도 / 치수 도면 아님 / 실제 맵·회전수·부품 선정 미완료',fontsize=12,color='#a34920')
    for x,w,label in [(0.3,2.1,'흡입 → 압축기\n임펠러·디퓨저·리턴'),(3.1,2.1,'연소기\n분무·재순환·냉각'),(5.9,2.1,'NGV·터빈\n전이부·슈라우드'),(8.7,2.1,'배기 노즐\n유효 면적·압손')]:
        box(ax,x,5.7,w,1.1,label)
    for a,b in [(2.4,3.1),(5.2,5.9),(8.,8.7)]:arrow(ax,(a,6.25),(b,6.25))
    arrow(ax,(.1,6.25),(.3,6.25));arrow(ax,(10.8,6.25),(11.6,6.25))
    text(ax,11.8,6.25,'설치 순추력\n15m/s에서 평가',va='center',fontsize=11)
    box(ax,3.1,4.0,4.9,1.0,'공통축·베어링·윤활·냉각·씰\n같은 실제 rpm / 강도·진동·열간 간극', '#e7f1eb')
    arrow(ax,(6.95,5.7),(6.95,5.0),'#24754a');arrow(ax,(3.1,4.5),(1.35,5.7),'#24754a')
    box(ax,.3,1.8,3.9,1.25,'탱크·펌프·계측·독립 NC 차단\n매니폴드·실제 미립화 분사기', '#fff1da')
    arrow(ax,(2.25,3.05),(4.15,5.7),'#b47517')
    box(ax,5.0,1.8,4.1,1.25,'시동·점화·배터리 / ECU\n독립 차단·rpm·온도·압력 계측', '#f0e9f7')
    arrow(ax,(7.05,3.05),(5.6,4.0),'#79558d',True)
    arrow(ax,(5.0,2.4),(4.2,2.4),'#79558d',True)
    box(ax,9.9,1.8,4.1,1.25,'30kg 카트·54km/h 바퀴·제동\n마운트·CG·속도·질량', '#edf0f2')
    arrow(ax,(12.,3.05),(12.,5.75),'#546476',True)
    text(ax,.35,.95,'조건부 A: 공기 0.124kg/s · 압축기 14.92kW · 연료 1.480kg/600초 · 등가 출구 Ø32.99mm',fontsize=12,color='#153650')
    text(ax,.35,.4,'A는 독립 가정의 보존식 예시이며 실제 작동점이 아니다. C1 출구 Ø102mm를 단독으로 축소해 성능을 확정할 수 없다.',fontsize=11,color='#a34920')
    fig.savefig(HERE/'system_interfaces.png',dpi=160,bbox_inches='tight')
    fig.savefig(HERE/'system_interfaces.pdf',bbox_inches='tight');plt.close(fig)

def loads():
    v=np.linspace(0,15,120);fig,axs=plt.subplots(1,2,figsize=(13,5),facecolor='white')
    for crr,cda,label in [(.01,.10,'낮은 저항 가정'),(.02,.30,'기준 가정'),(.03,.60,'높은 저항 가정')]:
        axs[0].plot(v,crr*30*9.81+.5*1.225*cda*v*v,label=label,linewidth=2)
    for a in axs:
        a.grid(alpha=.2);a.set_axisbelow(True)
        for t in a.get_xticklabels()+a.get_yticklabels():t.set_fontproperties(FONT)
    axs[0].set_xlabel('지면 기준 속도 (m/s)',fontproperties=FONT);axs[0].set_ylabel('무풍 정속 요구 추력 (N)',fontproperties=FONT)
    axs[0].set_title('질량 30kg만으로 추력이 정해지지 않음',fontproperties=FONT)
    axs[0].legend(prop=FONT)
    diameters=[102,32.98733787];areas=[np.pi*d*d/4 for d in diameters]
    axs[1].bar(['C1','조건부 A'],areas,color=['#466987','#d69a40'],width=.5)
    axs[1].set_ylabel('원형 환산 출구 면적 (mm²)',fontproperties=FONT)
    axs[1].set_title('출구 면적 불일치: 9.56배',fontproperties=FONT)
    for i,(d,a) in enumerate(zip(diameters,areas)):
        axs[1].text(i,a+120,f'Ø{d:.2f}mm\n{a:,.1f}mm²',ha='center',fontproperties=FONT)
    axs[1].set_ylim(0,10000)
    fig.suptitle('공학 검토용 민감도 / 노즐 변경 지시 또는 성능 입증 아님',fontproperties=FONT,fontsize=14)
    fig.tight_layout();fig.savefig(HERE/'load_and_nozzle_comparison.png',dpi=160);plt.close(fig)

if __name__=='__main__':system();loads()
