# 무밸브식 펄스제트: U형 관·용접·지지의 구조 스크리닝

**밸브는 위상상 없으며 추가하지 않았다.** 이 검토는 원본 U형 경로를 완전한 관으로 바꾸는 조건부 CAD 후보의 압력 응력·열팽창·지지 구속을 계산한 것이다. 수치 평형 검사는 통과했으나 열간 용접 피로·U굽힘·지지 설계 승인은 **INSUFFICIENT**이다. 추력·자려 작동·운전 시간 또는 예산 적합성 결과는 포함하지 않는다.

## 재현과 출처

[입력](inputs/structure_model.json)에 재료 값, 원본 관 치수, 부하 시나리오와 계산 전 게이트를 기록했다. 형상은 공통 `geometry.variants`의 최소변경 후보와 반경·길이를 대조하며 길이 대안도 공통 입력에서 직접 읽는다. [코드](code/structure_screen.py), [전체 결과](results/summary.json), [실행 로그](results/run.log), [매니페스트](results/input_manifest.json), [원문 장부](sources/source_ledger.json)를 제공한다.

- 공통 입력 SHA256: `abb802ff587a17f38d548d365171625064bcc04f59b475b85d60a0306cccaafa`
- 구조 코드 SHA256: `5920eeedf42047fe9f013cffa5f202a337be06d7ee945bceec9f06fb36567b26`
- 입력·코드·자료 결합 SHA256: `c15ee761608f1e094d5c9bca73c07dd5522500854405eb0442e8c1737de32e64`

```bash
cd /workspace/rocket-planer
python Valveless/C5_Integrated_Pulsejet/04_valve_structure/code/structure_screen.py \
  --shared Valveless/C5_Integrated_Pulsejet/shared/parameters.json
```

304L/4307은 구매 재료의 확정 규격이 아니라 공개 공급사 자료의 수치 기준이다. Outokumpu Core Table7[S2]의20°C E200 GPa,ρ7900 kg/m³,k15 W/mK,cp500 J/kgK,20–100°C 평균α16e−6/K를 확인했고, 물성집 Table13[S3]의400°C E172 GPa 및20–400°C 평균α18e−6/K로 한정했다. S3의 발행처 URL 단독 재조회 원문에서 Table13의 EN1.4307 행 `7.9 200 172 16.0 18.0 15 20 500 0.73 N`과 온도 열을 [번호 붙인 발췌](results/source_confirmation/S3_table13_numbered_excerpt.txt)로 남겼다. F가 같은 발행처 URL을 독립 조회해 열 정렬을 확인했으며 [물성 위치·조건 게이트](results/source_confirmation/S3_source_confirmation.json)는 PASS이다. 이는 발행처 URL에서 가져온 텍스트이며 PDF 바이너리·쪽 이미지를 확보했다고 주장하지 않는다. 구매 로트 성적서·용접절차·열간 피로 허용치는 없다.400°C 이상으로 외삽하지 않았다.

## 압력·질량·굽힘의 계산 범위

챔버 OD120/ID112×300 mm, 흡입 OD45/ID39×180 mm, 배기관 OD65/ID59×1275 mm, U굽힘 중심 반경90 mm가 기준이다. U 중심선 호 길이는π×90=282.743 mm이다. 표시 두께를 강도 적합성으로 추정하지 않고 그대로 기록했다. 아래 질량은 해당 완전 직선/등가 호 관만의 질량으로 전이부·용접·부착물을 포함한 엔진 질량이 아니다.

가정한 압력 진폭100/1000/5000/30000 Pa는 선형 스크리닝 축이며 실제 연소 압력·최대 운전 압력·내압 시험값이 아니다. A의 초기100 Pa 수동 교란도 운전 압력을 정하지 않는다. 외압0, 내압p의 Lamé 해 `A=p ri²/(ro²−ri²)`, `B=p ri²ro²/(ro²−ri²)`, `σr=A−B/r²`, `σθ=A+B/r²`를 계산했다. 닫힌 끝을 가정한 별도 축응력은σz=A로 평형만 검사했다. 실제 양단 개방 유동의 축력 전체를 이 값으로 대체하지 않는다.

| 부위 | 벽 두께 mm | 해당 관 질량 kg | 가정30 kPa의 안쪽 원주 진폭 MPa | 얇은 관 근사 오차 |
|---|---:|---:|---:|---:|
| chamber | 4.0 | 3.45475 | 0.435517 | 3.563% |
| inlet | 3.0 | 0.56289 | 0.211071 | 7.614% |
| U_return_equivalent_straight_barrel | 3.0 | 1.30522 | 0.310726 | 5.061% |
| tail | 3.0 | 5.88573 | 0.310726 | 5.061% |

얇은 관 근사는 최대7.614%로 사전5% 기준을 넘었다. 따라서 정확한 Lamé 값을 사용한다. U굽힘에 기재한 값은 같은 단면의 **직선 관 응력 지표**일 뿐 굽힘 타원화·응력 집중을 풀지 않았다. 용접 노치·잔류응력·지지 굽힘·외압 좌굴·부식 감육·기체 압력 분포도 제외된다. 낮은 원주 응력만으로 용접 피로나 진동 안전성을 판정할 수 없다.

## 자유 열팽창과 지지 구속

`ΔL=αmean ΔT L`을 균일 금속20→100°C와20→400°C에서 계산했다. 이는 D가 계산하는 가정 가스/벽 온도와 별개의 입력 민감도이며 실제 관 온도장이 아니다.

| 공통 형상 대안 | 부위 | 길이 mm | 균일400°C 자유 팽창 mm |
|---|---|---:|---:|
| minimum_change | chamber | 300.0 | 2.0520 |
| minimum_change | inlet | 180.0 | 1.2312 |
| minimum_change | tail | 1275.0 | 8.7210 |
| acoustic_layout | chamber | 300.0 | 2.0520 |
| acoustic_layout | inlet | 300.0 | 2.0520 |
| acoustic_layout | tail | 1275.0 | 8.7210 |

두 후보의 챔버·배기관·U굽힘은 같고 acoustic_layout의 흡입 직관이180→300 mm로 늘어난다. 벽 두께와 압력 단면 응력에는 개선이 없고, 흡입 자유 열팽창만 증가한다. 굽힘 중심 반경도 자유로 팽창하지만 비균일한 두 다리 온도는 굽힘·지지 반력을 만들 수 있어 여기서 해결하지 않는다.

원본 프레임 위치를 참고한 기준 고정점 x308 mm, 슬라이딩 점x952 mm의 간격644 mm와 출구x1400 mm를 가정했다. 아래는 틈새·마찰·제작 여유가 없는 순수 기하 성장이다.

| 균일 금속 °C | 지지 두 점 사이 성장 mm | 고정점→출구 성장 mm | U 중심선 호 성장 mm |
|---:|---:|---:|---:|
| 100 | 0.82432 | 1.39776 | 0.36191 |
| 400 | 4.40496 | 7.46928 | 1.93396 |

기준 지지 하나와 외부 축방향 슬라이딩 새들을 검토하고, 내부 유로를 가로지르는 지지 부재는 사용하지 않는 조건이다. 표의7.469 mm를 완성 슬라이더 이동량으로 발행하지 않는다. 최대 온도·온도장·조립 공차·콜드/핫 기준·마찰·구속 방향과 여유를 추가해야 한다.

완전 구속의 선형 탄성 참고값 `σ=Eref αΔT`는100°C256 MPa,400°C1176.48 MPa이다. 100°C에는 별도 E100 자료가 없어 E20=200 GPa를 상수로 쓰고, 400°C에는 E400=172 GPa를 썼다. 소성·응력 이완·크리프를 무시한 구속 민감도이며 엄밀한 온도별 실제 응력 상한이나 허용치가 아니다. 지지 강성1e3/1e5/1e7 N/m와 관 축강성EA/L을 직렬로 두고 `F=ΔL/[L/(EA)+1/ksupport]`를 계산했다. [지지 강성 민감도](results/support_stiffness_sensitivity.csv)의 변형 적합성 잔차만 검사했고 실제 지지 강성 또는 피로 수명을 식별하지 않았다.

## 제조·접합·검사와 비용

| 공정 | 가능성·미해결 조건 |
|---|---|
| 직관·304L 원재료 | 기성관/판재 치수·로트 확인 후 선반 맞춤과 TIG 조립 검토; 실제 용접 규격·두께 공차·표면은 미확정 |
| U굽힘 OD65,중심R90 | R/D≈1.385; 보유 TIG·선반·판 절단만으로 성형 품질을 보증하지 않음. 만드렐 굽힘·기성 벤드 또는 세그먼트 제작은 외주 공정·견적·검사 대상 |
| 챔버 전이부·원주 용접 | 판 전개/롤링·맞춤 지그·TIG 절차·열입력·루트 품질·왜곡 관리 필요; 세그먼트 대안은 용접 수와 노치가 증가 |
| 지지 새들·프레임 | 외부 접촉·축방향 이동을 주고 기체 유로를 막지 않는 CAD가 조건; 반력·국부 접촉·마찰·체결·차량 하중 미검증 |
| 검사 | 용접 외관/치수/누설·필요 비파괴 검사, 냉간 압력/진동 및 반복 열사이클의 범위·합격치 미정 |
| 비용 | 소재, 굽힘/롤링 외주, TIG·선반, 지그·검사 모두 미견적; 과거50만원 목표와 연결하지 않음 |

S2는304L의 낮은 탄소량과 용접 적합성, 일반 용접 공정 및 용접 후 산화물 제거를 설명한다. 이를 이 U형 부품의 용접절차 승인이나 고온 피로 성적으로 바꾸지 않는다. 실제 온도별 강도·용접 S–N 데이터·열구배·시작/정지 횟수·기체 압력 파형·지지 진동이 없어 피로 안전율과 수명을 계산하지 않았다.

## 게이트

계산 전 선언한 Lamé 경계 절대1e−6 Pa, 닫힌 끝 축평형 상대1e−12, 열변형 적합성 상대1e−12, 얇은 관 근사5%를 적용했다. 해석식이므로 격자·시간 간격 수렴을 가장한 표를 만들지 않았다. 다른 단면/온도/지지 강성을 계산한 것은 민감도이지3차원 구조 해석이 아니다.

| 게이트 | 판정 | 의미/한계 |
|---|---|---|
| `valve_topology` | **PASS** | presence matches declared engine topology |
| `lame_radial_boundary` | **PASS** | 수치 오차는 summary.json 참조 |
| `closed_end_equilibrium` | **PASS** | 수치 오차는 summary.json 참조 |
| `thermal_bar_compatibility` | **PASS** | 수치 오차는 summary.json 참조 |
| `thin_wall_approximation` | **FAIL** | fails5% gate, therefore exact Lame values used |
| `hot_weld_fatigue` | **INSUFFICIENT** | INSUFFICIENT_no_weld_procedure_quality_temperature_history_stress_concentration_or_S_N_data |
| `support_release` | **INSUFFICIENT** | INSUFFICIENT_no_friction_clearance_stiffness_temperature_field_or_external_load_specification |
| `pressure_stability_and_bend` | **INSUFFICIENT** | external-pressure ovalization, local bend stress, weld residual stress and geometric imperfections absent |

수치 경계·평형 PASS와 실제 설계 승인 INSUFFICIENT를 구분한다. E의 완전 물리 본체 CAD·기체 연결성 검사는 `../06_geometry`, F의 독립 검사는 `../07_verification`에서 별도로 확인한다. 새 물리 본체는 프레임·완성 지지를 포함하지 않으므로 지지 무간섭 검증을 통과했다고 주장하지 않는다. 열간 실제 조립체의 접촉·지지·용접·굽힘 응력 해석과 시험이 남아 있다.

## 원문

[S2 Outokumpu Core range](https://www.outokumpu.com/en/products/product-ranges/-/media/files/products/core/outokumpu-core-range-datasheet.pdf), Physical propertiesTable7·Welding. [S3 Outokumpu Steel Grades, Properties and Global Standards](https://www.outokumpu.com/-/media/from-sharepoint/documents/product/outokumpu-steel-grades-properties-global-standards.pdf), Physical propertiesTable13 EN1.4307. 원문 추출을 `sources/outokumpu_fetch_raw.json`에 보존하고 URL·조건·해시를 기록했다. PDF 바이너리 또는 구매 성적서가 확보되었다고 주장하지 않는다.
