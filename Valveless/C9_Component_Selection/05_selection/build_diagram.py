"""Render the chosen exact-SKU core and the still-open physical interfaces."""
from pathlib import Path
import html
import json

HERE=Path(__file__).resolve().parent


def build():
    d=json.loads((HERE/'selection_decision.json').read_text())
    skus=d['selected_cold_kit']['orifice_SKUs']
    catalogue=json.loads((HERE.parent/'01_injector_catalog/injector_catalog.json').read_text())
    lookup={r['sku']:r for r in catalogue['catalog_records']}
    parts=[]
    parts.append('''<svg xmlns="http://www.w3.org/2000/svg" width="1480" height="1080" viewBox="0 0 1480 1080" role="img" aria-labelledby="title desc">
<title id="title">C9 정확 제품 후보와 미완결 연결부</title>
<desc id="desc">가변 LPG 조압과 최소 교체형 냉간 제한기 후보를 표시한다. 점선은 승인된 물리 연결이 아니다. 별도 열간 제트와 C7의 냉간 캡은 분리한다.</desc>
<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0L10,5L0,10z" fill="#64748b"/></marker></defs>
<style>text{font-family:'Noto Sans CJK KR','Noto Sans KR',sans-serif;fill:#172033;font-size:20px}.small{font-size:17px}.title{font-size:30px;font-weight:700}.label{font-size:23px;font-weight:700}.muted{fill:#475569}.box{fill:#fff;stroke:#94a3b8;stroke-width:2;rx:12}.candidate{fill:#e8f5ee;stroke:#17744c}.gap{fill:#fff7e5;stroke:#b97710}.blocked{fill:#fff1f0;stroke:#b34036}.line{stroke:#64748b;stroke-width:3;fill:none;stroke-dasharray:9 7;marker-end:url(#arrow)}</style>
<rect width="1480" height="1080" fill="#f7f9fc"/>
<text x="30" y="48" class="title">C9 조건부 후보 — 정확 부품 선택과 운전 승인 경계</text>
<text x="30" y="83" class="small muted">녹색: 조사한 정확 SKU 후보 / 황색: 실제 연결·정격·조달 미완결 / 적색: 열간 사용 미승인</text>''')

    def box(x,y,w,h,title,lines,kind='box'):
        parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" class="box {kind}"/>')
        parts.append(f'<text x="{x+18}" y="{y+34}" data-max-x="{x+w-12}" class="label">{html.escape(title)}</text>')
        for i,line in enumerate(lines):
            parts.append(f'<text x="{x+18}" y="{y+70+30*i}" data-max-x="{x+w-12}" class="small">{html.escape(line)}</text>')

    def arrow(x1,y1,x2,y2):
        parts.append(f'<path d="M{x1},{y1} L{x2},{y2}" class="line"/>')

    box(30,120,250,205,'실제 프로판 공급원',[
        '정확 용기/밸브 미선정','조성·기상취출·기화곡선','최저온도/잔량·600초','수동 격리·충전/임대비'], 'gap')
    box(320,120,330,205,'GOK 01 542 16',[
        'M50-V · manometer 포함','0.5–4 bar / 12 kg/h 표시','압력 기준은 게이지 가정','Komb.A → G3/8 LH-KN'], 'candidate')
    box(690,120,335,205,'차단·라인 후보',[
        'Bürkert 6027 PO19 / 322103','24 VDC NC · G3/8 female','GOK 호스 04 502 00','ID6.3 mm · 1.5 m · LH nut'], 'candidate')
    jet_lines=[f"{s}  ·  {lookup[s]['bore_mm']:.4f} mm" for s in skus]
    jet_lines += ['양단 1/8 inch NPT male','냉간 제한기 · 열간 제트 아님']
    box(1065,120,385,205+30*max(0,len(skus)-3),'선정 교체형 제한기',jet_lines,'candidate')
    for a,b in ((280,320),(650,690),(1025,1065)): arrow(a,218,b,218)

    box(30,360,1420,140,'미완결 연결·정격: 도식의 점선을 실제 조립 승인으로 읽지 않음',[
        '용기 W22.5 계열 여부 ↔ GOK Komb.A W21.8 좌면/실 확인  |  LH 호스 ↔ G3/8 female ↔ 1/8 NPT 변환품 미선정',
        '필터·과압 보호·실/피팅·열격리·기밀·계량·조압 droop/lock-up·역류/화염 적용성·국내 적용·도착 총액 미완결'], 'gap')

    box(30,535,520,180,'국내 저압 대안: 대광 DK-305',[
        '표시 설정 0.01–0.1 MPa · 게이지/절대 미확인','입구 L-W22.5-14山 → 출구 L-M16×1.5','39,100원 VAT 별도 + 표시 배송 3,000원','VAT 산술 포함 46,010원; 실제 총견적 미확인'], 'candidate')
    box(590,535,860,180,'저압 대안의 범위와 조건',[
        '실측 수요가 DK-305의 확인된 부하 압력/유량 안에 있을 때만 한 SKU씩 단계 구입',
        '2000 ℓ/h @0.05 MPa: 표준/실체적·온도·압력 위치 불명 → kg/h 보증으로 환산하지 않음',
        '압력계 0.3 MPa 스케일은 출구 3 bar 설정이 아님',
        '미확인 공구/장비를 무료로 가정하지 않음'], 'gap')
    arrow(550,622,590,622)

    box(30,750,1000,175,'별도 열간 제트·장착부 — 운전 릴리스 보류',[
        '냉간 제한기/계량부와 열간 분사·혼합·열전달 인터페이스를 구별',
        '정확 열간 SKU 또는 자격화된 새 도면·연료/P–T·열순환·맥동·역류·누설/혼합 자료 필요',
        '점화·전원·추력대·카트·장소·계측/교정·배송/세금의 전체 추가 비용 포함'], 'blocked')
    box(1070,750,380,175,'현재 C7 형상 보존',[
        'P007/P008 냉간 스텁/캡','캡 제거·ID3 제트 전용 안 함','새 운전 인터페이스 별도 개정','C1–C8/ThreeJS 변경 없음'], 'blocked')
    parts.append('<text x="30" y="978" class="small">50 psig = 3.44738 bar_g는 구경별 공기 카탈로그 보정 참조점이며 실제 엔진 설정이 아니다.</text>')
    parts.append('<text x="30" y="1012" class="small">공기 실교정 공급원/조압기·LPG 적합성은 별도 확인. 그림은 구매·점화·운전 가능한 완성 조립도면이 아니다.</text>')
    parts.append('<text x="30" y="1046" class="small muted">정확 범위/선정 조건/전체 비용 기능: selection_decision.json · kit_bom.csv · requirements.csv · REPORT_KO.md</text>')
    parts.append('</svg>')
    svg='\n'.join(parts)
    (HERE/'architecture_KO.svg').write_text(svg)
    audit='''<script>document.fonts.ready.then(()=>{let bad=[];for(const t of document.querySelectorAll('svg text')){let b=t.getBBox();let mx=Number(t.dataset.maxX||1455);if(b.x<0||b.y<0||b.x+b.width>mx||b.y+b.height>1080){bad.push({text:t.textContent,x:b.x,y:b.y,width:b.width,height:b.height,maxX:mx});}}let e=document.createElement('pre');e.id='bbox-audit';e.textContent=JSON.stringify({overflow_count:bad.length,overflow:bad});e.style.display='none';document.body.append(e);});</script>'''
    (HERE/'architecture_preview.html').write_text('<!doctype html><html lang="ko"><meta charset="utf-8"><style>body{margin:0;background:#f7f9fc}svg{display:block}</style>'+svg+audit+'</html>')
    print('Wrote architecture_KO.svg and its browser preview.')


if __name__ == '__main__': build()
