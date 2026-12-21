# C5/P5 GitHub 게시와 통합 화면 검증

2026-10-23 사용자가 GitHub 커밋·게시와 기존 Turbojet Three.js에 두 펄스제트를 추가하도록 지시했다. 원래 C5 감사 문서의 로컬 전용·미커밋 기록은 그 이전의 상태다. 이번 작업은 원래 계산·Blender·GLB·문서의 바이트를 바꾸지 않고 게시 방식과 공통 화면을 추가했다. 별도 공개 Sites 배포는 수행하지 않았다.

## 게시 구성

- `Turbojet/C5_Integrated_Core/`: C5-R1.3 통합 코어 검토와 후보.
- `Valveless/C5_Integrated_Pulsejet/`, `Valved/C5_Integrated_Pulsejet/`: P5-R1 두 엔진 검토와 후보.
- `ThreeJS/dist/index.html`:25개 저장 GLB를 포함한 통합 Three.js 화면. 세 엔진을 평행이동만 하여 같은 축척에서 비교한다.
- `ThreeJS/dist/turbojet-c3.html`: 기존 C3 공기 경로 기능을 보존한 화면.
- `Shared/ReviewData/{Turbojet,Valveless,Valved}/`: 원래 경로별 SHA-256이 있는 원시 결과 분할 압축. 한 파일 최대32MiB. GitHub 한 번의 대용량 pack 전송 제한에 맞춰 원시 묶음을 두 커밋으로 나누어 먼저 전송했다. Git LFS를 사용하지 않았다.

압축 대상40,876개 파일, 원시5,860,561,930바이트, 압축2,701,138,315바이트다. 요약 `index.json`, 부분별 바이트·해시·원래 경로는 엔진별 `manifest.json`을 참조한다. 실패 사례와 로그를 포함한다. 각 C5의 나머지2,201개 파일은 원래 경로에 직접 게시한다. 세 C5 무결성 대상 총43,077개는 누락 없이 두 경로 중 하나에 속한다. C5 매니페스트 자체 세 파일도 원래 경로에 게시한다.

## 실제 검증과 한계

1. 원시 묶음을 원본과 다른 빈 폴더에 실제로 풀고 모든 파일을 해시 대조했다. `verification.json`에 결과와 검사 코드를 기록한다. 원래 C5 매니페스트도 세 엔진 모두 읽기 전용 검사에서 변경·누락·추가0개였다.
2. `check_publication.py`는 원본 매니페스트의 모든 파일이 직접 Git에 포함되었거나 원시 묶음에 포함되었는지 확인한다. `publication_coverage.json`은 그 실행 결과다.
3. `ThreeJS/tools/check_unified_viewer.py`는 실제 저장 HTML을 Chromium/WebGL로 연다.25개 모델의 크기·부품 수,40개 상태·뷰포트 검사, 엔진별 실제 GLB 다운로드3개, 실제 HTML 다운로드와 재개봉, 네트워크를 끈 뒤 전환, 기존 C3 공기 경로를 검사했다. 오류와 외부 런타임 요청은0개다. 세부 원시 결과는 `ThreeJS/validation/unified_browser_qa.json`에 있다.
4. 관리형 Chromium의 정책은 `file://`를 막는다. 다운로드 파일 재개봉은 루프백 HTTP로 했고, 그 뒤 오프라인 조작을 검사했다. 이 환경에서 파일 직접 열기를 시험했다고 주장하지 않는다.
5. 초기 UI 검사에서 Three.js의 캔버스 `data-engine` 속성과 일반 엔진 선택자가 충돌했다. 엔진 컨트롤을 `button[data-engine]`으로 한정하고 실제 포인터 선택이 유지되는 것을 확인했다. 이전 실패와 수정 근거는 `validation/unified_failed_attempts/screen_probe.json`에 남겼다. 모바일 이름표도 모델을 가리지 않는 별도 줄로 배치했다.

화면·파일 무결성 검증을 공력·연소·구조 성능 검증으로 해석하지 않는다. 펄스제트 음향 에너지 실패와 터보제트 맵 부족, 자립 운전·평균 추력·고온 수명의 근거 부족 판정은 그대로다. 과거30kg·15m/s·600초·50만원은 현재 승인된 합격 조건으로 다시 확정하지 않았다.

2026-10-23 저장소 정리 후 뷰어의 현재 경로는 최상위 `ThreeJS/`입니다. 초기 게시 커밋의 `Turbojet/ThreeJS/` 경로와 구별하며 아래 실행 명령은 현재 구조를 따릅니다.

## 재현

저장소 최상위에서 아래를 실행한다. 복원은 기존 파일이 원본 해시와 다르면 덮어쓰지 않는다.

```bash
sha256sum -c SHA256SUMS
python Shared/ReviewData/restore_raw.py --restore
python Turbojet/C5_Integrated_Core/08_integration/finalize_manifest.py --verify
python Valveless/C5_Integrated_Pulsejet/08_integration/finalize_manifest.py --verify
python Valved/C5_Integrated_Pulsejet/08_integration/finalize_manifest.py --verify
python Shared/ReviewData/check_publication.py
npm --prefix ThreeJS ci
npm --prefix ThreeJS run build
python ThreeJS/tools/check_unified_viewer.py --chromium /usr/bin/chromium
```

과거 HEAD 고정 보존 검사는 당시 감사의 기록이다. 게시 커밋 이후에는 HEAD가 바뀌므로 C5 파일의 변경 여부는 해당 불변 매니페스트로 대조한다. root `SHA256SUMS`는 실제 게시된 일반 파일·압축 묶음과 새 화면을 대상으로 갱신하며, 각 C5 내부 매니페스트는 변경하지 않는다.
