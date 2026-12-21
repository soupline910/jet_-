# Valved C6 형상·경계·구조 입력 감사

기준 commit `4074f119b0a5ab248ac49bd7eab3a0234c9f9a41`의 원본을 보존했다. 공통 입력 SHA256은 `d630e9327610a5fa5f3f35a21a99c85a76565dac515d06cd6e14ccb84904b959`이며, 후보 12개 BLEND/GLB와 원본 표시용 모델1개를 새 Blender 프로세스에서 열었다. 후보의 **전체 166/166 부품 삼각형 대응**을 별도 GLB 파서로 확인했다. 이 수치는 형상 표현 대응이며 CFD/FE/제작·운전 적합성 PASS가 아니다.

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
| `valved::minimum_change::closed::fluid` | 2 / 4498 | 2/2 | 0.0049286795 | 0.280999027 | 0 / 0 |
| `valved::minimum_change::closed::physical` | 20 / 7364 | 20/20 | 0.00112785145 | 0.575000323 | 0 / 0 |
| `valved::minimum_change::closed::cutaway` | 20 / 4754 | 20/20 | 0.000564659369 | 0.299880994 | 0 / 0 |
| `valved::minimum_change::lifted::fluid` | 1 / 5648 | 1/1 | 0.00492867949 | 0.282612194 | 0 / 0 |
| `valved::minimum_change::lifted::physical` | 20 / 7364 | 20/20 | 0.00112785146 | 0.575029489 | 0 / 0 |
| `valved::minimum_change::lifted::cutaway` | 20 / 4754 | 20/20 | 0.000564659371 | 0.29991016 | 0 / 0 |
| `valved::acoustic_layout::closed::fluid` | 2 / 4498 | 2/2 | 0.00533861042 | 0.308799327 | 0 / 0 |
| `valved::acoustic_layout::closed::physical` | 20 / 7364 | 20/20 | 0.00121546667 | 0.633428071 | 0 / 0 |
| `valved::acoustic_layout::closed::cutaway` | 20 / 4754 | 20/20 | 0.000608466977 | 0.329994869 | 0 / 0 |
| `valved::acoustic_layout::lifted::fluid` | 1 / 5648 | 1/1 | 0.00533861042 | 0.310412494 | 0 / 0 |
| `valved::acoustic_layout::lifted::physical` | 20 / 7364 | 20/20 | 0.00121546667 | 0.633457237 | 0 / 0 |
| `valved::acoustic_layout::lifted::cutaway` | 20 / 4754 | 20/20 | 0.000608466979 | 0.330024035 | 0 / 0 |
| `valved::legacy_saved_display` | 23 / 4064 | 23/23 | 0.00233056671 | 0.753620485 | 0 / 0 |

위상에는 bbox·면적/체적·연결 성분·edge incidence·degenerate/duplicate faces와 면적 벡터를 계산했다. signed volume 양수/닫힌 manifold만으로 outward normals·실제 고체·유로 적합성을 승인하지 않았다. global minimum gap, complete overlap volume, every wall-normal orientation 및 trapped pocket/leak의 완전 검증은 NOT_ASSESSED다.

## 축·단위·membership·오차

현재 후보의 수치 좌표는m, scene scale=1이다. 원본 개념/C3 파일은mm좌표를 명시적으로0.001배 하며 scene display length를 추가로 곱하지 않는다. glTF world node matrix/TRS를 먼저 적용한 뒤 `[x,-z,y]`로 Blender frame에 돌린다. 가시성은 원래 flags를 기록한 뒤 메모리에서 켜고, 역할은 scene/object metadata·manifest·생성 코드로 확인했다. negative determinant·modifier·instance·collection도 fresh JSON에 남겼다.

사전 export 좌표/bbox 공차0.1µm, 면적·체적 상대1e−5를 적용한다.0.152mm reed 보존 오차는1.52µm,0.3mm 명목간극은3µm다. 전체 oriented triangle bijection이 성립할 때 최대 대응 corner 거리로 양방향 전체 surface distance를 보수적으로 bound한다.1nm 해시 bin 경계가 다르면 사전0.1µm 범위의 좌표 mapping 후 **모든 oriented triangle multiset**을 대조하며 자유 정렬/스케일 맞춤/기준 완화를 하지 않았다. 해석 cube 검증은 `Turbojet/C6_Verification/geometry/math_verification/results.json`에 있다. [qoi_contracts.json](qoi_contracts.json)에 단위·분자/분모·무효 조건·threshold를 남겼다.

원본 표시 모델에는 내보내기에서 명시적으로 제외한 common comparison frame4개가 fresh source에 추가로 있다. 원본의 cutaway/지원 프레임·상징 카세트를 full physical/fluid로 완성하지 않았고 `baseline_proxy`는 별도 수치 대체물이다. GLB 표현이 일치해도 원본의 물리적 폐합이나 CAD–실물 일치를 뜻하지 않는다.

## 경계 및 모델 대응

[boundary_model_correspondence.json](boundary_model_correspondence.json)에 실제 face index/hash·면적·centroid·법선 벡터·region·역할·BC 누락을 남겼다. 입출구 계산 cap은 금속벽이 아니다. 제한된 partition 감사는 완료했지만 전체 gas–metal partition proof는 성립하지 않았다. 실제 격자 분기의 TOOL_BLOCKED는 생산용 형상→격자 경로·face assignment·native mesh/deck 검증의 준비 미완료를 뜻하며, 자원 admission 거절이나7200초/메모리 상한 소진을 뜻하지 않는다. [mesh_readiness.json](mesh_readiness.json)의 prerequisite_verification_missing이 해소되기 전 실제3D solver/refinement/GCI로 승격하지 않는다.

두 후보 × 닫힘/들림 × 세 역할12파일을 개별 identity로 검사했다. 표면 boundary/nonmanifold/degenerate/duplicate 지표는0이다. 닫힘 gas는 각2영역, 지정3mm 들림 gas는 각1영역을 재현했다. lifted fluid의24 BVH 후보/모델은 edge touch/허용정밀도 미분류이며 proper crossing으로 확정하지 않았다. 이것은 전체 solid penetration/contact PASS가 아니다.

실제6port·좌석 하류 pocket·0.152mm reed·8mm clamp 연속부·stop bridge·물리 서비스 cap을 보존했다. 개별 reed의 +X extrusion 두께를 직접 재측정했고 사전1.52µm 보존공차를 적용했다. 들림 형상은 첫 EB mode의 정적 지정 변위이고 실제 normal-thickness deformation·비선형 contact/impact·FSI 해가 아니다.3mm/30mm=0.10은 기존선형한계0.05를 위반한다.

기존 equivalent-port fixed-open wedge는 실제6port/seat/pocket/reed/stop을 보존한 moving-gas 해가 아니다. pressure effective area와 swept-volume derivative를 동일 piston area로 치환하지 않는다. 실제 변형 표면·힘/모멘트/일 mapping·GCL/ALE·폐합/restart와 adapter element 지원을 통과한 뒤에만 actual single-reed cold coupon으로 진행한다.

추가 ALL-part sampling은 네 상태 각각210개의 solid-overlap 표본을 확인했다. [stop_overlap_exact.json](stop_overlap_exact.json)의 별도 +X parity/직교 cell partition은 원래 stop mesh의 모든 좌표 평면을 보존하고 면적 동일·체적 상대차≤2.69e−13으로 원본 대응을 확인했다. 인접20mm폭 stop의19mm pitch 때문에 각 상태4쌍이 양의 체적으로 겹치며 합은2.791206692e−8m³다. 원본이 별도 부품인지 공통 stop/weld/tie인지 지정하지 않았으므로 **서로 분리된 조립체라는 해석은 성립하지 않는다**. 이를 임의 union/삭제하거나 전체 엔진의 물리적 실패로 과장하지 않았다.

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
| Valved_acoustic_layout_closed | 13494 | 0 | 544 | 22092 | 210 |
| Valved_acoustic_layout_lifted | 16944 | 0 | 564 | 22092 | 210 |
| Valved_minimum_change_closed | 13494 | 0 | 481 | 22092 | 210 |
| Valved_minimum_change_lifted | 16944 | 0 | 501 | 22092 | 210 |

확인 gas+metal overlap0은 전체 overlap0/PASS가 아니다. wall-plus의 금속 미확인과 gas-minus 미확인은 ray ambiguity/표본/정밀도 영향과 실제 형상 문제를 아직 분리하지 않은 항목이다. Valved 들림의75개 metal-minus 표본은 gas-inside가 확인되지 않았으므로 gas–metal overlap으로 판정하지 않았다. raw 집계·전 face/offset coverage는 [region_sampling_raw_replay.json](region_sampling_raw_replay.json), 기하 containment 자체의 완전 독립 재해석은 별도다.
