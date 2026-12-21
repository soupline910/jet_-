"""Build the C4 review figure and a self-contained Korean report; no blend writes."""
from pathlib import Path
import json, math, base64, html
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Polygon
from matplotlib.font_manager import FontProperties

ROOT=Path(__file__).resolve().parent
OUT=ROOT;OUT.mkdir(exist_ok=True)
routes=json.loads((ROOT/'connectivity/full_routes_20_mm.json').read_text())
allroutes=routes['routes'] if isinstance(routes,dict) else routes
assert len(allroutes)==20 and all(r['pass_clear'] for r in allroutes)
minimum=min(r['conservative_clearance_lower_bound_mm'] for r in allroutes)
source_hash='bdf6aa250309b77f3f68e3e2fbf6dc84f057f31976bced4c83e860defb4cb900'
font=FontProperties(fname='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc')
plt.rcParams.update({'font.family':font.get_name(),'font.size':10,'axes.unicode_minus':False})
from matplotlib import font_manager
font_manager.fontManager.addfont(font.get_file())
fig,ax=plt.subplots(figsize=(13.2,5.8),dpi=180)
fig.patch.set_facecolor('#f5f6ef');ax.set_facecolor('#f5f6ef')
shell='#b2b9b7';blue='#78bdcf';yellow='#e4c45e';red='#d78769'
def rect(x,y,w,h,c):ax.add_patch(Rectangle((x,y),w,h,facecolor=c,edgecolor='none'))
rect(65,87,335,3,shell);rect(80,0,320,8,yellow);rect(80,8,62,10,yellow)
rect(142,0,8,70,yellow)
rect(130,70,4,14,blue);rect(145,71,5,7,blue);rect(134,84,86,3,blue)
ax.add_patch(Polygon([(150,75),(150,78),(220,41),(220,38)],facecolor=blue))
rect(232,45,158,25,'#ffe7d8')
for x0,x1 in [(232,276.5),(283.5,345),(355,390)]:rect(x0,70,x1-x0,4,red)
for x0,x1 in [(232,282),(288,346),(354,390)]:rect(x0,41,x1-x0,4,red)
rect(228,41,4,10,red);rect(228,65,4,9,red)
# Projection in X/r; the route changes azimuth in 3-D. Ports shown unfolded.
selected=next(r for r in allroutes if r.get('label',r.get('id'))=='FULL_intake_swept_impeller_return_dome_port_15')
pts=selected['points_mm'];x=[p[0] for p in pts];r=[math.hypot(p[1],p[2]-90) for p in pts]
ax.plot(x,r,color='#106caa',linewidth=2.4,zorder=5)
for k in [2,7,15,len(x)-2]:
 if k<len(x)-1:ax.annotate('',xy=(x[k+1],r[k+1]),xytext=(x[k],r[k]),arrowprops=dict(arrowstyle='->',color='#106caa',lw=2),zorder=6)
ax.annotate('검은 표시: 회전 뒤판\n축방향 직진은 막히지만\n원심 압축기의 정상 구성',(146,42),xytext=(82,44),fontsize=10,ha='center',arrowprops=dict(arrowstyle='->',color='#66572e'),color='#66572e')
ax.annotate('① 날개 사이 → 외주 출구',(138,70),xytext=(97,98),fontsize=10,arrowprops=dict(arrowstyle='->',color='#2e7187'),color='#2e7187')
ax.annotate('② 원판 둘레로 복귀\n연결부 반경 간격 약 6 mm',(153,81),xytext=(194,99),ha='center',fontsize=10,arrowprops=dict(arrowstyle='->',color='#2e7187'),color='#2e7187')
ax.annotate('③ 앞판의 실제 공기구멍',(230,58),xytext=(252,88),ha='center',fontsize=10,arrowprops=dict(arrowstyle='->',color='#2e7187'),color='#2e7187')
ax.text(306,53,'흰 표시 부근의 연소 공간\n내측·외측 라이너 사이 R45–70',ha='center',va='center',fontsize=11,color='#8b4c36')
ax.annotate('내측 공급 공간',(248,28),xytext=(300,21),color='#7867a6',arrowprops=dict(arrowstyle='->',color='#7867a6'))
ax.text(325,80,'외측 공급 공간',ha='center',color='#7867a6')
ax.text(94,21,'흡입 측',color='#307f9a')
ax.set_xlim(65,400);ax.set_ylim(-2,112);ax.set_xlabel('축 방향 X [mm]');ax.set_ylabel('중심축으로부터 반경 R [mm]')
ax.grid(alpha=.12);ax.set_axisbelow(True);ax.spines[['top','right']].set_visible(False)
fig.suptitle('C4 공기 경로 검토 — 뒤판을 통과하지 않고 바깥 둘레로 이동',fontproperties=font,fontsize=17,y=.99)
fig.text(.07,.02,'X–R 배치 설명도 · 포트 방향 전개 · 파란 선은 실제 메시에서 검사한 경로의 투영입니다. 실제 유선/유량/제작 치수 검증이 아닙니다.',fontproperties=font,fontsize=9,color='#667364')
fig.subplots_adjust(top=.91,bottom=.15,left=.07,right=.98)
fig.savefig(OUT/'airflow_path_review.png',bbox_inches='tight');plt.close(fig)

md=f'''# C4 · 검은 뒤판과 연소실 공기 공급 검토

검은 표시의 원심압축기 뒤판 때문에 연소실로 가는 공기가 완전히 차단되는 형상 결함은 확인되지 않았습니다. 뒤판은 유지했습니다. 흡입구에서 날개 사이를 지나 원판 외주, 디퓨저 복귀 통로, 연소실 앞판과 라이너의 실제 공기구멍으로 이어지는 빈 공간이 있습니다.

검사한 원본은 C3_local_fuel_clearance.blend이며 SHA-256은 `{source_hash}`입니다. 검사 전후 동일합니다. 물리 부품 49개를 평가한 Blender 4.3.2 메시 기준이며, 화면 화살표나 열린 절개면을 우회 경로로 쓰지 않았습니다.

## 이번에 확인한 것

| 검사 | 결과와 해석 |
| --- | --- |
| 흡입구부터 연소실까지 | 보존된 반쪽의 4개 포트 방향 × 앞판·외측 1차·외측 희석·내측 1차·내측 희석 = 20개 전체 경로가 통과했습니다. |
| 고체 관통 여부 | 실제 삼각형 BVH 교차 검사와 세 방향 내부/외부 판정에서 고체 충돌이 없었습니다. 경로는 y>0, r≤86 mm에 제한했습니다. |
| 경로의 여유 | 최대 0.25 mm 간격 최근접 표면 거리 표본에서 연속 선분 거리의 보수적 하한은 전체 20경로 모두 {minimum:.3f} mm 이상입니다. 이는 검사 선의 공간 여유이며 가공 공차·회전 간극·공기 유량이 아닙니다. |
| 막힌 벽 대조군 | 뒤판을 직진하는 선과 앞판/라이너의 구멍 사이를 지나는 선은 실제 금속 벽에 맞았습니다. 단순히 모든 경로를 통과로 판정하는 검사가 아닙니다. |
| 독립 형상 검토 | 다른 스크립트에서 연속 흡입→연소실 경로, 반절개에 남은 앞판 4개 포트·라이너 16개 포트와 흡입 eye/날개 분리를 재확인했습니다. |

## 치수와 남은 판단

날개 끝의 축방향 출구 높이는 약 8 mm, 복귀 연결부의 반경 방향 간격은 약 6 mm, 복귀 통로 끝과 앞판 사이 축방향 길이는 8 mm입니다. 연결이 있다는 사실만으로 이 크기가 목표 공기량에 충분하다고 판단할 수 없습니다. 압축기 운전점·압력회복·손실·각 공기구멍의 분배·연소 안정성·냉각은 미검증입니다. 이전 C3 OpenFOAM 해석은 x551–650 mm의 배기 말단 부분모델이어서 이번 흡입/연소실 공급의 근거로 사용하지 않았습니다.

## 반영한 변경

Blender와 GLB의 물리 메시를 보존했습니다. Three.js에 ‘공기 경로’ 보기, 검사한 앞판/내측/외측 공급 경로 3개, 화면에서만 뒤판을 숨기는 스위치, 실제 유선/유량과 구별하는 설명을 추가했습니다. 검사 경로는 가려진 구간까지 확인하도록 투시 겹침 표시로 그립니다. 파란 경로는 앞판으로, 보라색 분기는 라이너로 연결됩니다. 경로는 원본 좌표에서 검증한 꺾은 선을 그대로 사용했습니다.

## 재현과 팀

geometry/는 저장 메시 형상·경로·대조군을, connectivity/는 20개 전체 경로와 제한된 단면 탐색을, review/는 구성 원리와 기존 CFD 범위를 검토합니다. qa/는 실제 WebGL 브라우저 동작을 확인합니다. 모든 담당 에이전트는 요청하신 GPT-6.1-sol / max 설정으로 실행했습니다. TEAM_PROMPTS_KO.md에 지시 내용과 역할을 남겼습니다.

주요 재현 명령: `blender -b -t 2 --python connectivity/probe_connectivity.py -- --blend ../C3_Simulation/01_geometry/corrected_variant/C3_local_fuel_clearance.blend --out /tmp/c4-airpath-check`. 체크 스크립트는 입력 Blender 파일을 저장하지 않습니다. 고정 방위의 2D 탐색 일부가 실패한 기록은 휘어진 날개를 하나의 평면이 가로지르기 때문이며, 3D로 꺾이는 전체 경로의 폐색을 뜻하지 않습니다.
'''
(OUT/'README_KO.md').write_text(md)
image64=base64.b64encode((OUT/'airflow_path_review.png').read_bytes()).decode()
def para(s):return '<p>'+html.escape(s)+'</p>'
body='<h1>C4 · 압축기 뒤판과 연소실 공기 경로</h1><p class="lead">검은 뒤판으로 인한 완전 폐색은 확인되지 않았습니다.</p>'
body+=para('공기는 원판 바깥 둘레를 돌아 디퓨저·복귀 통로를 거쳐 연소실 앞판 및 라이너 구멍으로 들어갑니다. 실제 저장 메시를 검사한 결과에 따라 뒤판의 물리 형상을 유지했습니다.')
body+=f'<img src="data:image/png;base64,{image64}">'
body+='<h2>검사 결과</h2><table><tr><th>항목</th><th>결과</th></tr><tr><td>전체 경로</td><td>4개 포트 방향 × 5개 공급 목적지 = 20개 통과</td></tr><tr><td>고체 충돌 / 내부 판정</td><td>0건 / 세 방향 판정에서 재료 내부 표본 0개</td></tr><tr><td>검사 경로의 표면 거리 하한</td><td>최대 0.25 mm 표본 간격 기준 '+f'{minimum:.3f}'+' mm 이상</td></tr><tr><td>대조 검사</td><td>뒤판 직진 및 포트 사이의 벽은 예상대로 검출</td></tr><tr><td>원본</td><td>Blender·GLB 메시와 원본 해시 유지</td></tr></table>'
body+='<div class="pagebreak"></div><h1>해석 범위와 반영 내용</h1>'
body+='<h2>통로 개방과 공기량의 적합성은 별개의 판단입니다</h2>'+para('이 검사는 반절개에 남은 실제 벽과 포트 사이에서 빈 공간의 연속 연결을 확인합니다. 열린 절개면이나 외부 공간으로 빠지는 우회를 허용하지 않았습니다. 경로의 표면 거리는 가공 공차·회전 간극·공기 유량을 뜻하지 않습니다.')
body+=para('출구 높이 약 8 mm, 복귀 연결부 반경 간격 약 6 mm, 앞판 앞 연결 길이 8 mm 등의 배치값이 남아 있습니다. 압축기 운전점, 압력 회복과 손실, 앞판/라이너 공기 분배, 연소 안정성과 냉각은 검증되지 않았습니다. 기존 C3 CFD의 영역은 배기 말단 x551–650 mm이므로 이번 공급 경로의 성능 증거로 사용하지 않았습니다.')
body+='<h2>Three.js에 반영한 내용</h2>'+para('‘공기 경로’ 보기에서 검사한 앞판·외측·내측 공급 경로를 표시합니다. 뒤판 스위치는 화면 표시만 바꾸며 실제 모델을 관통시키지 않습니다. 파란 선과 보라색 분기는 정적 공간 연결을 확인한 경로이며 실제 CFD 유선이나 유량 분배가 아닙니다.')
body+='<h2>팀과 재현 자료</h2>'+para('GPT-6.1-sol / max 에이전트가 형상, 독립 연결 검사, 공력 구성 원리, 브라우저 검증을 나눠 수행했습니다. 원본 SHA-256, 모든 경로의 좌표와 표본 여유, 막힌 벽 대조군, 재현 Python 코드, 역할별 지시 내용과 검토 결과를 함께 제공합니다.')
body+='<p class="hash">입력: C3_local_fuel_clearance.blend<br>SHA-256: '+source_hash+'</p>'
style='''@page{size:A4;margin:16mm}body{font-family:"Noto Sans CJK KR","Noto Sans CJK JP",sans-serif;color:#283b34;font-size:10pt;line-height:1.7}h1{font-size:21pt;line-height:1.35;margin:0 0 12px}h2{font-size:13pt;margin:21px 0 7px}.lead{font-size:12pt;color:#176b80;font-weight:bold}img{width:100%;margin:6px 0}table{width:100%;border-collapse:collapse;font-size:9pt}td,th{padding:7px 10px;border-bottom:1px solid #dce3d7;text-align:left}th{background:#edf2e7}.pagebreak{break-before:page}.hash{font-size:8pt;overflow-wrap:anywhere;color:#68756b}'''
(OUT/'report.html').write_text('<!doctype html><html lang="ko"><meta charset="utf-8"><title>C4 공기 경로 검토</title><style>'+style+'</style><body>'+body+'</body></html>')
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
 browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
 page=browser.new_page();page.set_content((OUT/'report.html').read_text(),wait_until='load');page.pdf(path=str(OUT/'터보제트_C4_공기경로_검토.pdf'),format='A4',print_background=True);browser.close()
print(json.dumps({'verifiedFullRoutes':len(allroutes),'minClearanceLowerBoundMM':minimum,'figure':str(OUT/'airflow_path_review.png'),'pdf':str(OUT/'터보제트_C4_공기경로_검토.pdf')},ensure_ascii=False))
