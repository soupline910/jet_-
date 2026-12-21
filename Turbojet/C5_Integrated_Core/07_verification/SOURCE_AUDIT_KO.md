# 독립 원문·주장 감사

확인일: 2026-10-21 UTC. 원문 텍스트를 독립 검색/열람하고 `sources/`에 응답을 보존했다. 설계자가 인용했다는 사실만으로 승인하지 않았다. PDF의 쪽은 `PDF 순서 / 본문 인쇄쪽 또는 슬라이드 번호`를 함께 쓴다. NASA HTML은 쪽 번호가 없어 절 제목으로 특정한다. 원문 텍스트를 확보한 것과 그림의 치수·곡선을 직접 판독한 것은 구별한다.

| 원자료·정확한 위치 | 확인 내용 | C5에 허용되는 사용 / 지지하지 않는 주장 |
|---|---|---|
| [HECC 20230008978, 정확한 42쪽 발표 PDF](https://ntrs.nasa.gov/api/citations/20230008978/downloads/TE2023%20-%20HECC%20Facility%20%26%20Transition%20Duct_Final.pdf), PDF 11/슬라이드11; 16/슬라이드16; 26/슬라이드26; 41/슬라이드41 | 임펠러 PR5.1와 전체 단 PR4.55가 별도 지표다. 입구형상별 비교와 tip-clearance 효과의 기계별 차이를 다룬다. | 임펠러/전체 단의 경계 구별 및 간극·입구·시험점 관리의 근거다. D140/160 코어에 PR·효율·운전 RPM을 이전할 수 없다. 표의 값은 C5 측정값이 아니다. |
| [CC3 20140009583, NASA/TM—2013-216566](https://ntrs.nasa.gov/api/citations/20140009583/downloads/20140009583.pdf), PDF8/인쇄p4 Table1 및 실험 설명 | RTE=215.5mm, 21,789rpm, 설계 입구 보정유량4.54kg/s의 다른 시험체다. 출구 rake 계측치로 산술평균 성능을 계산한다. | 기준시험체를 특정하는 자료다. C5의 질량가중 전상태와 직접 동일한 평균이라고 할 수 없다. |
| 같은 CC3, PDF9/인쇄p5; PDF10/인쇄p6; PDF11/인쇄p7 Fig8; PDF14/인쇄p10 | noSlip·단열·입구 프로파일·radial-equilibrium 출구를 사용했다. 원주 면적평균 후 rake 반경위치 산술평균으로 계측에 맞췄다. 난류모델에 따른 차이가 선택 격자효과보다 컸으며 stall까지 계산하지 않았다. | 경계·평균법·모델형식 민감도를 보고해야 한다는 근거다. “더 많은 격자/작은 잔차면 정확” 또는 C5 서지여유 검증을 지지하지 않는다. |
| [NASA Verification Assessment](https://www.grc.nasa.gov/www/wind/valid/tutorial/verassess.html), Verification / Verification Assessment Process | 구현 검증과 계산 오차평가를 구분한다. 반복·일관성·공간/시간 수렴과 정확한 비교해 검사를 요구한다. 다수 코드의 합의 자체는 검증이 아니다. | F의 코드/원시 재계산은 이 중 제한된 검증이다. 실험적 validation이나 모델 충분성으로 승격하지 않는다. |
| [NASA Spatial (Grid) Convergence](https://www.grc.nasa.gov/www/wind/valid/tutorial/spatconv.html), Grid Considerations / Order / Asymptotic Range / GCI / Example | 같은 격자 생성 특성을 유지한다. 최소 r≥1.1를 제시하며, GCI는 2격자도 가능하지만 차수와 점근영역 확인에 3격자를 권한다. 3개 이상 Fs=1.25, 2개 Fs=3이다. | C5의 더 엄격한 r>1.3/3격자 게이트는 지역 선별 규칙이다. 마지막 두 격자의 상대차만으로 오차대를 주장하지 않는다. 축대칭에서는 미해상 둘레방향을 유효 차원에 기계적으로 넣지 않는다. |

공식 페이지에서 추출한 NASA 공간수렴 예제의 세 값으로 `verify_nasa_gci_example.py`가 차수·외삽·GCI를 독립 재계산한다. 이 예제 통과는 C5 격자의 점근영역을 입증하지 않는다. 실제 C5의 서로 다른 r에서는 상수 r용 차수식을 그대로 사용할 수 없다.

HECC의 `20230008978.pdf`라는 추정 URL은 실패했고, NTRS의 실제 다운로드 링크로 본문을 확보했다. Firecrawl 요청은 크레딧 부족으로 실행되지 않았고 재시도하지 않았다. Exa와 공식 웹 열람으로 원문을 확보했다. 잘못된 URL/도구 오류·초록만 확보한 응답을 본문 검토 완료로 계산하지 않는다. 웹 도구의 PDF screenshot 응답은 실제 이미지 픽셀을 반환하지 않았으므로 그림의 세부 치수/곡선을 직접 시각 판독했다고 주장하지 않는다.

HECC 데이터 아카이브 전체의 좌표·교정·시험 원시자료를 독립 다운로드/비교하지 않았다. 현재 새 블레이드 loft를 NASA 실측 블레이드나 축소 검증품으로 부르는 것은 근거 부족이다. source-backed 원리와 설계자가 정한 계수/치수를 별개로 유지한다.
