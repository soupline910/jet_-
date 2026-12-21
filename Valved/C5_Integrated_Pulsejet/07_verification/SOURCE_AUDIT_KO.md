# 독립 원문·원형 감사

검토일: 2026-10-22 UTC. F가 Exa Search와 Fetch로 직접 확보한 텍스트를 `sources/`에 보존한다. 검색 결과, 초록, 원문 발췌, 완전한 논문 접근을 구분한다. 아래 문헌에서 새 후보의 연소 위상·추력·내구 데이터를 생성하거나 이전하지 않는다.

| 원문 | 직접 확인한 위치·조건 | 새 모델 적용 한계 |
|---|---|---|
| C. T. McCalley, *Experimental Investigations of Liquid Fueled Pulsejet Engines*, NCSU 석사학위논문, 2006, [공식 resolver](http://lib.ncsu.edu/resolver/1840.16/649) | §1.3 인쇄 pp10–12: 전방 흡입구인 25 cm 무밸브 시험에서 추력과 TSFC를 측정하지 않았다고 명시. §6.1 pp81–83, Fig6-1: 기체 propane, 7.14/9.13 mm 흡입관, 5.08 cm 연장관을 비교; 온도는 흡입구 1D 상류/출구 1D 하류에서 측정; 모델 최대 주파수 오차 13% | 온도·형상·연료가 다른 새 U형 후보의 위상 검증이나 정밀 주파수/추력 보정계수가 아님. §6.4 pp87–93 Figs6-6/6-10은 짧은 관 비교에서 연료 3.5→3.0 SLPM도 변경됨 |
| M. W. Tofique et al., *Investigation of the influence of valve reed-impact seat plate interaction on their impact fatigue properties*, Purdue ICEC 2018 paper1431, [공식 원문](https://docs.lib.purdue.edu/icec/2607) | paper1431 pp4–6 §3.1, Fig2: 냉간 compressor용 Flap-X reed, 공기 pulse305 Hz/2.2 ms, 변위 laser와 plate piezo; 초기400 ms 평균 충격속도; 50 million cycle runout. Fig2·3에서 seat재료/열처리에 따른 수명 변화와 runout 제외한 평균을 구별 | 새 pulsejet reed의 고온 S–N곡선이나 허용충격속도가 아님. seat재료/대칭 배치/표면/하중 조건을 생략한 수명 이전 불가 |
| M. Libralato, A. Contarini, *Impact Fatigue on Suction Valve Reed: New Experimental Approach*, Purdue ICEC 2004 paper1717, [공식 원문](https://docs.lib.purdue.edu/icec/1717) | `TEST-BENCH FEATURES`, Fig2.1: 위상차 있는 두 공기류로 실제 reed와 seat를 시험; 약250–300 Hz 고유진동수, 공기 pulse 최대1000 Hz, 변위센서 표본화>100 kHz; 충격속도는 변위 미분 | 단순 탄성 정적 응력이나 충격 전 운동에너지 하나로 피로 통과를 선언할 수 없음. 실제 조합/통계/충격속도 증거 필요 |
| D. Durox et al., *Rayleigh criterion and acoustic energy balance in unconfined self-sustained oscillating flames*, **Combustion and Flame156(1),106–119(2009)**, [DOI10.1016/j.combustflame.2008.07.016](https://doi.org/10.1016/j.combustflame.2008.07.016) | publisher가 제공한 Introduction와 §5 `Acoustic energy balance` 발췌, Eq(1) 언급·Fig13: `∂E/∂t+divF=S−D`, `S=(γ−1)/(ρc²)〈p′q′〉`; 경계 flux와 소산을 넘어야 에너지 성장. 평균 유속이 작다는 가정과 entropy wave 영향의 한계를 명시 | 전체 PDF/정확한 식별 인쇄쪽은 확보하지 못함. 두 비구속 flame의 실험이며 새 pulsejet의 flame transfer function이나 열위상 근거가 아님. 양의 Rayleigh integral만으로 자기여진 충분조건이 되지 않음 |
| B.-T. Chu, *Stability of systems containing a heat source: the Rayleigh criterion*, NACA RM56D27,1956, [NASA원문 handle](http://hdl.handle.net/2060/19930089361) | 확보 OCR의 `ANALYTICAL FORMULATION`, Eq(17) 언급, Fig1·2: 작은 교란, 관내 평균유속≪음속, 평면 집중열원. 순기계일이 소산보다 커야 성장한다고 명시 | OCR의 식·쪽 손상으로 정확한 계수를 읽을 수 없는 부분은 수치 입력으로 사용하지 않음. 큰 진폭/혼합/비선형 reed/열간 포화의 직접 검증 아님 |
| K. Saito et al., *Fundamental Operating Mechanism for a Twin Valveless Pulse Combustor*, **1993**, [DOI10.1080/00102209308935301](https://doi.org/10.1080/00102209308935301) | 초록만 확보: OH chemiluminescence, ensemble pressure/heat release, high-speed schlieren. equivalence ratio에 따라 phase/frequency 변화, mixing의 중요성 | 원문 쪽·그림·정량 위상은 미확보. 위상/이득을 임의 생성하거나 새 단일 U형 장치에 실험값으로 적용하지 않음 |

Firecrawl의 직접 원문 보강 시도는 연결 계정 credit 부족으로 실행되지 않았다. 우회 네트워크·계정 재시도 없이 Exa가 반환한 접근 가능한 텍스트만 사용했다. DOI/publisher에서 불완전한 문헌은 불완전하게 표기한다.

## 원형 저장 형상

`extract_blend_independent.py`를 새 Blender4.3.2 프로세스에서 실행했다. 원래 mm 단위(저장 `scale_length=0.0010000000474974513`)와 world 정점/face를 직접 보존했다. 각 물체의 무병합 edge와 coincident seam 병합 후 edge 수를 별도로 기록한다. 겉보기 접합과 welded topology는 다르다.

`baseline_geometry_audit.json`은 endpoint ring을 별도 convex-hull 원맞춤으로 측정한다. Valveless는 inlet ID 약37→39 mm, rear transition→chamber ID 약114→112 mm의 1 mm radial step을 포함하며 chamber/transition은 표시 반절개다. Valved는 inlet x75 mm와 chamber x110 mm 사이35 mm의 밀봉되지 않은 symbolic cassette span, 축 z180→185 mm의5 mm offset, transition→tail ID57→59 mm를 포함한다. 외곽1400×420×260 mm/1100×200×240 mm가 맞아도 물리 유로·reed 기능·음향 조율이 검증되는 것은 아니다.

## 공급사 재료 값 독립 확인 (2026-10-23)

- [Alleima 7C27Mo2 공식 PDF](https://www.alleima.com/en/technical-center/material-datasheets/strip-steel/alleima-7c27mo2-compressor-valve-steel/?show=pdf), 갱신2025-12-02: 인쇄p2는 표준 두께0.152±0.005 mm, p4는 tumbling 시편의 양진동 굽힘 피로±865 MPa/파손확률5%와 Goodman584±584 MPa의 유도값, p5는ρ7.7g/cm³·k20°C24W/mK·cp50–100°C460J/kgK, p6는 E20°C210GPa다. 인쇄p2의350°C/30–60분은 stress-relief 제조 공정 권고이며 작동온도 한계가 아니다. 새 고온 pulsejet 피로 허용값·수명으로 옮기지 않는다.
- [Outokumpu 공식 Steel grades, properties and global standards](https://www.outokumpu.com/-/media/from-sharepoint/documents/product/outokumpu-steel-grades-properties-global-standards.pdf), **Physical properties Table13**, 직접 재확보한 텍스트의 열 표제와 EN1.4307/4307 행을 독립 대조했다. `7.9 200 172 16.0 18.0 15 20 500 0.73 N`은 각각ρRT7.9kg/dm³, E_RT200/E400°C172GPa, 평균α20–100°C16/20–400°C18×10⁻⁶/K, k_RT15/k400°C20W/mK, cp_RT500J/kgK, 전기저항0.73, 비자성 N이다. 추출 텍스트에 정확한 PDF 인쇄쪽이 없어 Table13을 locator로 사용한다. 공식 cold Core range Table7 및 issuer2016 gradePDFp5도 RT값을 확인하며, 400°C값은 이 별도 Table13에서 확인했다.
- `sources/alleima_official.json`, `outokumpu_official.json`, `outokumpu_grade_primary_rehost.json`, `outokumpu_table13_official.json`은 F가 직접 fetch한 원시 응답이다. 동일 가정의 산술 검사는 공급사 수치의 실제 납품재/열처리/표면/용접/고온 부하 적용성 검증을 대신하지 않는다.
