# 터보제트 C3 — 실제 오픈소스 시뮬레이터 시험

OpenFOAM·CalculiX·SciPy를 새로 내려받아 설치하고 실제 부분 모델을 계산했다. Blender에서는 원본의 연료 내강 국부 차폐를 발견하고, 원본을 보존한 최소 수정 파생본을 검증했다. **전체 엔진의 작동·30kg·약15m/s·600초·50만원 달성은 입증하지 않았다.**

먼저 [통합 결과 PDF](터보제트_C3_시뮬레이션_결과.pdf)와 [상세 Markdown](00_integration/시뮬레이션_결과_KO.md)을 읽는다.

| 폴더 | 대상 | 시작 파일 |
|---|---|---|
| 01_geometry | 저장 .blend 감사·기존 검사 누락·국부 수정 | [보고서](01_geometry/report_KO.md), [수정 Blender](01_geometry/corrected_variant/C3_local_fuel_clearance.blend) |
| 02_cfd | 실제 OpenFOAM6케이스·격자/보존/실패 기록 | [보고서](02_cfd/report_KO.md), [유량표](02_cfd/grid_results.csv), [압력·Mach장](02_cfd/figures/pressure_mach.png) |
| 03_structure | 실제 CalculiX 원심 원판·회귀·해석해 | [보고서](03_structure/report_KO.md), [요약표](03_structure/case_summary.csv), [응력장](03_structure/figures/c1_midplane_contour.png) |
| 04_dynamics | 실제 SciPy 차량 ODE·조건부 수요 | [보고서](04_dynamics/report_KO.md), [수치 검증](04_dynamics/verification.csv) |
| 05_validation | 독립 parser·독립 solver 재실행·범위 감사 | [보고서](05_validation/report_KO.md), [판정표](05_validation/validation_matrix.csv) |
| 00_integration | 독립 기준식·통합 담당의 추가 실재실행 | [재실행 기록](00_integration/smoke_reproduction.json) |

팀5명 모두 GPT-6.1-sol/max다. [공통 범위](SIMULATION_PLAN_KO.md), [팀 설정](TEAM_ROSTER.json)을 확인할 수 있다. 원본 C1/C2는 커밋 `4eded97`으로 고정해 감사했다. 새 `.blend`는 **연료 내강 간섭 한 곳만 고친 개념 파생본**이며, 날개 공력·실제 재질/회전수·베어링·연소/연료 제어가 완성된 모델이 아니다. 기존 C1 파일은 그대로 보존했다.

## 재현 환경과 명령

제공 절차는 Linux x86_64의 Python3.12, NumPy2.3.5, Matplotlib3.10.8, Blender4.3.2 환경에서 실행했다. GNU/Linux용 Debian 고정 패키지를 사용하며 다른 OS/ABI에서의 실행은 검증하지 않았다. 기존 NumPy·Matplotlib·Blender는 재사용했고 새로 설치했다고 주장하지 않는다. 상세 런타임/패키지 해시는 각 설치 기록을 따른다.

저장소 루트에서:

```bash
cd Turbojet/C3_Simulation
python reproduce.py --install --all
```

`--install`은 OpenFOAM·CalculiX를 이 폴더 아래에 로컬 추출하고, SciPy wheel을 전용 venv에 설치한다. 부모 Python에 NumPy·Matplotlib이 있어야 한다. 정확한 Python 의존성은 `04_dynamics/requirements.txt`를 따른다. 시스템 전역 패키지나 원본 Blender를 변경하지 않는다. 공식 다운로드 호스트에 대한 네트워크 접근과 Blender가 필요하다.

`--all`의 독립 감사에는 Debian 서명 Release와 일치하는 대형 Packages 인덱스가 필요하다. 간편본에서 생략한 이 파일은 코드가 고정 SHA256의 공식 by-hash 주소로 다시 다운로드하고 해시를 확인한다. 해당 과거 콘텐츠 주소에 접근할 수 없으면 이유와 함께 실패하며, 검증을 건너뛰어 통과시키지 않는다.

이미 설치한 도구로 짧은 실제 재현만 하려면:

```bash
python reproduce.py --smoke
```

이 명령은 원본의 **예상 실패**와 파생본의 통과를 다시 검사하고, 실제 OpenFOAM/CalculiX 한 케이스씩과 SciPy 수치 검증을 재실행한다. 전체재현은6 CFD·16 FEA 및 해석해/회귀·차량 수치검증을 생성한다. 계산 결과와 로그를 다시 쓰므로 편집한 입력/결과는 별도 보관한다. 소프트웨어를 다시 실행한 결과로 엔진의 물리 요구를 PASS로 바꾸지는 않는다.

독립 C3 폴더에서 실행할 경우 `--repo /저장소/경로`를 지정한다. `TURBOJET_REPO` 환경변수도 지원한다. 각 담당의 직접 실행 명령은 해당 보고서에 있다. 과거 JSON/로그의 `/workspace/...` 경로는 원래 실행의 provenance이며, 실행 소스의 필수 경로는 상대경로/인수로 처리한다.

## 파일 범위

다운로드 패키지는 입력 case·로그·최종/안정성 비교 fields·실제 FEA 출력·CSV/JSON·그림·수정 Blender·재현 소스를 제공한다. 설치 바이너리, 원본 deb/wheel, 가상환경, 중복 재실행 작업 폴더는 제외한다. 고정 URL/해시/설치 소스로 다시 확보한다. 배포 인덱스에 포함/제외 범위를 기록한다.

개별 담당의 artifact manifest와 reviewed-files 표는 **원래 세션에서 생성/열람한 파일의 증거**다. 배포본의 실제 파일 목록과 무결성 기준은 배포 인덱스와 최상위 `SHA256SUMS`다. 일부 재생성 가능한 저장 시점·캐시·서명검증용 대형 인덱스는 배포에서 생략할 수 있다. 재현 명령은 필요한 중간파일을 다시 생성한다.

## 핵심 한계

- C1 배기 CFD는 x551..650mm의 축대칭 복원 부분만 계산한다. 입구 총압/총온은 가정이며 압축기가 만들었다는 증거가 아니다.
- D33 비교형은 출구 원시 flux 불일치약4.9%와 격자 오차가 남는다. 1920셀 실패도 보존했다. 전체 엔진/추력 예측으로 쓰지 않는다.
- 뒤원판 FEA는 가상 탄성 물성의 단품이다. 입력 rpm은 허용rpm이 아니다. 실제 임펠러·터빈·열/피로/파열 검증이 아니다.
- 차량 ODE는 엔진 힘을 입력한 수요 측 모델이다. 원래 요구의 추력·연료 맵/시동/가속·실물600초 성능·원가가 자동으로 입증되지 않는다.
