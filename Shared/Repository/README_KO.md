# 저장소 탐색 구조와 보존 검사

[저장소 홈](../../README.md) · [Turbojet](../../Turbojet/README.md) · [Valveless](../../Valveless/README.md) · [Valved](../../Valved/README.md) · [Three.js](../../ThreeJS/README.md)

## 현재 구조

- 루트 README는 세 엔진의 최신 검토, Blender·도면·보고서로 안내합니다.
- 세 엔진 README는 같은 순서로 자료를 안내하며 초기 개념 설명은 접힌 기록에 남겼습니다.
- 통합 웹 뷰어·JavaScript·HTML·자산·빌드·화면 검증의 실제 위치는 최상위 `ThreeJS/`입니다.
- 이전 `Turbojet/ThreeJS/`에는 이동 안내와 Python GLB 검사 import 연결 코드만 있습니다. 과거 C5 재현 코드는 이 연결을 통해 현재 검사기를 사용합니다.
- C5/P5 안의 개별 뷰어는 당시 해시 검사의 대상이므로 검증 스냅샷으로 보존합니다. 일상적인 비교·새 화면 수정은 최상위 `ThreeJS/`를 사용합니다.

[파일 이동 대응표](file_relocations.json)에 이전·현재 경로와 각각의 SHA-256을 기록했습니다. GLB 바이트는 그대로이며 경로를 사용하는 빌드·검사 코드와 안내·화면 결과만 갱신했습니다.

## 변경하지 않은 자료

세 C5/P5의 원래 모델·계산·보고서·과학적 판정과 내부 `SHA256SUMS`를 변경하지 않습니다. 이전 게시 문서에 적힌 경로는 당시 이력입니다. 현재 실행 경로는 이 문서와 최상위 ThreeJS README를 사용하세요. 원시 압축 파일도 그대로 보존합니다.

[탐색·호환·보존 검사 결과](navigation_verification.json)는 실제 링크·이미지 대상, 이전 Python import, C5 파일 해시를 확인한 기록입니다. [뷰어 검사](../../ThreeJS/validation/unified_browser_qa.json)는 옮긴 위치에서 실행한 화면 검사입니다. 엔진 성능 검증을 추가한 작업은 아닙니다.

[최종 검토와 경로 수정 기록](review_KO.md)도 함께 확인할 수 있습니다.
