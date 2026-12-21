# Valved · 밸브 펄스제트

[저장소 홈](../README.md) · [Turbojet](../Turbojet/README.md) · [Valveless](../Valveless/README.md) · [Valved](../Valved/README.md) · [별도 Three.js](../ThreeJS/README.md)

**최신 검토: P5-R1** · 흡입부·리드 밸브·연소실·배기관을 연결해 검토합니다. **최소 변경안 / 음향 배치 후보**와 **닫힘 / 3mm 열림의 정적 밸브 형상**을 구별합니다.

## 모델·도면·보고서 빠른 열기

| 찾는 자료 | 바로가기 |
| --- | --- |
| **Blender · 전체 물리 형상** | [최소 변경안](C5_Integrated_Pulsejet/06_geometry/candidate/minimum_change/minimum_change_lifted_physical_full360.blend) · [음향 배치 후보](C5_Integrated_Pulsejet/06_geometry/candidate/acoustic_layout/acoustic_layout_lifted_physical_full360.blend) |
| Blender · 내부 절개 | [최소 변경안](C5_Integrated_Pulsejet/06_geometry/candidate/minimum_change/minimum_change_lifted_presentation_cutaway.blend) · [음향 배치 후보](C5_Integrated_Pulsejet/06_geometry/candidate/acoustic_layout/acoustic_layout_lifted_presentation_cutaway.blend) |
| **치수·단면 도면** | [치수·단면 PNG](C5_Integrated_Pulsejet/06_geometry/images/dimensions_and_sections.png) · [전체 모델·도면 안내](C5_Integrated_Pulsejet/06_geometry/README_KO.md) |
| 구성·분해 그림 | [분해도](C5_Integrated_Pulsejet/06_geometry/images/acoustic_layout_lifted_exploded_display.png) · [가스 교환 구성도](C5_Integrated_Pulsejet/06_geometry/images/gas_phase_assumed_arrows.png) · [실제 메시 단면](C5_Integrated_Pulsejet/06_geometry/images/actual_mesh_sections.png) |
| **설계·검토 보고서** | [PDF](C5_Integrated_Pulsejet/DESIGN_REVIEW_KO.pdf) · [Markdown](C5_Integrated_Pulsejet/DESIGN_REVIEW_KO.md) |
| 계산·해석 | [시스템·음향](C5_Integrated_Pulsejet/02_system/report_KO.md) · [가스 교환·CFD](C5_Integrated_Pulsejet/03_gas_exchange/README_KO.md) · [밸브·구조](C5_Integrated_Pulsejet/04_valve_structure/report_KO.md) · [연료·열](C5_Integrated_Pulsejet/05_combustion_thermal/report_KO.md) |
| 검증·판정 | [독립 검증](C5_Integrated_Pulsejet/07_verification/report_KO.md) · [게이트 결과](C5_Integrated_Pulsejet/08_integration/gate_results.json) |

모델을 브라우저에서 살펴보려면 별도 **[ThreeJS/](../ThreeJS/README.md)** 를 사용합니다. 전체 물리 형상·표시용 절개·유체영역의 차이는 모델 안내에 설명했습니다.

![밸브 펄스제트 최신 후보 절개 미리보기](C5_Integrated_Pulsejet/06_geometry/images/acoustic_layout_lifted_presentation_cutaway.png)

## 권장 읽기 순서

1. [최신 검토 묶음의 읽기 순서](C5_Integrated_Pulsejet/README_KO.md)와 [요구·가정·미정 입력](C5_Integrated_Pulsejet/01_requirements/REQUIREMENTS_KO.md)을 확인합니다.
2. [공통 파라미터](C5_Integrated_Pulsejet/shared/parameters.json)와 [단위·정의](C5_Integrated_Pulsejet/shared/SCHEMA_KO.md)를 확인합니다.
3. 위 표에서 모델·도면을 열고, 보고서의 계산·검증 판정과 대조합니다.
4. [미해결 항목과 다음 시험](C5_Integrated_Pulsejet/08_integration/UNRESOLVED_AND_TESTS_KO.md)을 확인합니다.

## 폴더 안내

| 폴더·파일 | 내용 |
| --- | --- |
| [C5_Integrated_Pulsejet/](C5_Integrated_Pulsejet/README_KO.md) | 최신 설계·모델·도면·계산·독립 검증 |
| [초기 개념 Blender](02_valved_concept.blend) | 이전 배치 설명 모델 · 아래 접힌 기록 참조 |
| [공통 모델 도구](../Shared/Blender/README_KO.md) | 초기 세 엔진의 단위·형상·재생성 안내 |

## 현재 자료의 상태

냉간 해석의 음향 에너지 게이트는 실패 상태입니다. 자립 연소·평균 추력·고온 수명은 입증하지 않았습니다. 밸브의 지정 변위는 운동·FSI 계산 결과가 아닙니다. 최신 C5/P5 모델 좌표는 **m**, 화면·도면 치수는 **mm**입니다. 아래 초기 개념 모델은 **mm** 좌표를 사용합니다. 서로 다른 버전의 치수를 섞지 마세요.

<details>
<summary>초기 개념 모델과 이전 검토 기록 펼치기</summary>

이 폴더에는 밸브식 펄스제트의 편집 가능한 Blender 모델과 치수·단면 이미지가 있습니다. **교육용 배치 모델이며 작동 엔진의 제작 확정 도면은 아닙니다.**

![밸브식 펄스제트 단면 미리보기](02_valved_concept_cutaway.png)

## 파일 안내

| 파일 | 용도 |
| --- | --- |
| [Blender 모델](02_valved_concept.blend) | 다운로드하여 Blender에서 열고 형상을 편집합니다. |
| [치수 이미지](02_valved_concept_dimension_sheet.png) | 외곽·주요 부품의 치수를 확인합니다. |
| [단면 이미지](02_valved_concept_cutaway.png) | 내부 구성과 부품 배치를 살펴봅니다. |

## 모델 설명과 치수

단위는 **mm**이며 Blender에서 1 모델 단위 = 0.001m = 1mm입니다.

흡입부에 분리 가능한 밸브 카세트를 표시합니다. 카세트는 위치와 조립 관계를 설명하는 상징적 형상이며, 리드 밸브의 크기·두께·작동 조건을 정의하지 않습니다. 관 중심선 길이 역시 음향 조율값이 아닙니다.

| 항목 | 개념 치수 |
|---|---:|
| 조립체 외곽 길이 × 폭 × 높이 | 1,100 × 200 × 240 |
| 챔버 외경 × 길이 | Ø110 × 260 |
| 배기관 외경 | Ø65 |
| 상징적 밸브 카세트 면 크기 | 120 × 120 |

[공통 치수 검사 기록](../Shared/Blender/dimensions_audit.json)은 저장 형상과 단위의 확인 기록입니다. 엔진 성능 시험 결과는 포함하지 않습니다. 관·외피·날개 등의 표시 두께는 형상 구분용입니다.

</details>
