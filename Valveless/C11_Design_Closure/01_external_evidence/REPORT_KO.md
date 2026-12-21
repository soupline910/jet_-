공개 1차 문헌을 4개 확인했지만, C7의 실제 요구 연료유량·분사구 후압 파형·연료 접속부 금속/씰 온도를 확정할 자료는 확보하지 못했다. 다른 실험장치의 프로판 유량·공급압·가스온도와 계측 방법은 확보했다. 아래 값은 모두 해당 문헌의 장치에만 속하며 C7 실측 또는 C7 검증값이 아니다.

조사일: 2026-11-15 UTC. 기준 형상은 C7-VL-MC-S15-R1의 chamber ID112×L300 mm, tail ID59×직관L1275 mm, intake ID39×직관L180 mm, transitions 45/70 mm, U-return CLR90 mm·180°이다. C7 원본·C1~C10 파일을 변경하지 않았다. 이 작업은 문헌 조사이며 열간실험이나 연소 시뮬레이션을 수행하지 않았다.

자료 보존 형태는 커넥터 응답 JSON과 해당 PDF의 커넥터 추출문이다. 원본 PDF 바이너리를 다운로드·보존한 것으로 주장하지 않는다. OCR·레이아웃 오류 가능성이 있고 그림 곡선과 도면을 디지타이징하지 않았다. printed 페이지와 로컬 추출문 행은 다른 번호 체계다. 도구가 반환한 검색 게시일보다 논문 표지의 연도를 우선했다.

| 판정 대상 | 이번 조사 결과 | C7 설계 확정 여부 |
| --- | --- | --- |
| 연료 질량유량 | 다른 프로판 장치에서 0.65 g/s(200 s 탱크평균), 18.4 lb/h(약2.318 g/s), 별도 온도실험 4.5 g/s 사례 | 불가: 엔진·분사기·운전점·시간창이 다름 |
| 공급압 | UND Engine II의 9 psig, UMD 분사 플레넘 6 psig | 불가: C7 공급계통/유량/후압과 대응하지 않음 |
| 후압 파형 | UMD chamber/exit 측정 파형 그림 존재 | 불가: C7 분사구 위치 파형 아님; 수치 시계열/피크 디지타이징 없음 |
| 접속 온도 | 가스온도 및 대략적 duct 온도만 확인 | 불가: 피팅 금속/실링 요소의 측정점·온도·불확실성 없음 |
| 분사구경 | UND·UMD·UBI의 서로 다른 분사기 형상 존재 | 불가: 각 분사기의 운전과 혼합이 다름 |
| 완성 부품 조합/600 s 운전 | 같은 조합·같은 C7 장치의 증거 없음 | 불가 |

P1. Roger W. Engebretson, *Investigation on the Performance Characteristics of the Valveless Pulse Jet*, University of North Dakota, February 1965. [원문 URL](https://commons.und.edu/cgi/viewcontent.cgi?article=4957&context=theses), [저장 추출문](extracted/und_EXTRACTED.md), [원응답](raw/parallel_und.json).

- Ch.II printed pp.15–17: 설계 chamber 직경4 in, main engine length64 in, exhaust3 in, initial intake1.25 in; Schedule40 강관. 이는 저자가 선택한 관/설계 inch 치수이며 실제 ID를 정밀 측정했다는 뜻이 아니다. 따라서 101.6/76.2 mm를 C7 ID와 같은 기준의 실측값으로 쓰지 않았다.
- Ch.IV printed pp.31–36: 이후 분사공은 2개×11/64 in(각4.365625 mm), intake는1.5 in, 선택 길이11.25 in으로 변경했다. initial 7/64 in 분사기와 혼동하지 않는다. intake 위치가 달라지고 일부는 추력 분리 측정을 위해90°로 굽혔다. C7의180° exhaust U-return과 동일하지 않으며 곡률반경은 추출문에서 회수하지 못했다. Engine II는 intake position1과 flared exhaust 조합이다(printed p.38).
- Appendix SAMPLE CALCULATIONS printed p.49의 동일 예제: commercial propane 공급압9 psig(약62.053 kPa gauge), fuel18.4 lb/h(약0.00231836 kg/s), exhaust thrust2.7 lbf, intake thrust1.4 lbf, total4.1 lbf(약18.238 N), exhaust gas1040°F(560°C), intake/backflow gas310°F(약154.44°C).
- Ch.III printed pp.18–25: 연료 배관 맥동으로 기존 유량계 사용에 어려움이 있어 일정 공급압에서 탱크 연료 질량을 시간에 따라 재는 방식을 사용했다. 가스온도는 shielded thermocouple로 단면을 횡단한 뒤 면적가중 평균을 사용했다. 공기유량·A:F는 별도 가정과 추력·온도로 유도한 근사값이므로 직접 공기유량 실측으로 취급하지 않는다.
- printed p.25는 평균 wall static pressure 측정이 대체로 실패했고 측정 배관 길이·manometer 변경이 지시값을 크게 바꿨다고 명시한다. frequency용 압력센서 사용을 정량 후압 검증으로 바꾸지 않는다. 인용한 유량·가스온도의 완전한 수치 불확실성 예산과 피팅 금속/씰 온도는 회수되지 않았다.

P2. Daanish Maqbool, *An Acoustic Analysis of Valveless Pulsejet Engines*, University of Maryland, 2015. [원문 URL](https://api.drum.lib.umd.edu/server/api/core/bitstreams/457ba39d-cf1c-4edc-b281-668120f8a401/content), [저장 추출문](extracted/umd_EXTRACTED.md), [원응답](raw/parallel_umd_full.json). 본문 Ch.2의 큰 단일 straight 장치만 아래에 사용했으며 Ch.3~4의 작은 twin-engine 장치와 합치지 않았다.

| Ch.2 장치의 치수/조건 | 원문 근거 |
| --- | --- |
| Chamber ID3.07 in(77.978 mm), L6.9 in(175.26 mm) | §2.2 printed pp.64–65 |
| Transition L2 in(50.8 mm), 작은쪽ID1.38 in(35.052 mm) | 같은 절 |
| Tail 첫 관 ID1.38 in·L18.5 in, telescoping 관 ID1.61 in(40.894 mm), 출구 flare ID2.25 in·L1 in | 같은 절; 균일한 한 가지 tail ID가 아님 |
| Intake ID1.05 in(26.67 mm); baseline L6 in(152.4 mm) | §2.2 pp.66,68 |
| Baseline tail L30 in(762 mm); 다른 case27/24 in, inlet4/2 in | Table2-1 printed p.68 |
| Propane plenum6 psig(본문41.4 kPa gauge), 8개×Ø0.075 in(1.905 mm)×L0.2 in(5.08 mm), 축에45° | §2.2 printed p.66 |
| Baseline measured frequency160 Hz, period6.25 ms | Table2-2 printed p.77 |

Chamber pressure는 Kistler211B5, coupler5134B와9 in water-cooled 측정관을 사용하고 chamber-inlet interface에서3 in 후방의 벽에 접속한다. Exhaust pressure는 별도5 in 길이90° 측정관으로 측정했다(pp.66–67). Figure2-7(p.77)은 약500 cycles의 single-cycle averaged chamber waveform이며 Figures2-11/2-12(pp.85–86)는 exhaust 및 inlet/chamber/exhaust 파형이다. 실제 수치 시계열이나 분사구 바로 아래 위치의 파형을 확보한 것은 아니다. 그림의 y축 눈금을 peak 값으로 옮기지 않았다. OCR에 측정관 조건이 “l/λ < 8”로 나타나므로 이를 신뢰할 수 있는 무차원 기준으로 재사용하지 않는다.

가스온도는24 in 길이 exposed-junction K-type probe를 축방향으로 이동하고 각 지점에서 약1분 안정화해 기록했다. 모든 측정은 시동5분 이후 frequency가 안정된 뒤 시행했다(pp.67–68). 이는 피팅 금속/씰 온도도,600 s 연속 운전의 검증도 아니다. §2.2에서 이 장치의 측정 연료 질량유량이나 유량 불확실성은 확인하지 못했다. 6 psig만으로 질량유량을 구할 수 없다.

이 논문의 acoustic 모델은 측정 가스온도 분포를 입력했다. 끝 보정은 일반적0.3d 대신 inlet0.65d/exhaust0.5d를 적용해 실험 주파수와<6% 차이를 얻었다(§2.3.2 pp.73–74, Table2-2 p.77). 이는 주파수 비교이며 연료유량·절대 압력진폭·추력·열 상태를 예측 검증한 수치가 아니다.

C7과 P2 baseline의 치수 차이는 다음과 같다. 정밀하게 보이는 소수는 inch→mm의 정확한 환산일 뿐 원래 부품의 제작공차를 뜻하지 않는다.

| 값 | C7 | P2 baseline | C7/P2 |
| --- | ---: | ---: | ---: |
| Chamber ID, mm | 112 | 77.978 | 1.436 |
| Chamber L, mm | 300 | 175.26 | 1.712 |
| Tail 첫 관 ID, mm | 59 | 35.052 | 1.683 |
| Tail telescoping 관 ID, mm | 59 | 40.894 | 1.443 |
| Tail 직관L vs 논문 Table2-1 tailL, mm | 1275 | 762 | 1.673 |
| Intake ID, mm | 39 | 26.67 | 1.462 |
| Intake 직관L vs 논문 Table2-1 inletL, mm | 180 | 152.4 | 1.181 |
| Intake/tail 면적비 | 0.43694 | 첫관0.57892 / extension0.42533 | 단일 비율 아님 |

C7은 별도로 CLR90 mm, ID59 mm의180° return bend가 있으며 중심선 길이만 약282.743 mm이다. 논문 장치에는 해당 U-return이 없다. C7의 표상 직관 길이는 transitions와 bend 길이를 제외하므로 total acoustic length를 같은 것으로 간주하지 않는다. Chamber 원통 체적비는 약3.531이지만 유량을 이 값으로 곱하지 않았다. 각 선형치수 비가1.181~1.712로 다르므로 균일 축척 장치도 아니다. 상세 산술은 [dimension_comparison.json](dimension_comparison.json)에 보존했다.

P3. Antonio Amezcua Sánchez, *Design, construction and testing of a Pulsejet engine*, Universidade da Beira Interior, October2022. [UPV에 공개된 원문 사본](https://riunet.upv.es/server/api/core/bitstreams/2fa43ef2-cf2f-4f1f-b8dd-235fdd7769a9/content), [저장 추출문](extracted/upv_EXTRACTED.md), [원응답](raw/parallel_upv.json).

- §§4.1–4.2(pp.33–36): Chinese-type, straight exhaust에 굽은 side inlet을 갖는 엔진이다. Intake OD38.5 mm, end-disc105 mm, exhaust의 표기직경50 mm·L490 mm, 최소2 mm의304 stainless sheet를 명시한다. Exhaust50 mm를 확정 ID로 읽을 수 없고 chamber/inlet 길이와 bend CLR은 추출문에서 회수되지 않았다. Figure4-1의 도면을 실제 제작 치수로 디지타이징하지 않았다. 본문은 용접·자재로 초기 도면과 실물이 달라졌다고 설명한다.
- §4.4.2, p.38: open copper tube ID4 mm, intake 안쪽60 mm 삽입. 약9 bar는 상온 cylinder의 설명이며 운전 regulator outlet 압력의 측정값이 아니다. 탱크질량 계측 장치는 §5.1.3, p.45에 설명되어 있다.
- §5.3.1 Table5-2, printed p.48: 탱크14→13.87 kg,200 s, 평균0.65 g/s를 제시한다. Scale/시간/flow에 대한 수치 불확실성 예산은 없다. 다른 추력그래프의 평균2.1 N과 같은 시간창으로 확정되지 않으므로 둘을 묶어 한 운전점 TSFC로 계산하지 않는다. Table5-3은 추출문에서 열이 이어져 있어 재배열한 수치표를 만들지 않았다.
- §5.3.2, p.48: S-type thermocouple의 측정이 실패했다고 명시한다. 대체 thermometer로 intake 약300°C, exhaust 약400°C가 나타났고 chamber는 계기의 상한550°C를 넘었다. 측정 위치·방식·방사율·교정/불확실성이 없어 접속부 금속온도의 정량 경계로 인정할 수 없다. 같은 문단의1100~1400°C는 문헌/기대 범위이며 실측 peak가 아니다. 200 s 유량 예시를600 s 연속 운전 검증으로 해석하지 않는다.

P4. Adrian Marek Trzeciak and Marian Gieras, *Temperature estimating method for exhaust gases in valveless pulsejet engine*, Combustion Engines182(3),2020,pp.3–9, DOI10.19206/CE-2020-301. [원문 URL](https://www.combustion-engines.eu/pdf-124448-55208?filename=Temperature%20estimating.pdf), [저장 추출문](extracted/temp_EXTRACTED.md), [원응답](raw/parallel_temp.json).

§2(pp.3–4)는 propane gas와rotameter의4% accuracy, 탱크질량 cross-check를 설명한다. 4%가 reading 또는 full scale 기준인지 본문에서 특정하지 않아±0.18 g/s로 바꾸지 않았다. §3.3(pp.7–9)의 예시는 ambient20°C, fuel4.5 g/s, frequency112 Hz이다. 이 장치의 정확한 내부치수·분사기·공급압 수치가 추출문에 없어 C7과 형상 동일성을 확인할 수 없다.

0.5 mm Inconel-sheathed K-type thermocouple의 time constant는 약8 ms, step 평형은 약50 ms여서 약9 ms인 엔진주기를 직접 따라가기 어렵다(pp.5–7). 기록파형의 진폭·위상이 실제 가스온도와 다르다. 약625°C peak는 sensor-response 반복역산으로 얻은 가스온도 근사이며, 실제 금속 또는 실링 요소 온도가 아니다. 약474°C도 기록/모사 센서파형의 평균 부근이다. 모델은75% outflow/25% inflow와20°C 흡입 공기 등을 가정한다. Authors는§4(p.9)에서 방법을rough, 결과를preliminary라고 제한한다. 센서 class1의±1.5°C/±0.4% 표기는 이 역산 결과 전체의 오차한계가 아니다.

문헌에서 C7로 전이하는 데 남는 한계는 다음과 같다.

| 항목 | 단순 축척/문헌 대입이 성립하지 않는 이유 |
| --- | --- |
| Reynolds | Re=ρUD/μ. C7의 실제 속도·온도·밀도·점도 없이는 원장치와 일치함을 보일 수 없다. 같은 프로판도 같은Re를 보장하지 않는다. |
| Mach/압력파 | U/c와 비선형 파동진폭·역류·충격/초킹 여부는 길이비만으로 유지되지 않는다. 공급압과 chamber pressure는 서로 다른 위치의 값이다. |
| 연소 | 체류·혼합·화학반응 시간의 비, 당량비, 분사 위치·개수·제트운동량, 잔류가스와 벽손실이 달라진다. 연료 조성도 완전히 같다고 입증되지 않는다. |
| 음향과 끝 보정 | Source의 flare, telescoping step, port radiation, 실측 온도와 끝 보정이C7의U-bend 손실·위상·방사조건을 대신하지 않는다. |
| 열전달 | Gas temperature와 wall/fitting/seal temperature는 다르다. 두께·재질·전도길이·복사 view factor·배관 유량·지지구조·운전시간이 추가로 필요하다. |
| 불확실성 | 문헌의 국소 계측기 정확도나 주파수 모델오차를C7 전체 성능/열간 정격의 불확실성으로 전용할 수 없다. |

접근 실패·제외 후보도 보존했다. Lockwood의1964 TRECOM TR-64-20/Hiller ARD-307(AD0604028)은검색 색인에서 보고서명·초록을 확인했지만 [DTIC 원문 페이지](https://apps.dtic.mil/sti/citations/AD0604028) fetch는“Under Maintenance”만 반환했다([응답](raw/parallel_lockwood_access.json)). 따라서2차 blog의500 lbf나 축척식을 원본 실험값으로 재인용하지 않았다. Mirror 검색도 원본을 확보하지 못했다. IJERA2013 후보는 검색문에서160 cm/8 cm 및3 g/s/3 mg/s가 섞여 있어 C7 정량 입력으로 채택하지 않았다. IJSDR2019 U형 후보 역시 치수·단위 불일치 및 이론 cycle pressure가 보여 검증 입력에서 제외했다. NCSU2006은25 cm valveless와50 cm valved 결과가 함께 있어valved 압력을C7에 혼입하지 않았다.

범위는 Tavily 3회 시도(일/월 한도 오류), Parallel 6회 검색·8회 fetch, 선택한 4개 full-text 추출문이다. Lockwood 원전/미러, 프로판 실험유량·압력·열, C7 수치형상 112/59/1275 및 112/300/39, injector/fitting metal temperature 검색을 포함한다. [sources.json](sources.json)과 raw 폴더에 검색어·응답을 보존했다. 이 범위에서 같은 C7 실험과 접속부 온도를 찾지 못했다는 뜻이며, 공개되지 않은 자료를 포함해 어디에도 없다는 증명은 아니다.

도구에는 model 또는 client_model 인수를 요청하지 않았다. 사용 서비스의 내부 모델명은 확인하지 않았으며 추정해 보고하지 않는다. 지원된 커넥터로만 접근했고 네트워크 우회나 외부 연락·유료 가입·설치를 하지 않았다.

이번 문헌으로 확정할 수 있는 것은 자료의 출처·해당 장치의 특정 관찰값·계측 방법 및 전이 한계다. C7의 미정을 닫으려면 같은 실제 형상/분사계의 질량감소 또는 교정유량계 기록, 분사구 근처의 시간동기 압력기록, 피팅 금속/씰 위치의 온도기록 또는 이에 대해 검증된 다중물리 모델이 필요하다. 문헌값을 넣은 모델만으로 이 세 가지 실제값을 확보했다고 선언할 수 없다.

