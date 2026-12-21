# C3 동역학 출처와 증거 범위

조회·실행일: 2026-10-21 UTC. 저장소 HEAD는 `4eded97eeffc05f18f5fb939c2ef2b85432d33b1`이다. 원본 저장소와 Git 상태는 쓰지 않았다. 로컬 원문별 SHA-256은 [local_sources.json](provenance/local_sources.json)에 있다.

| ID | 원문·공식 URL | 실제 확보·사용한 범위 |
|---|---|---|
| E1 | [SciPy 공식 프로젝트](https://scipy.org/), [소스 저장소](https://github.com/scipy/scipy) | 공개 수치해석 엔진의 식별. 이 모델의 엔진은 SciPy `solve_ivp`이며 공개 터보제트 맵 모델로 표현하지 않는다. |
| E2 | [SciPy 1.17.0 공식 PyPI JSON](https://pypi.org/pypi/scipy/1.17.0/json), [배포 목록](https://pypi.org/project/scipy/1.17.0/#files) | HTTPS로 공식 JSON 조회, `pip --index-url https://pypi.org/simple`로 공식 wheel 다운로드. 파일명·URL·업스트림 해시·로컬 해시·크기·설치 명령/종료코드·실제 import 경로를 `engine_install.json`에 보존했다. |
| E3 | [solve_ivp 공식 API](https://docs.scipy.org/doc/scipy/reference/generated/scipy.integrate.solve_ivp.html), [v1.17.0 ivp.py](https://github.com/scipy/scipy/blob/v1.17.0/scipy/integrate/_ivp/ivp.py), [rk.py](https://github.com/scipy/scipy/blob/v1.17.0/scipy/integrate/_ivp/rk.py) | 공식 wheel 안에 설치된 실제 Python 구현과 API docstring을 읽었다. `provenance/solve_ivp_docstring.txt`와 `installed_solver_sources.json`에 API 설명·소스 경로/해시를 기록했다. 웹 API 페이지 본문을 별도로 내려받았다는 주장은 하지 않는다. `RK45` 적응 시간적분·dense output·event와 교차검증용 `DOP853`을 실제 사용했다. |
| E4 | [SciPy LICENSE](https://github.com/scipy/scipy/blob/v1.17.0/LICENSE.txt) | 실제 내려받은 wheel에서 라이선스 원문을 추출해 `third_party/scipy_LICENSE.txt`로 보존했다. SciPy 본체는 BSD 3-Clause이며 wheel 내 포함 라이브러리들의 별도 고지도 이 원문에 있다. 자작 코드는 이 폴더의 MIT LICENSE를 따른다. |
| E5 | [NumPy 2.3.5](https://pypi.org/project/numpy/2.3.5/), [NumPy 공식 사이트](https://numpy.org/) | 기존 시스템 설치 2.3.5를 수치 배열용으로 재사용했다. 이 작업에서 NumPy wheel을 새로 설치했다고 주장하지 않는다. 버전은 실행 로그에 기록했다. |
| E6 | [Matplotlib 3.10.8](https://pypi.org/project/matplotlib/3.10.8/), [공식 사이트](https://matplotlib.org/) | 기존 시스템 설치 3.10.8로 PNG 3개를 실제 생성했다. 이 작업에서 Matplotlib wheel을 새로 설치했다고 주장하지 않는다. |
| L1 | `/workspace/rocket-planer/Turbojet/C2_Engineering/TEAM_BRIEF_KO.md` | 30kg, 평지, 15m/s 정도에서600초, 전체 예산50만원, DIY 압축기라는 요구와 공통 가정의 출처다. 속도 허용오차는 현재 미정이다. |
| L2 | `/workspace/rocket-planer/Turbojet/C2_Engineering/01_load/report_KO.md`, `results.json` | 예시 `ρ=1.225kg/m³, Crr=.02, CdA=.30m², g=9.81m/s²`와 정속47.22975N, 30초 균일가속 끝점62.22975N. 이 값들을 카트 실측값이나 실제 엔진 힘으로 취급하지 않는다. |
| L3 | `/workspace/rocket-planer/Turbojet/C2_Engineering/02_cycle/conditional_case_A.json` | 첫 유지점의 조건부 유량 `0.0024672156821779227kg/s`. 본 모델은 의뢰에 맞춰 반올림한 `.0024672kg/s`를600초 독립 정속 스냅샷의 질량대장에만 사용했다. 반올림 차이는600초에약9.409mg이다. 원문의 `map_matched=false`를 유지한다. |
| L4 | `/workspace/rocket-planer/Turbojet/C2_Engineering/02_cycle/interfaces.json` | 실제 RPM, 압축기·터빈 맵, 일치 운전점 등이 미정이라는 경계를 확인했다. 이 모델에 RPM이나 연료 명령을 출력하는 루프가 없다. |
| L5 | `/workspace/rocket-planer/Turbojet/C2_Engineering/06_controls_tests/report_KO.md` | 속도·기간·질량·환경·불확도·연속성 증거가 실제 판정에 필요하다. 이상적 요구힘 제공 모델을 실물 ECU/구동기 검증으로 바꾸지 않는다. |
| D1 | 자작 수학 유도, `verification.py` | 무저항 일정 F/m, 선형 항력, 2차 항력, 질량선형감소의 해석해를 직접 유도해 독립 비교했다. 외부 출처가 실차의 Crr/CdA/허용 바람/제어게인을 준 것으로 표현하지 않는다. |

외부 물리 공식의 배경 링크는 C2 L2의 `sources.md`에 정리된 [NASA 항력식](https://www1.grc.nasa.gov/beginners-guide-to-aeronautics/drag-equation/)과 [NASA 추력식](https://www1.grc.nasa.gov/beginners-guide-to-aeronautics/thrust-force/)이다. C3는 C2가 확보한 경계 정의를 사용했으며 이 두 페이지를 이번 작업에서 새로 읽었다고 주장하지 않는다.

이 폴더의 수치는 공기/연료 유량이나 실제 엔진 추력을 식별한 데이터가 아니다. 원본 C1 그림으로 항력면적·건조질량·회전수·엔진 맵을 추정하지 않았다.
