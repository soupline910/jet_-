# C3-01 저장 형상·해석 가능성 감사

감사일: 2026-10-21 UTC. 대상은 제공된 C1 개념 파일이며 원본을 재생성하거나 저장하지 않았다.

**판정:** C1은 부품 배치, 반절개 내부 표현, 일부 실제 통공과 중공 연료 배관을 확인할 수 있는 시각화 모델이다. 이 파일만으로 전체 엔진의 CFD·FEA 준비가 끝났다고 판단할 수 없다. 30 kg·15 m/s·600 s·50만 원 목표의 성능·수명·비용 검증 근거도 생성하지 않는다. 의도적인 반절개 표현을 실제 제작 엔진의 누설 결함으로 판정하지 않았다.

## 원본 고정과 실행 환경

| 항목 | 직접 확인 결과 |
|---|---|
| 원본 | `Turbojet/03_turbojet_concept.blend` |
| SHA-256, 감사 전후 동일 | `20171bf2b3982580f6c5fe375a4c48379092454b7496aa902ffa1aa78c0937fc` |
| 생성기 SHA-256 | `fe0cc9c762a2fa815a8d6fca2de2c7c2056befeb8aaf947f7b76b6172e5dd64b` |
| 기존 유로 검사기 SHA-256 | `432cbcba5af6ff1bff5cf4f67dd57a7dbe06badcc48ef49b18608b15be6b550a` |
| 실제 실행 프로그램 | `/usr/bin/blender`, Blender 4.3.2; Debian `4.3.2+dfsg-2` amd64 |
| CPU 제한 | Blender `--threads 2`; OMP/OpenBLAS/MKL 각각 2 threads |
| 라이선스 | Blender 전체 배포 GPL-3.0-or-later; 개별 소스와 포함 구성품은 별도 조건. 설치 패키지 copyright는 기본 소스 `GPL-2+` 및 구성품별 조건을 열거 |
| 라이선스·상류 소스 위치 | <https://www.blender.org/about/license/> · <https://projects.blender.org/blender/blender/src/tag/v4.3.2> |
| 실제 단위 설정 | `METRIC`, `MILLIMETERS`, `scale_length = 0.0010000000474974513 m/BU` (저장 float 표현); 의도 1 BU = 1 mm |
| 변경 범위 | scratch 출력만 작성. 원본 `.blend`, 저장소 파일, Git 상태/이력, 외부 게시를 변경하지 않음 |

`audit.py`는 `--blend`와 `--out`을 받으므로 `/workspace`에 종속되지 않는다. [원본 읽기 로그](blender_audit.log), [감사 소스](audit.py), [객체별 JSON](realmesh_audit.json), [CSV](realmesh_objects.csv)를 함께 제공한다. 원본 소스 사본과 설치 copyright는 `original_source/`에 있다.

## 실제 메시 검사 결과

| 항목 | 결과 |
|---|---:|
| Scene 객체 | 68 (mesh 65, camera/light 3) |
| 물리 개념 형상 범위 | mesh 49; 시각화 화살표 12 및 숨겨진 비교 프레임 4 제외 |
| 물리 범위 정점 / edge / polygon | 13,780 / 25,116 / 11,370 |
| 물리 범위 삼각분할 face | 27,438 |
| 전체 mesh 정점 / polygon / 삼각분할 face | 14,346 / 11,748 / 28,492 |
| 물리 범위 외접 치수 | x=0..650, y=-90..90, z=0..198 mm → 650×180×198 mm |
| 원본 raw topology가 닫힌 two-manifold인 mesh | 63/65 (물리 범위 47/49) |
| 분석용 0.0001 mm weld 후 닫힌 two-manifold인 mesh | 65/65 |
| 객체별 vertex-edge 연결 성분 | 모든 mesh가 각 1개; 서로 다른 객체는 union하지 않음 |
| 2 face 초과 edge / wire edge / 고립 정점 / 1e-10 mm² 미만 face | 모두 0 |
| 한 객체 내부 face winding 불연속 edge | 0 |
| 음의 signed volume인 객체 | 상징 원심압축기 날개 12 + 상징 터빈 날개 12 = 24 |
| 비인접 triangle self-overlap 후보 | 분석용 weld 후 BVH screen에서 0 |
| 서로 다른 물리 객체의 표면 overlap 후보 | 47쌍; 접촉·공면·교차를 포함하는 후보 목록, 간섭 체적 판정은 아님 |

raw topology의 예외는 `Front_full_envelope_rim`, `Rear_full_envelope_rim`이다. 각각 0°/360° seam 좌표 4쌍이 정확히 중복되어 boundary edge 8개가 남아 있다. 원본 형상에 큰 틈이 있다는 뜻은 아니다. 분석 복사본에서 0.0001 mm weld하면 두 림 모두 boundary edge 0이 된다. Blender의 0.00001 mm weld는 rear rim에 edge 6개를 남겼으므로, 허용오차 민감도를 [독립 probe](rim_weld_probe.json)로 기록했다. 원본 메시를 수정한 결과가 아니다.

반절개 tube들은 보존된 180° 벽체의 옆 절단면을 face로 막은 **닫힌 반원환 고체**다. 따라서 객체 자체의 boundary edge가 0이어도 완전한 360° 엔진 유체 경계가 되는 것은 아니다. 반대로 시각화에서 없앤 나머지 반쪽을 실제 엔진의 누설로 해석할 수도 없다.

음의 signed volume은 닫힌 상징 날개의 전역 face 방향이 안쪽임을 뜻한다(압축기 약 −2,457.58 mm³/개, 터빈 약 −4,561.59 mm³/개). edge 방향의 국부 불연속과는 다르다. 유체 subtraction이나 solid 해석 전에는 방향 정리가 필요하다. BVH 검사는 공유 정점이 없는 삼각형끼리만 screen하며, 정확 산술 기반 self-intersection 인증이 아니다. 공면 접촉, 작은 틈, 공유 정점 주변 교차, 완전 포섭을 모두 배제하지 못한다.

또한 축·원판처럼 서로 다른 고체가 실제로 같은 공간을 점유한다. `sample_material_overlap_witnesses`에는 축/원판 및 연료 입구/디퓨저 외측 return shroud의 내부 점을 세 방향 ray parity로 점검한 결과가 있다. 이 소수 표본은 전체 간섭량 계산이나 제작 조립 판정이 아니지만, 단순 객체 병합만으로 유일한 물성 영역이 생기지 않음을 보여준다.

## 부품별 실형상과 누락 입력

| 부위 | 저장 메시와 생성 소스에서 확인한 형상 (mm) | 실제 해석에 필요한 누락 설계 입력 |
|---|---|---|
| 원심압축기 | backplate x142..150, r70, t8 실원판; eye hub x80..142 r18; 12개 swept 상징 날개 x94..142, r24..70 | 공력 단면·금속각·캠버·두께 분포·tip clearance·가공공차, 회전수, corrected mass flow, 압력비/효율/서지·초크 map, 실제 재료 |
| 디퓨저·return path | front shroud x130..134 r70..84; back shroud x145..150 r71..78; outer return x134..220 ri84/ro87; inner return x150..220 ri75→38/ro78→41; 모두 반절개 | diffuser vane/turning 설계, 유입 속도·각도·난류·유량, 압력회복/손실, 벽면 조도·열조건, 제조 seam/접합·여유간극 |
| 연소기 | outer liner x232..390 ri70/ro74; inner liner ri41/ro45; dome x228..232 ri41/ro74; Boolean 통공과 full hollow fuel network가 실제 존재 | 연료 종류·유량·분사압·분무 모델·노즐 오리피스·SMD, swirler 공력, 화학반응/점화/화염안정/압력손실, 벽온·냉각·재료. 주석의 8개 둘레 위치 중 반절개 벽과 실제 교차하는 위치는 절반이므로 완전 엔진의 8공 검증으로 확대 금지 |
| 터빈 | hub x390..460 r21, 상징 날개 12개 x410..438 r21..60, tip review ring x440..446 ri58/ro60 | stator/NGV 상세, 실제 3D profile·twist·금속각·chord·tip clearance, 재료/코팅/냉각, corrected-flow·압력비·효율 map, 회전수와 압축기 일량 매칭 |
| 공통 축 | x80..485 r8 실원기둥; 압축기 hub/backplate 및 turbine hub와 별도 고체로 중첩 | bore·키/스플라인·끼움·공유 node·접합, 베어링 위치/강성/윤활, 회전수·토크·불평형·임계속도, 열팽창·재료·수명·안전율 |
| 배기/노즐 | 반절개 duct x460..650, inner r74→51 / outer r78→55; 중심 중공 cone x460..550 inner r22→5 / outer r25→8; 외장 shell ri87/ro90 | 유입 총압·총온·조성·속도분포/선회·난류, 출구 배압, 마찰·열전달·제조 상세, 목표 질량유량·노즐 설계점. duct의 선형 수축 자체는 추력/노즐 성능 map이 아님 |

원판·상징 날개의 부피, 단면, 지름과 소스상의 이름으로 **compressor/turbine map을 만들 수 없다**. 재질 이름 `rotor`, `shell` 등은 표시 색상이며 밀도·탄성계수·항복·온도 의존 특성을 공급하지 않는다. 개별 부품 체적의 합은 중첩을 중복 계산하므로 실제 금속 체적·질량으로 사용하지 않았다.

## 유체 domain과 압력 경계의 구성 여부

저장 파일에는 명명된 개념 부품, 재질, 화살표가 있다. 압축기부터 출구까지의 Boolean 유체 체적, 물성별 volume region, 회전/정지 인터페이스, periodic/symmetry patch, inlet/outlet 압력·온도·유량 경계가 구성되어 있지 않다. `scope`, `performance_status`, `flow_verification_scope`도 명시적으로 성능·CFD 검증을 부인한다.

저장 메시에서 추출할 수 있는 것은 보존된 반쪽 벽면과 실제 통공의 위치·크기 및 선택 단면이다. 전체 유체 영역을 만들려면 반절개 복원 방법, 내부/외부/연료 유체 구분, 겹치는 고체의 union/subtraction, port 및 외부 연결의 정의, 나선·비축대칭 유동과 회전자 모델을 먼저 결정해야 한다. 이 감사는 전체 유체 domain을 성공적으로 추출했다고 주장하지 않는다.

기존 `verify_turbojet_flow.py`를 출력 환경변수만 scratch로 바꾸어 직접 재실행했다. [17/17 PASS 결과](turbojet_flow_audit_recheck.json)는 선택한 선분에 메시 충돌이 없는지/지정 벽이 존재하는지 확인한다. 임의 단면 전체, 압력, 질량 보존, 연료 분무, 연소, 회전수, 온도, 출력, 추력을 검사하지 않는다. 통공이 있다는 사실은 통공의 유량·연소 설계가 적절하다는 증거가 아니다.

### 연료 내강 국부 침범과 절개선 선분 검사의 사각지대

[추가 실증 JSON](fuel_lumen_obstruction_probe.json)은 단순 관벽끼리의 겹침보다 강한 근거다. x214의 수직 feed 내경은 ri1.3 mm이며 y=+0.5 mm는 내강 안이다. 세 표본 `(214,+0.5,174.8)`, `(214,+0.5,175)`, `(214,+0.5,175.2)` 모두 세 방향 ray에서 fuel solid 바깥(각 2회 교차)이면서 `Radial_diffuser_return_path_outer` solid 안(각 1회 교차)이었다.

같은 x/y의 z172→180 mm 선분은 fuel 관벽과 교차하지 않지만 return shroud의 z=173.986907959 및 176.986907959 mm 두 면을 통과한다. 즉 보존된 양의 y 반쪽의 shroud 재료가 연료 내강까지 약 3 mm 구간에 침범한다. y=−0.5 mm control은 시각화에서 제거된 반쪽이므로 이 벽과 교차하지 않는다. 원본 전체 연료 통로가 완전히 막혔다거나 압력 손실이 얼마라고 판단한 결과는 아니다.

y=0의 동일 선분은 BVH hit가 0이었다. 이는 shroud 절개면과 공면인 경로이며, 기존 `fuel_feed_through_case_and_manifold` 검사도 y=0을 따른다. 따라서 그 PASS를 off-seam 내강 전체의 개방 증거로 사용할 수 없다. 외장 shell의 기존 hole만으로 내부 return shroud의 관통 hole이 자동 생성되지 않는 점이 원인이다.

### 원본 보존 최소 수정 파생본

별도 요청에 따라 [C3_local_fuel_clearance.blend](corrected_variant/C3_local_fuel_clearance.blend)를 scratch에 생성했다. 원본을 열고 **`Radial_diffuser_return_path_outer` 한 물체에만** x214/y0, z173..185, r3.2 mm, 32분할 원통 cutter로 EXACT Boolean 차집합을 적용했다. feed 외경 r3에 대한 명목 반경 여유는 0.2 mm다. 임시 cutter는 제거했고, 다른 형상과 안쪽을 향한 24개 상징 날개 normals도 그대로 두었다. scene custom property `c3_local_repair_scope`는 정확히 `C3 local fuel clearance repair ONLY; not whole-engine verification`이다.

| 전후 확인 | 원본 C1 | 국부 수정 파생본 |
|---|---|---|
| 대상 shroud 정점 / polygon | 244 / 242 | 278 / 259 |
| 내강 세 점에서 fuel/return shroud 재료 모두 바깥 | 실패: shroud 내부 | 통과: 둘 다 바깥, 각 세 방향 확인 |
| y+0.5, z172→180 선분의 shroud hit | 2개 | 0개 |
| 같은 선분의 fuel 관벽 hit | 0개 | 0개 |
| 간섭에서 떨어진 관벽 `(214,2,190)` | 유지 | 유지, 세 방향 inside |
| 간섭에서 떨어진 bore→관벽 radial probe | 내벽·외벽 2 hit | 동일 2 hit |
| hole 옆 shroud `(214,4,175)` | 유지 | 유지, 세 방향 inside |
| 대상 shroud topology | closed two-manifold | closed two-manifold |
| 기존 17개 선분 검사 | 17/17 PASS | 17/17 PASS |

[수정 지문 감사](corrected_variant/variant_change_audit.json)는 모든 객체의 좌표·face 인덱스·normal·변환 등의 SHA-256을 저장 전후/재오픈 후 비교했다. 대상 shroud만 달라지고 나머지 객체는 동일하며 전체 객체 이름/수도 유지된다. 원본 파일 해시는 그대로이고 파생본 SHA-256은 `bdf6aa250309b77f3f68e3e2fbf6dc84f057f31976bced4c83e860defb4cb900`이다.

독립 검사 [test_fuel_lumen_clearance.py](test_fuel_lumen_clearance.py)는 수정 전에 작성해 원본에서 두 clearance 항목 실패(exit 1)를 확인했다([원본 결과](corrected_variant/regression_original_expected_fail.json)). 저장된 파생본을 다시 열면 8/8 항목이 통과한다([수정 결과](corrected_variant/regression_corrected_pass.json)). [기존 17개 검사](corrected_variant/existing17_corrected.json)는 원본 verifier 소스를 바꾸지 않고 [입력 경로 adapter](verify_existing_flow_variant.py)로 파생본을 열어 수행했다. [국부 수정 소스](create_corrected_variant.py)와 [파생본 전체 메시 감사](corrected_variant/mesh_audit/realmesh_audit.json)도 제공한다.

![x214 실제 triangle 단면에서의 수정 전후](fuel_lumen_before_after.png)

이 수정은 관통 경로를 위한 국부 형상 시험이다. 제조 seam·체결·봉합·구조 강도·연료 손실·분무·압력·360° 복원·전체 CFD 준비·엔진 작동을 검증하지 않는다. 원본은 계속 C1 상태로 보존하며 이 파생본을 전체 엔진 완성도로 오인해서는 안 된다.

## CFD 담당에 전달한 제한 구간

초기 제안 x485..650, L165, ri70.973684→51 mm는 배기 외측 duct 수치 자체와 일치한다. 그러나 **원본에는 x485 이후에도 중심 cone이 x550까지 남는다.** x485에는 축 끝 cap r8 및 중심 cone 벽(ri17.27778/ro20.27778)이 있어, 축이 끝났다는 이유만으로 중심이 빈 원형 내강으로 만들 수 없다.

| x | 소스 inner r | 저장 메시 15° radial ray inner r | 판단 |
|---:|---:|---:|---|
| 485 | 70.97368421 | 70.97368224 | 외측 duct 값은 맞지만 중심 cone 존재 |
| 550 | 63.10526316 | 63.10525687 | 중심 cone 끝 annular cap r≈5..8, coplanar triangle 120개 존재 |
| 551 | 62.98421053 | 62.98420884 | 중심 cone·shaft 침범 없음 |
| 552 | 62.86315789 | 62.86315147 | 중심 cone·shaft 침범 없음 |
| 600 | 57.05263158 | 57.05262866 | duct만 중심 유로를 둘러쌈 |
| 650 | 51.00000000 | 끝면 vertex r≈50.99999322..51.000006 (ray는 649.999에서 검사) | 출구 평면; 벽체 cap은 r51..55 |

공식은 `ri(x)=74−23(x−460)/190`, `ro(x)=ri(x)+4`이다. 끝면은 ray가 face와 공면이므로 단면의 cap·정점도 함께 읽었다. x550.001 단면에서도 중심 물체가 사라지지만, 절단면 수치 허용오차와 유한한 분리를 고려해 **x551..650, L99, ri62.9842105263→51 mm**를 권고했다. x551의 outer r은 66.9842105263 mm다. x551..650의 다른 형상은 외장 casing 및 x644..650의 rear rim으로 내강 바깥에 있고, shaft 최대 x는 485 mm다.

이 구간은 원본 전체 엔진이 아니다. saved duct는 y≥0의 180° 반절개이고 각도 간격 3°의 polygon facet이다. 15° vertex ray에서 선형 반경식과 약 0.000007 mm 이내로 일치하지만, facet 중앙인 16.5°의 반경은 `ri cos(1.5°)`로 x551에서 약 62.9626274 mm다. 이를 매끈한 원형/axisymmetric wedge로 복원하는 것은 추가 이상화이며 직접 원본 메시 CFD와 동일하지 않다. 입구에서 중심 cone 후류·상류 회전/연소 유동의 영향도 자동으로 포함되지 않는다.

## FEA 담당에 전달한 원판 구분

저장 backplate는 x142..150, y−70..70, z20..160 mm의 **구멍 없는 64각기둥 실원판**이다. 정점 128, polygon 66, triangulated face 252, 연결 성분 1, Euler=2, boundary edge=0이며 signed volume은 122,952.700346 mm³다. 이상적인 원형 실원판의 체적 `π·70²·8`과는 polygon 근사 차이가 있다.

축 r8은 x80..485에 별도 solid로 존재하며 backplate 중앙과 체적이 겹친다. 앞쪽 eye hub r18은 x80..142다. 원판에 shaft bore가 파였거나 두 물체가 공유 node/접합 조건으로 연결된 모델이 아니다. 따라서 ri=8 mm 원환판, 실제 간섭끼움 조립체, 원판+축 연성 해석은 각각 별도 가정·모델 변경이다. 원판 하나의 원심력 예시는 그 부분 문제만 확인할 수 있고 날개 부착부·축계·고온·피로·파열·전체 엔진 안전성을 입증하지 않는다.

## 제공 파일과 검사 한계

![실제 배기 단면과 구조 중첩 범위](boundary_scope.png)

- [audit.py](audit.py): 설치 Blender에서 원본 직접 읽기, raw/evaluated topology, 체적, 단위, 연결, 방향, overlap 후보, 단면, STL 출력. `bpy` save operator 없음.
- [realmesh_audit.json](realmesh_audit.json), [realmesh_objects.csv](realmesh_objects.csv): 전체 객체와 물리 범위 분리, 정량 감사.
- [sections.json](sections.json): x142/146/150/214/460/485/549.999/550/550.001/551/552/600/644/650의 실제 triangle 단면. 일부분의 plane sample이며 전역 유동장 검증은 아님.
- [backplate_original_world_mm.stl](backplate_original_world_mm.stl), [exhaust_duct_original_half_cutaway_world_mm.stl](exhaust_duct_original_half_cutaway_world_mm.stl): 저장 메시의 선택 객체를 삼각분할한 world-mm ASCII STL. STL 형식에는 단위 필드가 없다. 후자는 원본 벽체 반절개 solid이며 CFD fluid domain이 아니다.
- [boundary_scope.svg](boundary_scope.svg), [plot_boundaries.py](plot_boundaries.py): 독립 그림과 재생성 코드. 배기 plot의 선형 벽은 실제 메시 단면과 소스 반경식을 대조하여 표시한 meridional outline이다.
- [sources.md](sources.md), `original_source/`: 사용한 소스와 설치 저작권 근거, 원본 코드 사본.
- [bundle_verification.json](bundle_verification.json), [verify_bundle.py](verify_bundle.py): 원본/파생본 해시, expected-failure→pass, 변경 객체, 메시 수치, 국부 probe, 문서 링크 등 24개 묶음 일관성 검사 통과. 엔진 성능 검사가 아니다.

감사에는 표면 메시 이산화·객체별 topology·선택 단면 검사만 포함한다. solid assembly Boolean union, 정확한 모든 교차/접촉 판정, 제조공차, 압력용기, 회전체 수명, 열응력, 연소 CFD, 추력 시험, 질량/예산 검증은 수행하지 않았다. 이 항목은 누락 설계 입력이며 이 파일의 미실시 성능을 PASS로 채우지 않았다.
