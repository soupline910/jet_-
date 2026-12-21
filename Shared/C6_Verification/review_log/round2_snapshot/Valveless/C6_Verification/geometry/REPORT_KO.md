# Valveless C6 형상·경계·구조 입력 감사

기준 commit `4074f119b0a5ab248ac49bd7eab3a0234c9f9a41`의 원본을 보존했다. 공통 입력 SHA256은 `abb802ff587a17f38d548d365171625064bcc04f59b475b85d60a0306cccaafa`이며, 후보 6개 BLEND/GLB와 원본 표시용 모델1개를 새 Blender 프로세스에서 열었다. 후보의 **전체 10/10 부품 삼각형 대응**을 별도 GLB 파서로 확인했다. 이 수치는 형상 표현 대응이며 CFD/FE/제작·운전 적합성 PASS가 아니다.

## 실제 수행 및 상태

| 분기 | execution | numerical | model_applicability | experimental_validation |
|---|---|---|---|---|
| 저장본 fresh reopen·원본 해시 보존 | COMPLETED | PASS | APPLICABLE | NOT_APPLICABLE |
| 후보 BLEND–GLB 전체 삼각형/축/단위 대응 | COMPLETED | PASS | APPLICABLE | NOT_APPLICABLE |
| 좌표 위상/표면 건강 지표 | COMPLETED | PASS (표시한 범위) | CONDITIONAL | NOT_AVAILABLE |
| 고체 겹침·기체/금속 partition의 제한된 감사 | COMPLETED | INSUFFICIENT | CONDITIONAL | NOT_AVAILABLE |
| 실제3D CFD 체적 격자/품질 | TOOL_BLOCKED | NOT_ASSESSED | UNDETERMINED | NOT_AVAILABLE |
| 실제 하드웨어 FE/열응력/수명 | MISSING_INPUT | NOT_ASSESSED | UNDETERMINED | NOT_AVAILABLE |

## 모델별 새 검산

체적은 부품별 signed volume의 합이다. 부품 간 겹침을 제거한 union volume이나 실측 질량으로 부르지 않는다. deg/nonman은 exact-coordinate incidence이며 split-normal 정점은 계산 중 좌표 식별에만 사용하고 원본을 수정하지 않았다.

| 모델 identity | 부품/삼각형 | 완전 대응 부품 | signed volume m³ | 표면적 m² | deg/nonman |
|---|---:|---:|---:|---:|---:|
| `valveless::minimum_change::open::fluid` | 1 / 26966 | 1/1 | 0.00803066699 | 0.453253186 | 0 / 0 |
| `valveless::minimum_change::open::physical` | 2 / 53396 | 2/2 | 0.00152546558 | 0.943234754 | 0 / 0 |
| `valveless::minimum_change::open::cutaway` | 2 / 26768 | 2/2 | 0.000762528116 | 0.484963567 | 0 / 0 |
| `valveless::acoustic_layout::open::fluid` | 1 / 26966 | 1/1 | 0.00817396024 | 0.467954357 | 0 / 0 |
| `valveless::acoustic_layout::open::physical` | 2 / 53396 | 2/2 | 0.00157294737 | 0.974898815 | 0 / 0 |
| `valveless::acoustic_layout::open::cutaway` | 2 / 26768 | 2/2 | 0.000786269015 | 0.501515598 | 0 / 0 |
| `valveless::legacy_saved_display` | 15 / 16584 | 15/15 | 0.00202971679 | 1.23582409 | 0 / 0 |

위상에는 bbox·면적/체적·연결 성분·edge incidence·degenerate/duplicate faces와 면적 벡터를 계산했다. signed volume 양수/닫힌 manifold만으로 outward normals·실제 고체·유로 적합성을 승인하지 않았다. global minimum gap, complete overlap volume, every wall-normal orientation 및 trapped pocket/leak의 완전 검증은 NOT_ASSESSED다.

## 축·단위·membership·오차

현재 후보의 수치 좌표는m, scene scale=1이다. 원본 개념/C3 파일은mm좌표를 명시적으로0.001배 하며 scene display length를 추가로 곱하지 않는다. glTF world node matrix/TRS를 먼저 적용한 뒤 `[x,-z,y]`로 Blender frame에 돌린다. 가시성은 원래 flags를 기록한 뒤 메모리에서 켜고, 역할은 scene/object metadata·manifest·생성 코드로 확인했다. negative determinant·modifier·instance·collection도 fresh JSON에 남겼다.

사전 export 좌표/bbox 공차0.1µm, 면적·체적 상대1e−5를 적용한다.0.152mm reed 보존 오차는1.52µm,0.3mm 명목간극은3µm다. 전체 oriented triangle bijection이 성립할 때 최대 대응 corner 거리로 양방향 전체 surface distance를 보수적으로 bound한다.1nm 해시 bin 경계가 다르면 사전0.1µm 범위의 좌표 mapping 후 **모든 oriented triangle multiset**을 대조하며 자유 정렬/스케일 맞춤/기준 완화를 하지 않았다. 해석 cube 검증은 `Turbojet/C6_Verification/geometry/math_verification/results.json`에 있다. [qoi_contracts.json](qoi_contracts.json)에 단위·분자/분모·무효 조건·threshold를 남겼다.

원본 표시 모델에는 내보내기에서 명시적으로 제외한 common comparison frame4개가 fresh source에 추가로 있다. 원본의 cutaway/지원 프레임·상징 카세트를 full physical/fluid로 완성하지 않았고 `baseline_proxy`는 별도 수치 대체물이다. GLB 표현이 일치해도 원본의 물리적 폐합이나 CAD–실물 일치를 뜻하지 않는다.

## 경계 및 모델 대응

[boundary_model_correspondence.json](boundary_model_correspondence.json)에 실제 face index/hash·면적·centroid·법선 벡터·region·역할·BC 누락을 남겼다. 입출구 계산 cap은 금속벽이 아니다. 제한된 partition 감사는 완료했지만 전체 gas–metal partition proof는 성립하지 않았다. 실제 격자 분기의 TOOL_BLOCKED는 생산용 형상→격자 경로·face assignment·native mesh/deck 검증의 준비 미완료를 뜻하며, 자원 admission 거절이나7200초/메모리 상한 소진을 뜻하지 않는다. [mesh_readiness.json](mesh_readiness.json)의 prerequisite_verification_missing이 해소되기 전 실제3D solver/refinement/GCI로 승격하지 않는다.

두 후보의 표면 readback에서 boundary/nonmanifold/degenerate/duplicate 지표가0이며 부품별 BVH self 후보도0이었다. actual gas는 두 후보 각각1개 연결 성분이고 mouth 두 개는 모두+X방향이다. 이것만으로 금속 complement·누설·전체 최소간극을 PASS 처리하지 않는다.

새 독립 체적은 최소안0.008030666991m³, 음향 배치안0.008173960241m³이다. 기존1D network 체적과의 차이는 faceting·서비스 dead leg·U직선화에서 비롯되는 모델 차이이며 지우지 않았다. 기존5° straight wedge는 실제 U굽힘·두 mouth의 방향·공유 외부방사를 해석한 결과가 아니다.

밸브/리드/contact/FSI는 이 엔진에 NOT_APPLICABLE이다. 과거 공유 문서의 리드·FSI boilerplate는 원문을 보존하되 적용 제외했다. 구조에서 U굽힘을 직관 Lamé로 대체해 전체 강도 PASS로 부르지 않는다.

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

## 완료된 normal-offset 표본 범위

각 gas triangle centroid의±0.5/2/10µm 위치를 모든 physical part와 비교했다.3개 고정 ray parity가 모두 같을 때만 inside/outside로 인정하고,0.2µm 이내 표면·ray 한도·불일치는 AMBIGUOUS로 남겼다. float32 BVH의 ray전진1µm 한계 때문에 subµm gap/tangent 판정은 하지 않는다. 모든 physical face도3개 inward offset에서 모든 다른 part를 조회했다. 원본 형상을 바꾸지 않았다.

| candidate/state | gas 표본 수 | 확인 gas+metal overlap | ambiguous gas | physical inward 표본 | solid overlap 표본 |
|---|---:|---:|---:|---:|---:|
| Valveless_acoustic_layout_open | 80898 | 0 | 1195 | 160188 | 0 |
| Valveless_minimum_change_open | 80898 | 0 | 1129 | 160188 | 0 |

확인 gas+metal overlap0은 전체 overlap0/PASS가 아니다. wall-plus의 금속 미확인과 gas-minus 미확인은 ray ambiguity/표본/정밀도 영향과 실제 형상 문제를 아직 분리하지 않은 항목이다. Valved 들림의75개 metal-minus 표본은 gas-inside가 확인되지 않았으므로 gas–metal overlap으로 판정하지 않았다. raw 집계·전 face/offset coverage는 [region_sampling_raw_replay.json](region_sampling_raw_replay.json), 기하 containment 자체의 완전 독립 재해석은 별도다.
