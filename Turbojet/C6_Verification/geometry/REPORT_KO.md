# Turbojet C6 형상·경계·구조 입력 감사

기준 commit `4074f119b0a5ab248ac49bd7eab3a0234c9f9a41`의 원본을 보존했다. 공통 입력 SHA256은 `4efaf0a9392704611e7d11cc54700beeff8bbe1e4c341bf5e0fe0059f56ce2da`이며, 후보 6개 BLEND/GLB와 원본 표시용 모델1개를 새 Blender 프로세스에서 열었다. 후보의 **전체 184/184 부품 삼각형 대응**을 별도 GLB 파서로 확인했다. 이 수치는 형상 표현 대응이며 CFD/FE/제작·운전 적합성 PASS가 아니다.

## 실제 수행 및 상태

| 분기 | execution | numerical | model_applicability | experimental_validation |
|---|---|---|---|---|
| 저장본 fresh reopen·원본 해시 보존 | COMPLETED | PASS | APPLICABLE | NOT_APPLICABLE |
| 후보 BLEND–GLB 전체 삼각형/축/단위 대응 | COMPLETED | PASS | APPLICABLE | NOT_APPLICABLE |
| 좌표 위상/표면 건강 지표 | COMPLETED | INSUFFICIENT | CONDITIONAL | NOT_AVAILABLE |
| 고체 겹침·기체/금속 partition의 제한된 감사 | COMPLETED | INSUFFICIENT | CONDITIONAL | NOT_AVAILABLE |
| 실제3D CFD 체적 격자/품질 | TOOL_BLOCKED | NOT_ASSESSED | UNDETERMINED | NOT_AVAILABLE |
| 실제 하드웨어 FE/열응력/수명 | MISSING_INPUT | NOT_ASSESSED | UNDETERMINED | NOT_AVAILABLE |

## 모델별 새 검산

체적은 부품별 signed volume의 합이다. 부품 간 겹침을 제거한 union volume이나 실측 질량으로 부르지 않는다. deg/nonman은 exact-coordinate incidence이며 split-normal 정점은 계산 중 좌표 식별에만 사용하고 원본을 수정하지 않았다.

| 모델 identity | 부품/삼각형 | 완전 대응 부품 | signed volume m³ | 표면적 m² | deg/nonman |
|---|---:|---:|---:|---:|---:|
| `turbojet::minimal_change::static::physical` | 43 / 83664 | 43/43 | 0.00290553728 | 1.91275689 | 402 / 353 |
| `turbojet::minimal_change::static::cutaway` | 38 / 42760 | 38/38 | 0.00145276864 | 0.981195243 | 22 / 19 |
| `turbojet::minimal_change::static::fluid` | 2 / 58820 | 2/2 | 0.00381663969 | 0.533601765 | 2145 / 1288 |
| `turbojet::performance_candidate::static::physical` | 54 / 102208 | 54/54 | 0.00378043075 | 2.44546901 | 56 / 49 |
| `turbojet::performance_candidate::static::cutaway` | 46 / 52876 | 46/46 | 0.00189021538 | 1.24972286 | 20 / 16 |
| `turbojet::performance_candidate::static::fluid` | 1 / 66844 | 1/1 | 0.0105162968 | 0.764795563 | 2293 / 1514 |
| `turbojet::legacy_saved_display` | 61 / 28564 | 60/61 | 0.00147170607 | 0.923784195 | 19 / 17 |

위상에는 bbox·면적/체적·연결 성분·edge incidence·degenerate/duplicate faces와 면적 벡터를 계산했다. signed volume 양수/닫힌 manifold만으로 outward normals·실제 고체·유로 적합성을 승인하지 않았다. global minimum gap, complete overlap volume, every wall-normal orientation 및 trapped pocket/leak의 완전 검증은 NOT_ASSESSED다.

## 축·단위·membership·오차

현재 후보의 수치 좌표는m, scene scale=1이다. 원본 개념/C3 파일은mm좌표를 명시적으로0.001배 하며 scene display length를 추가로 곱하지 않는다. glTF world node matrix/TRS를 먼저 적용한 뒤 `[x,-z,y]`로 Blender frame에 돌린다. 가시성은 원래 flags를 기록한 뒤 메모리에서 켜고, 역할은 scene/object metadata·manifest·생성 코드로 확인했다. negative determinant·modifier·instance·collection도 fresh JSON에 남겼다.

사전 export 좌표/bbox 공차0.1µm, 면적·체적 상대1e−5를 적용한다.0.152mm reed 보존 오차는1.52µm,0.3mm 명목간극은3µm다. 전체 oriented triangle bijection이 성립할 때 최대 대응 corner 거리로 양방향 전체 surface distance를 보수적으로 bound한다.1nm 해시 bin 경계가 다르면 사전0.1µm 범위의 좌표 mapping 후 **모든 oriented triangle multiset**을 대조하며 자유 정렬/스케일 맞춤/기준 완화를 하지 않았다. 해석 cube 검증은 `Turbojet/C6_Verification/geometry/math_verification/results.json`에 있다. [qoi_contracts.json](qoi_contracts.json)에 단위·분자/분모·무효 조건·threshold를 남겼다.

원본 표시 모델에는 내보내기에서 명시적으로 제외한 common comparison frame4개가 fresh source에 추가로 있다. 원본의 cutaway/지원 프레임·상징 카세트를 full physical/fluid로 완성하지 않았고 `baseline_proxy`는 별도 수치 대체물이다. GLB 표현이 일치해도 원본의 물리적 폐합이나 CAD–실물 일치를 뜻하지 않는다.

## 경계 및 모델 대응

[boundary_model_correspondence.json](boundary_model_correspondence.json)에 실제 face index/hash·면적·centroid·법선 벡터·region·역할·BC 누락을 남겼다. 입출구 계산 cap은 금속벽이 아니다. 제한된 partition 감사는 완료했지만 전체 gas–metal partition proof는 성립하지 않았다. 실제 격자 분기의 TOOL_BLOCKED는 생산용 형상→격자 경로·face assignment·native mesh/deck 검증의 준비 미완료를 뜻하며, 자원 admission 거절이나7200초/메모리 상한 소진을 뜻하지 않는다. [mesh_readiness.json](mesh_readiness.json)의 prerequisite_verification_missing이 해소되기 전 실제3D solver/refinement/GCI로 승격하지 않는다.

두 후보의 fresh 저장 BLEND와 독립 GLB에서 모두 퇴화 삼각형/좌표 nonmanifold 지표가 재현됐다. fluid core의 degenerate faces는 최소안2145/성능안2293, exact-coordinate nonmanifold edges는1288/1514다. 최소안 물리 내측 return wall에도336 degenerate faces가 있다. 이는 내보내기만의 오차가 아니다. 원본을 자동 healing/union하거나 feature를 지우지 않았다.

최소안 유체의 source triangle7321/48071은x≈0.402m 후단에서 proper crossing으로 분류됐고 교차 segment는1.962690mm다. 성능안 유체의 분류된 최대 교차는0.128446µm다. 블레이드에 나타난1–5nm 규모 교차는 수치 정밀도 수준과 분리해 기록했다. 최초100 pair 제한을 별도 fresh2-file readback으로 제거해 유체의154/145개 후보를 **모두** 분류했다. 최소안은9 proper/144 edge 또는 정밀도 미분류/1 shared-vertex 미분류, 성능안은4/139/2다. 단순 접촉·정밀도 미분류를0교차/PASS로 처리하지 않는다. 과거100pair 결과도 보존했다. 상세는 [intersection_classification.json](intersection_classification.json)이다.

후면 평면 간극은 [feature_gap_checks.json](feature_gap_checks.json)의 두 후보 모두 명목0.3mm를3µm 보존 공차 안에서 재현했다. 이는 전체 rotor–stator 최소간극·열간 여유가 아니다. shaft/bearing/seal/runout/온도/제작공차는 누락됐다. R12mm 경계는 계산 포트이며 실제 씰이 아니다. 최소안 hot shaft cavity는 별도 영역이고, full core CFD는 회전 passage·실제터빈/NGV를 포함하지 않는다.

기존 S2→S3 CFD는 meridional wall-envelope 부분 모델이며 뒤 공동·관통 홀·연소기·shaft hot cavity와 일치하지 않는다. 기존9건 negative-T 실패와 새 형상 진단은 별도 원인/범위로 유지한다.

## 재료·지지·하중·열

[material_support_load_ledger.json](structure/material_support_load_ledger.json)에 material/지지/contact/weld/stress-free/reference/압력 gauge를 분리했다. 실제 FE는 **MISSING_INPUT**이며 원본에 없는 fillet·재료·하중·지지를 보충하지 않았다. 양면 ambient를 빼지 않고 절대압을 한쪽 구조 하중으로 적용하지 않는다. gas T를 metal T에 대입하지 않는다. tangent α(T)와 문헌 평균/secant α의 정의를 혼용하지 않는다.

문헌 room-temperature/400°C 상수는 허용응력·고온 피로/creep/용접수명의 증거가 아니다. 저차 선형 응력/팽창 장부와 실제 곡관·회전체·비선형 reed FE는 별개다. 원시 유동→실제 FE 힘·모멘트·일의 보존 mapping, sharp corner의 미정 반경/구조응력, shell thickness/offset/contact/Jacobian/분리부품 native readback은 남아 있다.

별도 synthetic C3D8 열전도/자유열팽창 coupon은 CalculiX2.20에서 n4/8/16의6건을 실행하고 독립 .dat parser로 PASS를 확인했다. 게이트에는 출력의 반올림 한계도 포함하며 작은 산술 차이를 solver 정확도라고 부르지 않는다. 최초 library loader 실패와 NSET16개 제한의 parser 실패, 동일 물리/연결의 syntax 수정 이력은 보존했다. 이는 실제 엔진 재료·하중·수명 입력 누락을 해결하지 않는다. `Turbojet/C6_Verification/geometry/structure/REPORT_KO.md`와 `coupon_attempts/syntax_nset_wrap/independent_coupon_results.json`을 참조한다.

## 실제 단면 및 부분 region 검사

[actual_section_checks.json](actual_section_checks.json)은 triangle–plane crossing의 oriented contour 면적과 trace closure를 계산한다. 펄스제트의 원형부는 analytic circle보다 약0.04015% 작은 faceted section이며, Valved6port는0.00172799976182m²다. Turbojet의 두 내부 단면 trace에는 endpoint-degree 문제15/19개가 있어 면적을 진단값으로만 둔다.

기체/금속 전체 partition과 모든 고체 겹침의 미검증은 제공된 형상이 없다는 뜻이 아니다. 이 campaign에서 수행하지 않은 검증 작업이며 input 누락과 구분한다. 부분 normal-offset sampling 결과가 있으면 `region_sampling/*/results.json` 및 compressed raw에 연결한다. 모든 physical part를 조회하더라도 유한 centroid/offset 표본으로 subface sliver·접선 접촉·전체 trapped pocket/leak·최소간극의 PASS를 주지 않는다.

## 재현 및 근거

```bash
python Turbojet/C6_Verification/geometry/prepare_geometry_audit.py
# 아래 Blender/native 작업은 총괄 queue/resource admission 뒤에만 새 output 경로에서 실행한다.
python Turbojet/C6_Verification/geometry/run_fresh_blender.py --include-legacy --bvh-audit --deadline-s 1800
python Turbojet/C6_Verification/geometry/verify_geometry_math.py
python Turbojet/C6_Verification/geometry/analyze_geometry.py
python Turbojet/C6_Verification/geometry/classify_bvh_candidates.py
python Turbojet/C6_Verification/geometry/feature_gap_checks.py
python Turbojet/C6_Verification/geometry/section_checks.py
python Turbojet/C6_Verification/geometry/check_region_sampling_raw.py
python Turbojet/C6_Verification/geometry/build_geometry_reports.py
```

27fresh Blender job의 실제 admission/log/peak는 `Shared/C6_Verification/resource_pilot/jobs/C6_GEOMETRY_FRESH.json` 및 log를 사용한다. 같은 evidence 디렉터리를 덮어쓰지 않으며 필요하면 별도 run suffix를 쓴다. [source_ledger.json](source_ledger.json), [model_inventory.json](model_inventory.json), [predeclared_gates.json](predeclared_gates.json), [geometry_summary.json](geometry_summary.json)에 입력·기하·코드·원시 binary field 연결이 있다. 이 담당자가 쓴 새 파서를 기존 producer와 별도 구현했다고 기록하며 독립 에이전트 검토로 부르지 않는다.
