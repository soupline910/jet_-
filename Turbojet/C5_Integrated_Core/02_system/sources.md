# 통합 사이클 계산 근거

열람일 2026-10-21 UTC. NASA 사이트에 직접 네트워크 다운로드를 시도하지 않고 연결된 웹 검색/원문 도구로 아래 원문을 열었다. 원시 응답은 [sources/nasa_equations_tool_response.json](sources/nasa_equations_tool_response.json)에 보존했다. 교육용 기본식은 C3 형상, 효율, 회전수, 터빈 맵을 제공하지 않는다.

| ID | 1차 출처·열람 위치 | 사용 범위와 조건 |
|---|---|---|
| A-N1 | NASA Glenn, [Compressor–Turbine Matching](https://www.grc.nasa.gov/www/k-12/airplane/ctmatch.html), 본문 work equations 및 off-design 문단, 원문 도구 행 9–14 | 정상 같은 축의 일 균형과 압축/팽창 전압비–전온 관계. 이 계산에서는 연료 질량, 별도 cp, 누설/냉각, 기계효율, 보조동력을 추가한다. 특정 소형 엔진 효율의 근거로 쓰지 않음. |
| A-N2 | NASA Glenn, [Mass Flow Choking](https://www.grc.nasa.gov/www/k-12/airplane/mflchk.html), Eq.10, Eq.19, 목 유량 식, 원문 행 17, 33–36 | 완전기체·등엔트로피 유동의 압축성 질량유량과 M=1 용량 최대. 노즐은 수렴형만 취급. 터빈에서는 이 곡선의 모양을 미교정 유효면적 surrogate로만 사용하고 실제 NGV/터빈 맵과 구별. |
| A-N3 | NASA Glenn, [Thrust Equation](https://www1.grc.nasa.gov/beginners-guide-to-aeronautics/thrust-force/), General Thrust Equation, 원문 행 38–42 및 54–78 | 운동량·압력면적·흡입 ram drag. 고정 노즐이 유량을 제한한다는 연결 관계. 누설 제트의 반력/장착 간섭/배기 plume은 미계산. |
| A-L1 | [C2 사이클 보고서](../../C2_Engineering/02_cycle/report_KO.md), §2.1–§4 | 이전 PR2.5/ηc.72/ηt.75/TIT1100K, m≈.124kg/s는 가정 사례. C2 옛 station2→3은 디퓨저·복귀를 포함한 압축기 계통이고 신규 C 손실을 다시 빼지 않는다. 현재 성능 요구나 검증 맵으로 사용하지 않음. |
| A-L2 | [C2 연소·연료 보고서](../../C2_Engineering/04_combustion_fuel/report_KO.md), §1–§3 | 전압 손실과 구멍을 구동하는 국부 정압차, 라이너 냉각/별도 누설 장부 구별. |
| A-L3 | [C3 배기 부분 CFD](../../C3_Simulation/02_cfd/report_KO.md) | 지정 총상태에서 D102 말단 부분의 큰 통과용량이 나왔다는 기존 증거. 전체 엔진 매칭·공급능력의 근거로 사용하지 않음. |
| A-L4 | [C4 공기경로 검토](../../C4_Airflow_Review/README_KO.md), 치수와 남은 판단 | 20개 정적 경로 통과/최소 여유는 유량·맵·압손 검증이 아님. |

추가 열람 실패도 원시 응답에 남겼다. NASA `compproc.html`은 원문 도구에서 접근 오류였으므로 이 문서에 증거로 인용하지 않았다. 손실계수와 각 후보의 효율·슬립·터빈 유효면적은 별도 담당의 조건부 가정이며 위 NASA 식에서 가져온 실험값이라고 표기하지 않는다.
