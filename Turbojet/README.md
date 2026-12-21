# Turbojet · 터보제트

[저장소 홈](../README.md) · [Turbojet](../Turbojet/README.md) · [Valveless](../Valveless/README.md) · [Valved](../Valved/README.md) · [별도 Three.js](../ThreeJS/README.md)

**최신 검토: C5-R1.3** · 원심 압축기·디퓨저/복귀 유로·연소실을 연결한 통합 코어를 검토합니다. 최신 묶음은 **최소 변경안**과 **외형 확대 후보**를 구별합니다.

## 모델·도면·보고서 빠른 열기

| 찾는 자료 | 바로가기 |
| --- | --- |
| **Blender · 전체 물리 형상** | [최소 변경안](C5_Integrated_Core/06_geometry/candidate/minimal_change/minimal_change_physical_full360.blend) · [외형 확대 후보](C5_Integrated_Core/06_geometry/candidate/performance_candidate/performance_candidate_physical_full360.blend) |
| Blender · 내부 절개 | [최소 변경안](C5_Integrated_Core/06_geometry/candidate/minimal_change/minimal_change_presentation_cutaway.blend) · [외형 확대 후보](C5_Integrated_Core/06_geometry/candidate/performance_candidate/performance_candidate_presentation_cutaway.blend) |
| **치수·단면 도면** | [치수·단면 PNG](C5_Integrated_Core/06_geometry/images/dimensions_and_sections.png) · [전체 모델·도면 안내](C5_Integrated_Core/06_geometry/README_KO.md) |
| 구성·분해 그림 | [분해도](C5_Integrated_Core/06_geometry/images/performance_candidate_exploded.png) · [공기 분배도](C5_Integrated_Core/06_geometry/images/air_distribution.png) · [간극 단면](C5_Integrated_Core/06_geometry/images/backface_cavity_sections.png) |
| **설계·검토 보고서** | [PDF](C5_Integrated_Core/DESIGN_REVIEW_KO.pdf) · [Markdown](C5_Integrated_Core/DESIGN_REVIEW_KO.md) |
| 계산·해석 | [시스템](C5_Integrated_Core/02_system/report_KO.md) · [압축기](C5_Integrated_Core/03_compressor/report_KO.md) · [디퓨저](C5_Integrated_Core/04_diffuser/report_KO.md) · [연소실](C5_Integrated_Core/05_combustor/report_KO.md) |
| 검증·판정 | [독립 검증](C5_Integrated_Core/07_verification/README_KO.md) · [게이트 결과](C5_Integrated_Core/08_integration/gate_results.json) |

모델을 브라우저에서 살펴보려면 별도 **[ThreeJS/](../ThreeJS/README.md)** 를 사용합니다. 전체 물리 형상·표시용 절개·유체영역의 차이는 모델 안내에 설명했습니다.

![터보제트 최신 후보 절개 미리보기](C5_Integrated_Core/06_geometry/images/performance_candidate_cutaway.png)

## 권장 읽기 순서

1. [최신 검토 묶음의 읽기 순서](C5_Integrated_Core/README_KO.md)와 [요구·가정·미정 입력](C5_Integrated_Core/01_requirements/REQUIREMENTS_KO.md)을 확인합니다.
2. [공통 파라미터](C5_Integrated_Core/shared/parameters.json)와 [측정면·인터페이스](C5_Integrated_Core/shared/INTERFACES_KO.md)를 확인합니다.
3. 위 표에서 모델·도면을 열고, 보고서의 계산·검증 판정과 대조합니다.
4. [미해결 항목과 다음 시험](C5_Integrated_Core/08_integration/UNRESOLVED_AND_TESTS_KO.md)을 확인합니다.

## 폴더 안내

| 폴더 | 내용 |
| --- | --- |
| [C5_Integrated_Core/](C5_Integrated_Core/README_KO.md) | 최신 통합 설계·후보·계산·독립 검증 |
| [C4_Airflow_Review/](C4_Airflow_Review/README_KO.md) | 실제 메시의 공기 경로 연결 검사 |
| [C3_Simulation/](C3_Simulation/README.md) | 부분 CFD·구조·동역학 및 국부 수정 |
| [C2_Engineering/](C2_Engineering/README.md) | 사이클·회전체·연료·비용·제어 초기 검토 |

## 현재 자료의 상태

명목 계산의 축동력 부족, 선회·정압 회복 미입증, 냉간 CFD의 수치 실패가 남아 있습니다. 작동 엔진의 제작 확정 도면은 아닙니다. 최신 C5/P5 모델 좌표는 **m**, 화면·도면 치수는 **mm**입니다. 아래 초기 개념 모델은 **mm** 좌표를 사용합니다. 서로 다른 버전의 치수를 섞지 마세요.

<details>
<summary>초기 개념 모델과 이전 검토 기록 펼치기</summary>

**C4 공기 경로 검토:** [검토 보고서·그림·검사 코드](C4_Airflow_Review/README_KO.md) · [3D 공기 경로 보기](https://turbojet-c3-model-viewer.hen0411.chatgpt.site/?view=airpath). 검은 뒤판에 의한 전체 차단은 확인되지 않았습니다. 흡입구부터 앞판·내외측 라이너로 이어지는 실제 메시 20경로를 검사했고, 물리 모델을 유지한 채 표시를 보완했습니다. 유량·압력·연소 성능 검증과는 별개입니다.

**C3 Three.js 뷰어:** [브라우저에서 열기](https://turbojet-c3-model-viewer.hen0411.chatgpt.site) · [오프라인 HTML·GLB·소스](ThreeJS/README.md). 국부 수정 Blender의 실제 메시를 변환했습니다. 전체/수정 부위/흡입구 보기, 부품 선택, 외피·유동 설명 화살표 표시를 지원합니다.

**C3 실제 시뮬레이터 시험:** [통합 결과 PDF](C3_Simulation/터보제트_C3_시뮬레이션_결과.pdf) · [입력·결과·재현 코드](C3_Simulation/README.md) · [국부 연료 간섭 수정 Blender](C3_Simulation/01_geometry/corrected_variant/C3_local_fuel_clearance.blend). OpenFOAM·CalculiX·SciPy를 실제 설치·실행했습니다. C1의 연료 입구 내강에 디퓨저 return 벽이 일부 침범하는 결함을 새로 확인했고, 원본을 보존한 파생본에서 해당 간섭만 제거·재검사했습니다. 원래 C1은 시험 기준으로 유지합니다. 파생본도 전체 엔진의 작동·600초 내구를 검증한 제작 모델은 아닙니다.

**C2 공학 검토:** [통합 보고서 PDF](C2_Engineering/터보제트_C2_통합검토.pdf) · [계산·BOM·팀 보고서](C2_Engineering/README.md) · [추가 시스템 연결도](C2_Engineering/integration/system_interfaces.png). GPT-6.1-sol/max 6명이 주행부하·사이클·회전체·연료/연소·비용·제어/시험을 검토했습니다. C1 형상은 개념 모델로 유지했으며, C2도 실제 작동·30kg·15m/s·600초·50만원 동시 달성을 입증한 제작 도면은 아닙니다.

이 폴더에는 터보제트의 편집 가능한 Blender 모델과 치수·단면 이미지가 있습니다. **C1(2026-10-20)은 막힌 공기 통로와 연료 공급 경로 누락을 수정한 형상 검토 모델입니다. 작동 엔진의 제작 확정 도면은 아닙니다.**

![터보제트 단면 미리보기](03_turbojet_concept_cutaway.png)

## 파일 안내

| 파일 | 용도 |
| --- | --- |
| [Blender 모델](03_turbojet_concept.blend) | 다운로드하여 Blender에서 열고 형상을 편집합니다. |
| [치수 이미지](03_turbojet_concept_dimension_sheet.png) | 외곽·주요 부품의 치수를 확인합니다. |
| [단면 이미지](03_turbojet_concept_cutaway.png) | 내부 구성과 부품 배치를 살펴봅니다. |
| [공기·연료 공급 구성도](03_turbojet_concept_flow_and_fuel.png) | 공기 분기와 외부 연료 공급계통을 구분해 봅니다. |
| [수정 도면 PDF](03_turbojet_C1_drawings.pdf) | 치수 이미지와 공급 구성도를 2쪽으로 봅니다. |

## 압축기 뒤가 막혀 있던 부분의 수정

이 모델은 원심 압축기이므로 공기는 축방향으로 들어온 뒤 임펠러 바깥 둘레로 나옵니다. **임펠러 뒤의 회전 원판은 유지해야 하며, 그 원판을 관통시켜 연소실로 보내는 구조가 아닙니다.**

C0 모델은 디퓨저를 채워진 환형 부재로 만들었고, 연소실 앞판과 라이너에는 공기구멍이 없었습니다. C1에서는 디퓨저 앞뒤 벽 사이의 반경방향 통로와 원판 바깥의 복귀 통로를 열었습니다. 복귀한 공기는 플리넘에서 앞판 공기구멍을 통한 1차 공기, 라이너 구멍을 통한 혼합·희석 공기, 라이너 안팎의 유동 공간으로 나뉩니다. 구멍은 색이나 표식이 아니라 저장된 메시를 실제로 관통합니다.

## 연료 공급 구성

액체연료 공급 구성은 다음과 같이 표현했습니다.

```text
탱크 → 필터 → 펌프·압력 제어 → 차단 밸브
     → 외부 공급 포트 → 환형 매니폴드 → 분사기 위치 → 연소실
```

Blender에는 초록색 중공 공급 포트·환형 매니폴드·8개 분기관과 분사기 위치를 추가했습니다. 분기관은 앞판 공기구멍의 중앙으로 들어가고, 공기는 분사기 주변의 열린 공간으로 통과합니다. 연료관 자체가 1차 공기 통로를 전부 막지 않도록 공간을 남겼습니다.

**8개라는 수량과 관·구멍 크기는 설명용 배치 선택값입니다. 끝의 중공 형상은 분사기 위치와 방향을 나타내며 실제 미립화 노즐의 제작 형상이 아닙니다.** 탱크·필터·펌프·압력 제어·차단 밸브는 공급 구성도에 표시한 기능이며 규격 부품을 선정하거나 3D 제작 치수를 발행하지 않았습니다. 연료 종류·공급 압력·유량, 노즐 미립화 성능, 점화·시동·제어·밀봉·냉각 조건은 미정입니다.

실제 액체연료 분사는 분사기 입구 압력이 연소실 압력보다 높아야 합니다. 분사기에 필요한 차압에서 공급 유량과 미립화 성능을 확인해야 하며, 현재 모델에는 이를 결정할 압축기 운전점과 분사기 사양이 없습니다.

## 모델 설명과 치수

단위는 **mm**이며 Blender에서 1 모델 단위 = 0.001m = 1mm입니다.

흡입부 → 단일 원심 압축기 → 반경방향 디퓨저 및 복귀 유로 → 환형 연소기 → 축류 터빈 → 배기부 순서로 구성합니다. 원심 압축기는 중앙 축방향 흡입구와 반경방향으로 휘어진 임펠러 날개를 가진 설명용 형상입니다. 압축기와 터빈은 공통 축으로 연결된 구조를 표현합니다. 로터는 작동하지 않는 설명용 형상이며, 블레이드의 공력 설계나 회전수·성능 조건을 갖지 않습니다.

| 항목 | 개념 치수 |
|---|---:|
| 전체 축방향 길이 | 650 |
| 원통형 엔진 외경 | Ø180 |
| 외부 연료 공급 포트 포함 높이 | 198 |
| 압축기 직경 | Ø140 |
| 터빈 직경 | Ø120 |
| 흡입부 / 압축기 / 디퓨저 축방향 길이 | 80 / 80 / 60 |
| 환형 연소기 / 터빈 / 배기부 축방향 길이 | 170 / 70 / 190 |

각 구간의 축방향 길이 합은 650 mm입니다. 이 길이 배분은 구조 설명을 위한 배치 가정입니다.

[공통 치수 검사 기록](../Shared/Blender/dimensions_audit.json)은 저장 형상과 단위의 확인 기록입니다. 엔진 성능 시험 결과는 포함하지 않습니다. 관·외피·날개 등의 표시 두께는 형상 구분용입니다.

## 저장 파일 검사

[유로 검사 기록](../Shared/Blender/turbojet_flow_audit.json)은 실제 저장된 BLEND의 SHA-256과 17개 정적 메시 검사를 포함합니다. 디퓨저에서 연소실·배기부로 이어지는 빈 공간, 앞판·라이너 구멍, 연료관 내강과 접속부를 선분 교차로 확인합니다. 임펠러 원판과 구멍 사이의 벽, 연료 T접속의 반대쪽 관벽이 남아 있는지도 확인합니다.

이는 제한된 경로의 형상 검사입니다. 전체 유동장의 연결성·유량·압력 손실, 압축기 맵, 연소 안정성, 열·강도, 회전수·추력·연속 운전은 검증하지 않았습니다. `docs/sources`의 이전 출처 검토 기록은 C0 단계의 문헌 감사이며 C1의 새 배치값에 성능 근거를 부여하지 않습니다.

</details>
