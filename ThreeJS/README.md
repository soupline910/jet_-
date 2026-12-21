# 세 엔진 · Three.js 통합 비교 뷰어

**[통합 뷰어 HTML](dist/index.html)을 다운로드해 브라우저에서 연다.** GitHub의 파일 미리보기는 HTML을 실행하지 않으므로 파일 화면에서 **Download raw file**을 사용한다. 약 55MB이며 Three.js와 25개 GLB를 포함한다. WebGL 2가 필요하고, 모델 전환에 외부 서버나 CDN은 필요 없다.

![세 엔진 비교](validation/unified_desktop.png)

[저장소 홈](../README.md) · [Turbojet](../Turbojet/README.md) · [Valveless](../Valveless/README.md) · [Valved](../Valved/README.md)

## 읽고 조작하는 순서

1. 첫 화면은 Turbojet·Valveless·Valved를 같은 축척에서 나란히 보여준다. 좌표 단위는 m, 화면 치수는 mm다. 비교 배치에는 평행이동만 적용하며 메시 크기를 조절하지 않는다.
2. 엔진 탭으로 한 엔진을 확대한다. 각 엔진의 **설계 버전**은 서로 독립적으로 선택하고 비교 화면으로 돌아가도 유지된다.
3. **형상 구분**에서 표시용 절개·전체 물리 형상·전체 유체영역을 선택한다. Turbojet C3는 기존 절개만 있으므로 전체 형상·유체영역은 C5 후보를 선택해야 한다. 대체 표시가 발생하면 화면에 알린다.
4. Valved는 닫힘과 3mm 들어 올림을 선택한다. 이는 지정 변위의 정적 스냅샷이며 운동·FSI 결과가 아니다.
5. 드래그/핀치/휠로 살펴보고 부품을 클릭해 이름과 경계 상자 치수를 확인한다. **전체 맞춤·위에서·측면·초기화**로 카메라를 조절한다.
6. 다운로드할 엔진을 선택한 뒤 **선택 GLB**를 누르면 선택 버전·형상·밸브 상태의 저장된 GLB 바이트를 받는다. **통합 HTML**은 모든 모델을 포함한 독립 파일이다.

**[기존 Turbojet C3 공기 경로 화면](dist/turbojet-c3.html?view=airpath)** 은 별도 파일로 보존했다. 흡입구·연료 입구 확대, 공기 경로, 뒤판 화면 표시 스위치를 그대로 사용할 수 있다. 오프라인에서 두 화면 사이를 이동하려면 `dist/index.html`과 `dist/turbojet-c3.html`을 같은 폴더에 둔다.

## 모델과 근거

| 엔진 | 버전 및 모델 수 | 원본과 보고서 |
| --- | --- | --- |
| Turbojet | C3 절개 1개 + C5 최소 변경·성능 우선 후보 각 3개 =7개 | [C5 검토](../Turbojet/C5_Integrated_Core/README_KO.md) · [기존 C3](../Turbojet/C3_Simulation/README.md) |
| Valveless | P5 최소 변경·음향 배치 후보 각 3개 =6개 | [P5 검토](../Valveless/C5_Integrated_Pulsejet/README_KO.md) |
| Valved | P5 두 후보 × 밸브 두 상태 × 세 형상 =12개 | [P5 검토](../Valved/C5_Integrated_Pulsejet/README_KO.md) |

[엔진 카탈로그](assets/engine_catalog.json)에 각 GLB/BLEND의 정확한 경로·SHA-256·부품 수·미터 경계 상자와 원본 파라미터 해시를 남겼다. 새 빌드는 저장된 C5 매니페스트 해시와 파라미터 해시를 확인하고, 실제 브라우저에서도 부품 수와 크기를 대조한다. C3의 설명 화살표12개는 비교 화면에서 숨기고 물리 부품49개의 경계 상자를 쓴다. 기존 C3 GLB/BLEND는 그대로 보존한다.

C3 원본 Blender SHA-256: `bdf6aa250309b77f3f68e3e2fbf6dc84f057f31976bced4c83e860defb4cb900`.

## 다시 생성하고 검증하기

저장소 전체를 받은 뒤 다음을 실행한다. Node.js 24에서 검증했으며 Three.js 0.186.1 / esbuild 0.28.2를 lockfile로 고정한다.

```bash
cd ThreeJS
npm ci
npm run build
cd ..
python ThreeJS/tools/check_unified_viewer.py --chromium /usr/bin/chromium
```

검증 코드는 Python Playwright와 WebGL이 가능한 Chromium을 사용한다. 생성물은 `dist/`, 카탈로그는 `assets/engine_catalog.json`, 실행 결과와 실제 화면은 `validation/unified_*`다. [빌드 해시](dist/build_manifest.json)와 [브라우저 결과](validation/unified_browser_qa.json)를 확인한다. 기존 `validation/browser_qa.json` 및 C4 검증은 이전 버전의 기록이다.

시험 환경의 관리형 Chromium은 관리자 정책으로 `file://` 탐색을 막는다. 따라서 실제 다운로드한 HTML을 루프백 HTTP로 다시 열고 네트워크를 끈 뒤 엔진 전환을 검증했다. 파일 직접 열기는 이 환경에서 시험하지 못했다. 개인 브라우저에서도 파일 열기가 제한되면 `python -m http.server 8000 --directory ThreeJS/dist` 후 `http://localhost:8000`을 연다.

## 검증의 범위

이 뷰어는 저장된 형상의 표시·부품·단위·다운로드를 검사한다. 절개를 실제 개구나 CFD 경계로 사용하지 않으며 유체영역은 CFD 격자나 계산 유선이 아니다. C5 설계의 과학적 판정은 변경하지 않았다. 펄스제트 냉간 해석의 음향 에너지 게이트는 실패 상태이고 자립 연소·추력·고온 수명·과거30kg/15m/s/600초/50만원 목표 달성은 입증하지 않았다.

Three.js는 MIT 라이선스이며 [고지](dist/THREE_LICENSE.txt)와 번들에 저작권을 포함한다. 기존 공개 C3 사이트 주소는 이전 배포다. 이번 GitHub 게시가 그 별도 사이트를 자동 갱신하지는 않는다.

## 폴더 안내

| 폴더 | 내용 |
| --- | --- |
| `dist/` | 다운로드해 여는 통합 HTML·기존 C3 공기 경로 HTML·라이선스 |
| `src/` | 통합 화면과 기존 C3 화면의 JavaScript·HTML 소스 |
| `assets/` | 모델 카탈로그·C3 변환 GLB·공기 경로 데이터 |
| `tools/` | Blender 변환·GLB 검사·실제 브라우저 검사 |
| `validation/` | 화면 이미지·실행 결과·실패 기록 |

엔진별 C5 폴더의 `06_geometry/viewer/`는 당시 검증에 사용한 변경하지 않는 스냅샷입니다. 일상적인 모델 비교와 새 뷰어 수정은 이 최상위 폴더를 사용합니다. 이전 `Turbojet/ThreeJS/`에는 이동 안내와 과거 Python import용 연결 코드만 남겼습니다.
