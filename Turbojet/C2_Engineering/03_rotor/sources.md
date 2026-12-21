# 회전체 C2 출처 감사

확인 기준일: **2026-10-21 Asia/Seoul**. 제조사 원문에서 읽은 값과 가정을 분리했다. 전체 원문·도면·유료 표준은 이 패키지에 재배포하지 않는다. 아래의 ‘읽음’은 웹 도구의 원문 추출을 읽었다는 뜻이며 실물 검사나 제조사 기술 승인을 뜻하지 않는다.

| ID | 원문 및 확인 위치 | 실제 확인값 / 사용할 수 있는 범위 |
|---|---|---|
| S00 | 로컬 `Turbojet/README.md`; `Shared/Blender/generate_concepts.py`의 turbojet 함수, `dimensions_audit.json`, `turbojet_flow_audit.json` | C1 압축기 Ø140mm·터빈 Ø120mm. 코드의 공통축 원통 x=80–485mm, 반경8mm. 베어링·지지 스팬은 지정하지 않았다. 개념 형상이며 제작·성능 검증 아님. |
| S01 | [NSK 7000CTYNSULP4 제품 원문](https://www.nsk.com/engineering/7000ctynsulp4-apn.html), Boundary Dimensions / Basic Load Ratings / Speeds / Preload,Rigidity | d/D/B=10/26/8mm; 접촉각15°; Cr6.70kN, C0r2.49kN; 그리스63,000min⁻¹, Oil(Oil-air)80,000min⁻¹. DB/DF 예압 EL/L/M/H=13/25/49/96N, 축강성13/17/23/31N/µm. 권장 그리스량0.12g/brg, 질량0.019kg. 이것들은 제품표 값이며 엔진의 선정 예압·윤활량으로 발행하지 않는다. 공개 HTML 표를 읽었고 회원용 PDF/CAD를 확보했다고 주장하지 않는다. |
| S02 | [SKF 7000 CD/HCP4A 제품 원문](https://www.skf.com/us/products/super-precision-bearings/angular-contact-ball-bearings/productid-7000%20CD%2FHCP4A?failover=true), Overview / Calculation data / Speed reduction factors | 15° 하이브리드, P4A, 개방형·윤활제 없음. universally matchable 아님, matched arrangement 아님. 치수 표시0.3937/1.0236/0.315in은 명목10/26/8mm와 대응. C980lbf≈4.359kN, C0 373lbf≈1.660kN(반올림된 원문 환산). 그리스90,000rpm, 오일에어140,000rpm. 70..D·2개 DB의 예압 A/B/C/D 감속계수0.81/0.75/0.65/0.40. 단품을 임의로 두 개 구입하면 맞춤 세트가 되는 것은 아님. |
| S03 | [SKF Super-precision bearings catalogue, 13383_2 EN](https://www.skf.com/binaries/pub12/Images/0901d19680495562-Super-precision-bearings-catalogue---13383_2-EN_tcm_12-129877.pdf), `Speeds → Attainable speeds`; `Lubrication → Oil-air` | 표의 attainable speed는 보증 한계가 아닌 지침값. 권장 축/하우징 치수·기하공차, P≤0.05C의 경하중, 방열, 적절한 윤활, 앵귤러 콘택트의 가벼운 스프링 예압 조건. oil bath 환산계수0.3–0.4, oil mist0.95가 별도로 제시되어 오일에어·오일배스·연료혼합유를 같은 조건으로 볼 수 없음. 세트의 각 베어링별 분사기 공급과 실제 윤활조건 시험 권고를 읽었다. 윤활유량의 추출 수식이 깨져 있어 수치 유량을 인용하지 않았다. |
| S04 | [SKF Selecting preload 원문](https://www.skf.com/us/products/rolling-bearings/principles-of-rolling-bearing-selection/bearing-selection-process/bearing-execution/selecting-internal-clearance-or-preload/selecting-preload), Considerations / Preloading with springs | 새로운 설계는 계산한 예압 범위를 실제 온도·탄성 조건에서 시험할 것을 권고. 스프링 예압에서는 외륜의 축방향 이동이 가능해야 함. 고강성 요구·축하중 방향 변화·미정 피크하중에는 이 방법이 적합하지 않다고 설명. 작은 전동기용 경험 예압식은 본 터보제트에 전용하지 않았다. |
| S05 | [Special Metals INCONEL alloy 718, SMC-045](https://www.specialmetals.com/documents/technical-bulletins/inconel/inconel-alloy-718.pdf), 물리 PDF p1 Table2 및 p2 Table5, Sep2007 | annealed 밀도0.296lb/in³≈8193kg/m³, annealed+aged0.297lb/in³. Table5의70°F→1200°F 평균 선팽창8.39×10⁻⁶/°F=15.102×10⁻⁶/K. 특정 시편 상태에 대한 대표값이며 specification 목적으로 쓰면 안 된다는 본문의 한계를 확인. 서두의 사용 온도범위 끝1300°F≈704.4°C를 C1 블레이드 허용온도로 전환하지 않는다. 열처리 방법은 본 패키지의 제작 지시로 인용하지 않았다. PDF 원문 텍스트를 읽었고 화면 스크린샷 도구는 이미지 표식만 반환하여 별도 시각 검증으로 세지 않았다. |
| S06 | [GTBA Schreckling FD-3 64](https://www.gtba.co.uk/engine_designs/schreckling.php), Specifications / Compressor / Turbine wheel / FD3 64 | 외경110mm·길이265mm·추력4–24N·최대75,000rpm·표시온도630°C·질량0.87kg. 탄소섬유 보강 합판 압축기와 후속 알루미늄형을 구분. 원형의 도면·보강·접착 사양 없이 C1 임펠러에 사용하지 않는다. 고온·과속의 변형/접촉 위험을 설명하는 역사적 제작 사례이며 일반 소재 허용응력 근거 아님. |
| S07 | [GTBA KJ66](https://www.gtba.co.uk/engine_designs/kj66.php), Specifications / Compressor / Turbine / Bearings / Plans | 외경110mm·길이240mm·75N·117,000rpm·표시온도570°C·0.93kg. KKK5326 2018/2019 압축기, 주조 Inconel713 터빈 사용. ISO608/C3/유리섬유 케이지가 적절한 급유·냉각을 포함한 이 설계에서120,000rpm이라는 설명. **베어링 제조사 품번·공인 속도 인증이 아니므로 일반608 정격으로 채택하지 않는다.** 도면은 더 이상 제공되지 않는다고 명시. |
| S08 | [NSK Oil-Air Lubrication for Super Precision Bearings](https://www.nsk.com/eu-en/products/data-sheets/grease-oil-air-lubrication/), Product Features / designations | 외륜 홈·공급구로 윤활량을 제어하는 설계 및 고정/자유측 용례. 표의70BER10HTE33SUELP3+Y3 예시는 S01 7000CTYNSULP4와 다른 품번이다. 이 공급구·씰이 S01에 있다고 주장하지 않는다. |
| S09 | [원일베어링 공개 상품 원문](https://bearingshop.co.kr/amp/product/detail.html?product_no=11040), 상품상세 정보 | 제목에7000CTYNSULP4 /7000A5TYNSULP4를 함께 표기하고22,280원 표시. **정확한 옵션·수량/세트 정의·부가세·배송·재고·정품 증명은 미확인.** 참고 표시가격이며 선택된 엔진 부품의 실견적이나 최저가가 아니다. |
| S10 | [베어링웍스 공개 상품 원문](https://bearingworks.co.kr/134/?idx=2882), 배송 | 배송 기본3,500원은 원문에서 확인. 검색 요약의27,830원은 원문 추출에서 확인되지 않아 가격으로 채택하지 않음. 다른 상점 S09의 배송비로 합산하지 않는다. |
| S11 | [ISO 21940-11:2016 공식 개요](https://www.iso.org/standard/54074.html), Abstract | 강체 거동 로터의 잔류불평형·보정면 수·면별 할당·오차를 다루고, 유연 거동은21940-12의 범위라고 명시. 유료 본문 전체를 읽거나 규격 적합성을 인증한 것은 아니다. |
| S12 | [Balance Technology Inc. ISO21940 balance tolerance calculator](https://balancetechnology.com/resources/iso-21940-balance-tolerance-calculator/), Step2 / Step3 / FAQs | Uper=9549·G·m/n(g·mm, m kg); G=e·ω, e mm. 비대칭/오버행 로터는 보정면에 무조건 절반 배분 불가. tolerance 계산의 회전수는 service speed이고 밸런싱 기계 측정속도와 다름. 제조사 설명을 읽었으며 G2.5를 C1 합격 등급으로 확정하지 않았다. |
| S13 | [Schaeffler Super precision bearings SP1, 2025-06](https://www.schaeffler.com/remotemedien/media/_shared_media/08_media_library/01_publications/schaeffler_2/catalogue_1/downloads_6/sp1_de_en.pdf), 인쇄p35 §1.3 및 p56 §1.8.2 | 속도표는 탄성 예압 단품·경하중·방열·정량 고속그리스 조건의 지침. 강한/강체 예압·베어링 조합은 감속 필요. 축/하우징 온도 차와 미끄럼 시트의 고착은 예압 증가·bracing의 원인이 됨. 타 제조사 예압 수치를 혼합하지 않았다. |

## 접근 실패와 제한

- Acumen 제조사 최신 변경 검색은 MCP 내부 오류로 반환되어 사실 자료를 얻지 못했다. 최근 제품 변경 유무를 확인했다고 주장하지 않는다.
- Firecrawl 후속 두 검색(SKF608 속도, 밸런스 공식)은402 credit 오류로 실행되지 않았다. 자동 PDF 스크랩을 추가 실행하지 않았다.
- Special Metals PDF 직접 URL의 Python urllib GET은 환경 프록시403으로 실패했다. 이후 연결된 웹 도구로 공개 PDF의 물리 p1–2 표 텍스트를 읽었다.
- SKF608 공개 제품 URL은 웹 도구에서 본문0줄이었다. 따라서 일반 SKF608의 속도값을 본 보고서에 새로 인용하지 않았다.
- SKF의 일부 지역 제품 페이지는 껍데기 텍스트만 반환했고, 위 S02의 미국 failover 페이지에서 제품표를 읽었다.
- 국내 CNC/연삭/열처리/재료 인증·고속 밸런싱 업체에 연락하거나 견적을 받지 않았다. 외주 가격을0원이나 임의 확정가로 처리하지 않았다.

검색으로 발견한 S05의 공급사 전재 자료·논문 요약은 원 제조사 S05를 읽은 뒤 별도 수치 근거로 쓰지 않았다. 회전 운동·균일 실원판·단순지지 빔 계산은 `calculate_rotor.py`에 식과 가정을 공개한 교과적 모델이며 실제 엔진 시험 자료가 아니다.
