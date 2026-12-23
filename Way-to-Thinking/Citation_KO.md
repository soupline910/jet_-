# 자료 인용과 출처 확인

설계 아카이브의 서지 정보는 [CITATION.cff](../CITATION.cff)에 있다. 특정 표나 수치를 인용할 때는 아래에서 해당 파일의 고정 링크를 선택한다.

## 논문 참고문헌

외기 음향 연구처럼 대괄호로 번호를 매기는 문서에서는 자료를 처음 언급하는 순서에 맞춰 번호를 정한다. 기존 18개 항목 뒤에 설계 이력을 추가한다면 다음과 같이 쓸 수 있다.

> [19] soupline910. (2026). *Rocket Planer* (jet_-, 커밋 `16a580f`). GitHub. [GitHub 보관 범위와 복원](https://github.com/soupline910/jet_-/blob/16a580f7f54305039e2f5fdc2c847fe2e20fd8dd/Way-to-Thinking/Repository_Archive_KO.md). C6~C11의 보관 범위와 검증 이력.

외기 관측값, 센서 규격, 음향 모델은 각각의 원자료를 인용한다. 위 항목은 설계 이력을 본문에서 다룰 때 사용한다.

## 설계 보고서 참고문헌

기존 17개 항목 뒤에 원본과 보관본을 함께 표시하는 예시다.

> 18. soupline910 (2026). *Rocket Planer*. GitHub. [원본 rocket-planer, 커밋 1d511c7](https://github.com/soupline910/rocket-planer/tree/1d511c7839708625aa682d2ba7fa00c09746c577). [동일 자료 보관본 jet_-, 커밋 16a580f](https://github.com/soupline910/jet_-/tree/16a580f7f54305039e2f5fdc2c847fe2e20fd8dd).

### 본문과 표의 근거 파일

| 보고서 위치 | 고정된 자료 |
| --- | --- |
| 2.2절, 표 6 | [C6 비교 보고서](https://github.com/soupline910/jet_-/blob/16a580f7f54305039e2f5fdc2c847fe2e20fd8dd/Shared/C6_Verification/REPORT_KO.md) · [판정표](https://github.com/soupline910/jet_-/blob/16a580f7f54305039e2f5fdc2c847fe2e20fd8dd/Shared/C6_Verification/STATUS_TABLE_KO.md) · [재검토 기록](https://github.com/soupline910/jet_-/blob/16a580f7f54305039e2f5fdc2c847fe2e20fd8dd/Shared/C6_Verification/PULSE_RETRY_COMPARISON_KO.md) |
| 3장, 표 7~8 | [C7 기준 파일](https://github.com/soupline910/jet_-/blob/16a580f7f54305039e2f5fdc2c847fe2e20fd8dd/Valveless/C7_Fabrication/01_parameters/master.json) · [도면 23장](https://github.com/soupline910/jet_-/blob/16a580f7f54305039e2f5fdc2c847fe2e20fd8dd/Valveless/C7_Fabrication/03_drawings/C7_Valveless_Fabrication_Review_KO.pdf) · [계통 명세](https://github.com/soupline910/jet_-/blob/16a580f7f54305039e2f5fdc2c847fe2e20fd8dd/Valveless/C7_Fabrication/05_systems/SYSTEMS_SPEC_KO.md) |
| 4장, 표 9~11 | [C8 보고서](https://github.com/soupline910/jet_-/blob/16a580f7f54305039e2f5fdc2c847fe2e20fd8dd/Valveless/C8_Fuel_Injector/REPORT_KO.md) · [C9 보고서](https://github.com/soupline910/jet_-/blob/16a580f7f54305039e2f5fdc2c847fe2e20fd8dd/Valveless/C9_Component_Selection/REPORT_KO.md) |
| 5장, 표 12~13 | [C10 보고서](https://github.com/soupline910/jet_-/blob/16a580f7f54305039e2f5fdc2c847fe2e20fd8dd/Valveless/C10_Operating_Envelope/REPORT_KO.md) |
| 6장, 표 14~15 | [C11 보고서](https://github.com/soupline910/jet_-/blob/16a580f7f54305039e2f5fdc2c847fe2e20fd8dd/Valveless/C11_Design_Closure/REPORT_KO.md) |
| 7.1절, 부록 A | [보관 목록](https://github.com/soupline910/jet_-/blob/16a580f7f54305039e2f5fdc2c847fe2e20fd8dd/Way-to-Thinking/Repository_Archive_KO.md) · [게시 예외 대장](https://github.com/soupline910/jet_-/blob/16a580f7f54305039e2f5fdc2c847fe2e20fd8dd/Shared/ReviewData/PostC5/publication_exceptions.json) |

### 부록 A · 표 A-1 형식

| 자료 구분 | 파일 및 리소스 식별자 | 해시, 커밋 및 규모 | 비고 |
| --- | --- | --- | --- |
| 최초 인용본 | `soupline910/rocket-planer` | `1d511c7839708625aa682d2ba7fa00c09746c577` | 2026-12-20 |
| 설계 아카이브 보관본 | `soupline910/jet_-` | `16a580f7f54305039e2f5fdc2c847fe2e20fd8dd` | 2026-12-21 |
| 보관 목록 | `Way-to-Thinking/Repository_Archive_KO.md` | C6 48,373경로, C7~C11 합계 2,855행 | 단계별 목록에는 중복 참조가 있다. |
| C7 기준 파일 | `Valveless/C7_Fabrication/01_parameters/master.json` | SHA-256 `8ca402aa73bad6076f3a043d9ae8d182d15407c93b94ac2c8b6397743f480146` | C7-VL-MC-S15-R1 |
| C7 도면 | `Valveless/C7_Fabrication/03_drawings/C7_Valveless_Fabrication_Review_KO.pdf` | SHA-256 `4b63a77da641cfa0b009f615185baa9d74ff31238e9acb3d428d2c1d984c3d40` | 23장 |

두 커밋의 Git 트리 ID는 모두 `5d6ee89ae8fb3dd9f9288557baaa614ad07b094c`다. 두 시점의 파일 경로와 내용이 같으므로 기존 보고서에는 원본 커밋을 그대로 남길 수 있다. 이후 추가한 인용 안내와 MP-P1 문서는 위 두 커밋의 범위에서 제외된다.

## 환경 자료 시트

‘근거’ 탭의 두 열에 맞춘 표기다. [MP-P1 안내](../MeasurementPrototype/README.md)는 기록 개념과 관측 자료의 출처를 구분한다.

| 항목 | 내용 |
| --- | --- |
| 프로젝트의 시작점 | https://github.com/soupline910/jet_-/blob/main/MeasurementPrototype/README.md |
| 기존안과 이번 범위 | MP-P1의 온도·습도·기압 기록 개념을 참고했다. 기상과 대기질 수치는 각 관측망 자료를 사용했다. |

[저장소 홈](../README.md) · [작업 기록](README.md)
