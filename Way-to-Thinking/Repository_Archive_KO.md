# GitHub 보관 범위와 복원

작업 시작 시 로컬 `main`과 GitHub 기본 브랜치의 HEAD는 모두 `4074f119b0a5ab248ac49bd7eab3a0234c9f9a41`이었다. 기존 세 엔진, Three.js와 C5 원시 자료가 이미 GitHub에 있었다. 세 엔진의 C6와 무밸브 C7–C11은 로컬에 있었다. 기준 자료의 결론과 수치 판정은 각 당시 기록에서 읽는다.

| 자료 | GitHub에서 열 경로 | 재현에 필요한 자료 |
| --- | --- | --- |
| 기준 작업과 C5/P5 | [Turbojet](../Turbojet/README.md), [Valved](../Valved/README.md), [Valveless](../Valveless/README.md) | [기존 C5 원시 자료 복원](../Shared/ReviewData/README_KO.md) |
| C6 | [공통 색인](../Shared/C6_Verification/README_KO.md), [Turbojet](../Turbojet/C6_Verification/REPORT_KO.md), [Valved](../Valved/C6_Verification/REPORT_KO.md), [Valveless](../Valveless/C6_Verification/REPORT_KO.md) | [분할 케이스와 검사·복원 프로그램](../Shared/ReviewData/PostC5/README_KO.md) |
| Valveless C7–C11 | [C7](../Valveless/C7_Fabrication/README_KO.md), [C8](../Valveless/C8_Fuel_Injector/README.md), [C9](../Valveless/C9_Component_Selection/README_KO.md), [C10](../Valveless/C10_Operating_Envelope/README_KO.md), [C11](../Valveless/C11_Design_Closure/README_KO.md) | 단계별 코드·보고서·입력/결과와 배포 색인 |
| 3D 보기 | [Three.js](../ThreeJS/README.md) | 뷰어 빌드 및 별도 HTML |

밸브식·무밸브 C6 케이스는 원래 파일 45,933개와 100 MiB를 넘는 공통 solver 로그 네 개를 저장소의 기존 방식과 같이 분할 보관했다. 보고서나 코드를 읽을 때는 복원이 필요 없다. 케이스를 다룰 때는 복원 프로그램으로 조각·결합본·원래 경로별 해시를 검사한다. C7–C11은 자료를 각각의 원래 경로에 둬서 보고서에서 해당 코드나 파일로 이동할 수 있다.

C8·C10의 도구 오류 JSON 두 개에서 계정별 결제 링크를 가렸다. 링크가 든 중복 ZIP 세 개는 로컬에 남겼다. 내용은 각 단계의 파일에서 볼 수 있다. 과거 목록과 영수증에는 당시 바이트의 해시가 남아 있으므로 두 JSON의 게시 사본에는 예외 대장의 해시를 적용한다. 중간 복구 폴더, 프로그램 캐시, 프로세스 잠금 파일은 보관 범위에서 제외했다. [게시 예외 대장](../Shared/ReviewData/PostC5/publication_exceptions.json)

루트 `SHA256SUMS`에는 기존 범위와 현재 루트 README의 해시가 있다. C6 및 C7–C11은 각 단계의 원래 매니페스트를 사용한다. 원본 보존 감사를 다시 읽을 때는 당시 HEAD와 파일 메타데이터를 사용한 과거 기록임을 확인한다.

## 이번 보관에서 확인한 것

- C6은 당시 매니페스트 48,373개 경로를 직접 파일과 분할 아카이브에 대조했다. 빈 경로에 케이스 45,933개와 로그 4개를 풀어 경로·크기·SHA-256을 검사했다.
- C7–C11 원래 매니페스트를 단계별로 대조했다. C7 487개, C8 535개, C9 666개, C10 1,052개, C11 115개 행을 확인했다. 같은 참조 파일이 여러 단계에 포함될 수 있다. C8과 C10의 도구 오류 JSON은 위의 예외 대장에서 차이를 확인했다.

이 검사는 보관된 내용의 무결성과 일부 작업의 재현을 확인한다. 엔진 단계의 수치 계산 실행 결과와 실물 검증 상태는 각 단계의 보고서에 기록되어 있다.
