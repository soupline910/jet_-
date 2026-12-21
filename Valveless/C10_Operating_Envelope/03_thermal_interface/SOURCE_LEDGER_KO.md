# C10 열 인터페이스 출처 원장

해시는 보존 커넥터 응답 및 추출 텍스트를 식별한다. 원본 제조사 PDF/HTML의 바이트를 내려받은 것 또는 출판 인증으로 표현하지 않는다. 이번 복구 세션은 보존된 자료만 사용했다. 상세 기계판 원장은 source_ledger.json이며 모든 evidence 파일 해시를 포함한다.

| ID | 자료·절 | 확인 범위 | 적용 한계 |
|---|---|---|---|
| C-T01 | [Outokumpu Therma range datasheet](https://www.outokumpu.com/-/media/files/products/therma/outokumpu_therma_range_datasheet.pdf?revision=93200d98-2917-43cb-928f-031c3b4a53e1&modified=20221122121854)<br>Table14 physical properties; Table1/oxidation discussion | Table14 310S: rho20C=7.8kg/dm3, cp20C=472J/(kgK), k20/500/800C=15/19/24W/(mK)<br>1050C는 공기 중 지침. 산화·취화·크리프·환경·하중 조건을 전체 조립체 보증으로 바꾸지 않음 | rho/cp의 전 온도 일정값과 800C 위 k수치고정은 검증된 온도의존 물성이 아니다. |
| C-T02 | [GOK M50 family manual, C9 full preserved response](https://www.gok.de/media/9b/71/1e/1714740522/0157350_DRG_DE.pdf?ts=1777339637)<br>TECHNICAL DATA; Article01 57350b issue08.2015 | Ambient temperature -20C to +50C | 정확한0154216 납품 리비전·라벨 적용은 미확인. 냉간 블록 금속온도와 주위온도는 다른 물리량.<br>본 C10 gok_exact_fetch는 같은 URL의 불완전 회수 텍스트로 온도행이 누락되므로 C9 full 응답을 별도 보존했다. |
| C-T03 | [GOK Mitteldruck-Schlauchleitung PS10bar multilingual instructions](https://www.gok.de/media/6c/dc/e1/1779113652/0440050_schl10_DE_EN_FR_ES_NL_IT_DA_NO_SV_FI_RU_HR_SL_SK_PL_HU.pdf?ts=1779113652)<br>TECHNICAL DATA/TECHNISCHE DATEN; INSTALLATION; labels | 고무 TS -30C..+70C, 플라스틱 TS -20C..+70C. 프로판/부탄은 규제된 기상 적용이며 액상용이 아니다. | 0450200 정확 납품품의 식별/표시/씰/접속 적용을 연결하기 전 완성품 승인 아님. 호스는 thermal 계산 도메인 밖. |
| C-T04 | [Bürkert Type6027 datasheet and article322103](https://www.burkert.com/en/Media/plm/DTS/DS/ds6027-standard-eu-en.pdf)<br>General technical data/Environment and installation;322103 Technical attributes | 322103 24V DC, FKM, G3/8, 매질0..125C; family 표 주위최대+55C(별도coil/기동주기 조건 참조) | 매질125C를 주위55C나 외부 금속/씰 정격으로 바꾸지 않음. 실물coil/씰/가스적합성/설치 적용 확인 필요. |
| C-T05 | [O’Keefe B-28-SS/B-39-SS/B-55-SS individual catalog pages (C9)](https://catalog.okeefecontrols.com/item/precision-metal-orifices-npt-connections/precision-metal-orifices-npt-hex-nipple/b-28-ss)<br>Body material;Maximum Operating Pressure;ConnectionA/B | 303SS,4000psig,1/8in NPT수나사 양단 | B28/B39/B55 열간 온도구간·온도별 압력감경·열반복 수명은 회수자료에 없음. 4000psig를 온도승인으로 쓰지 않음.<br>별도 구형 Superseded catalog의 다른 insert 제품300F를 B계열에 전용하지 않음. |
| C-T06 | [Swagelok SS-2MG4 product page](https://products.swagelok.com/en/c/straight-pattern-medium-flow/p/SS-2MG4)<br>SS-2MG4 Specifications | 316SS body,양단1/8inFNPT,Cv최대0.03,제품페이지온도-23..204C | 프로판 적용·실제 설치·씰/압력감경·한국도착가격 미확정. 범용다른catalog의232C/고온packing 표를 이 SKU에 더하지 않음. 계량 조절밸브이며 교정된 B bore의 대체검증도 아님. |
| C-T07 | [NIST Richmond emittance study (context only)](https://nvlpubs.nist.gov/nistpubs/jres/66C/jresv66Cn3p261_A1b.pdf)<br>Abstract/search highlights;321/430/Inconel surface-state comparison | 본 연구의ε0.8/0.2는 설계 민감도 가정이다. | 이 검색자료는 실제310S 랜스의 방사율 측정 근거가 아니다. |
| C-T08 | [GOK older Russian M50-family search excerpt; differing TS](https://www.gok.de/media/be/fb/c6/1756518132/0157855_DRGM50_RU.pdf?ts=1778462793)<br>OTHER TECHNICAL DATA;issue02.2016 excerpt | 검색 회수문에는 TS -20..+60C가 있다. | C-T02의 ambient -20..+50C와 서로 다른 라벨/문서다. 정확 납품 범위 미확정이므로 상한60C로 선정/완화하지 않음. |

## 보존 응답 SHA256

- C-T01: `evidence/raw/thermal_datasheet_fetch.json` — `94e9f91f59eb87d97649a15ff910483b618b6921fb5b30ac68c885d6aecbe5cc`
- C-T02: `evidence/inherited/C9_gok_manual_full.json` — `09d25758a1a560868d9737074141d404e19452b70ec283a7e3c708b77953243c`
- C-T03: `evidence/raw/gok_current_hose_manual_full_fetch.json` — `f4efff65b534364a24ea706311b9fbe6b3253c778e0a446208581efeebefeae6`
- C-T04: `evidence/raw/burkert_exact_fetch.json` — `97e4f2ed56f500e9ed3a5641db35140b98bc31d5afaa1412261f5d96de2127a0`
- C-T05: `evidence/inherited/C9_okeefe_typeb_per_bore.json` — `9ea055f0982c318cc9cb6a7cb92d955a2538211e2b9550284363948a4bf6207c`
- C-T06: `evidence/raw/swagelok_alternative_metering_fetch.json` — `d9a326e972abccb1fc7007b66de1d24b344386c0ebac61ff4de97ebaff448f2c`
- C-T07: `evidence/raw/emissivity_search.json` — `5d85d13233b0277fba2b9906e03ce7ab11fad6e0f4ccfdaaf260bce2d4529078`
- C-T08: `evidence/raw/rating_search.json` — `f0a090bf0f47caff15ce8ea69e4ca25f69726520e4dc9cea5b98eea78e7f608c`

냉간 계량 금속50°C 선별은 가정된 설계 목표이며 C-T02의 주위온도50°C를 만족한다는 판정이 아니다. 최종 납품품의 온도 대상(매질/주위/금속/씰), 온도별 압력감경, gas적합성, 연결 부품까지 추적하기 전 실제 열간 조립체는 **UNQUALIFIED**이다.
