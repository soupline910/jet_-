# Rocket Planer (jet_-)

터보제트·무밸브 펄스제트·밸브 펄스제트의 **Blender 모델, 도면, 설계 계산과 검토 기록**을 모은 저장소입니다. 아래에서 엔진을 선택하면 최신 자료부터 확인할 수 있습니다.

## 자료 인용

> soupline910 (2026). *Rocket Planer* (jet_-, 커밋 `16a580f`). GitHub. [설계 아카이브 고정본](https://github.com/soupline910/jet_-/tree/16a580f7f54305039e2f5fdc2c847fe2e20fd8dd).

[논문·보고서·시트별 인용 예시](Way-to-Thinking/Citation_KO.md)에서 원본 `rocket-planer`와 이 저장소의 커밋 대응, 표별 근거 파일, SHA-256을 확인할 수 있습니다. 환경 계측 시제품을 인용할 때는 [MP-P1 안내](MeasurementPrototype/README.md)를 사용하세요.

## 작업 기록과 재현 안내

- [Way-to-Thinking](Way-to-Thinking/README.md)에서 설계 선택의 근거, 판단이 바뀐 지점과 재현 순서를 확인할 수 있습니다.
- [C6 통합 검증](Shared/C6_Verification/README_KO.md), [C6 원시 케이스 복원](Shared/ReviewData/PostC5/README_KO.md), [무밸브 C7–C11](Way-to-Thinking/Repository_Archive_KO.md)이 후속 작업입니다.

## 엔진별 자료

| [Turbojet · 터보제트](Turbojet/README.md) | [Valveless · 무밸브 펄스제트](Valveless/README.md) | [Valved · 밸브 펄스제트](Valved/README.md) |
| :--- | :--- | :--- |
| <a href="Turbojet/README.md"><img src="Turbojet/C5_Integrated_Core/06_geometry/images/performance_candidate_cutaway.png" alt="터보제트 통합 코어 절개 미리보기" width="240"></a> | <a href="Valveless/README.md"><img src="Valveless/C5_Integrated_Pulsejet/06_geometry/images/acoustic_layout_open_presentation_cutaway.png" alt="무밸브 펄스제트 절개 미리보기" width="240"></a> | <a href="Valved/README.md"><img src="Valved/C5_Integrated_Pulsejet/06_geometry/images/acoustic_layout_lifted_presentation_cutaway.png" alt="밸브 펄스제트 절개 미리보기" width="240"></a> |
| 원심 압축기 → 디퓨저 → 연소실 | U형 관의 흡입·연소·배기 | 리드 밸브의 흡입·연소·배기 |
| **C5-R1.3** · 최소 변경 / 외형 확대 후보 | **P5-R1** · 최소 변경 / 음향 배치 후보 | **P5-R1** · 두 후보 / 밸브 두 상태 |
| [Blender·도면](Turbojet/C5_Integrated_Core/06_geometry/README_KO.md) · [보고서 PDF](Turbojet/C5_Integrated_Core/DESIGN_REVIEW_KO.pdf) | [Blender·도면](Valveless/C5_Integrated_Pulsejet/06_geometry/README_KO.md) · [보고서 PDF](Valveless/C5_Integrated_Pulsejet/DESIGN_REVIEW_KO.pdf) | [Blender·도면](Valved/C5_Integrated_Pulsejet/06_geometry/README_KO.md) · [보고서 PDF](Valved/C5_Integrated_Pulsejet/DESIGN_REVIEW_KO.pdf) |

각 엔진 README는 **모델 → 도면 → 보고서 → 계산·검증** 순서로 안내합니다. 미리보기의 축척은 서로 다릅니다. C5/P5 모델 좌표는 **m**, 도면 치수는 **mm**이며 초기 개념 모델은 **mm**입니다.

현재 자료는 조건부 설계·검토 후보입니다. 실제 작동·추력·고온 수명은 입증하지 않았으며, 실패한 해석과 미확정 조건은 각 보고서에 표시했습니다.

## Three.js 뷰어 — 별도 폴더

**[ThreeJS/ · 사용법과 다운로드](ThreeJS/README.md)** 에 통합 HTML, JavaScript 소스, GLB 자산, 빌드와 화면 검증을 모았습니다. [통합 뷰어 HTML](ThreeJS/dist/index.html)은 세 엔진을 같은 축척으로 비교합니다. GitHub에서 **Download raw file**로 내려받아 브라우저에서 여세요. 기존 C3 공기 경로 화면도 이 폴더에 있습니다.

## 폴더 구조

```text
Turbojet/         터보제트 모델 · 도면 · 계산 · 검토
Valveless/        무밸브 펄스제트 모델 · 도면 · 계산 · 검토
Valved/           밸브 펄스제트 모델 · 도면 · 계산 · 검토

ThreeJS/          통합 웹 뷰어 · 소스 · 빌드 · 화면 검증
Shared/           공통 모델 도구 · 원시 결과 묶음 · 저장소 검사
reference-cad/    참고용 STEP / DXF / 프레임
docs/            공통 제작 검토 · 출처 · 작업 기록
```

## 참고 자료와 재현

- **[공통 문서 안내](docs/README.md)** — 제작 검토, 참고 CAD, 초기 개념 모델과 출처.
- **[원시 해석 결과 복원](Shared/ReviewData/README_KO.md)** — GitHub 크기 제한에 맞춘 분할 압축 자료. `python Shared/ReviewData/restore_raw.py --restore`로 원래 경로에 복원합니다.
- **[파일 무결성 목록](SHA256SUMS)** — 저장소 최상위에서 `sha256sum -c SHA256SUMS`로 확인합니다.
- **[폴더 정리·링크·보존 검사](Shared/Repository/README_KO.md)** — 현재 경로와 이전 경로의 연결, 검증 결과.
