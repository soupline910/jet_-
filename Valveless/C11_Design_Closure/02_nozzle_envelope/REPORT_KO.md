# 국소 계량부 조건부 공급능력

Cantera3.2.0, `nasa_gas.yaml`의 C3H8 NASA7, 고정 조성·단상 이상기체를 사용한다. 반응·분무·공간 혼합·팁의 뜨거운 벽은 해석하지 않는다. C9의 공기 유량표에서 추정한 CdA를 프로판으로 이전하는 가정이 남는다.

입력 [inputs.json](inputs.json)의 p0/T0는 계량부 바로 앞 **절대 전압/전온**이며 조압기 표시압을 이 값으로 가정하지 않는다. pb는 지정한 국소 후압이다. 초크점은 `h0−h=a²/2`, 등엔트로피로 구하고 비초크 상태는 `s(T,pb)=s0`, `u=sqrt(2(h0−h))`, `G=ρu`를 쓴다. `pb>=p0`는 역류의 상태/조성/거동을 풀지 않았으므로 영역 밖으로 표시한다. 정방향0으로 강제해 안정화한 해가 아니다.

질량유량은 `CdA_air_transferred×G`다. 카탈로그 실제 오리피스 지름과 CdA를 구별하고 노즐/배관 지름으로 혼용하지 않는다. 480개 지정 조건은 엔진의 실제 운전 범위나 통계적 신뢰구간이 아니다. 수치 근 탐색이라 공간 격자나 CFD GCI를 주장하지 않는다.

[summary.json](results/summary.json), [capacity_envelope.csv](results/capacity_envelope.csv), [20개 상태](results/sonic_states.json), [작성자 검사](results/checks.json), [실행 정보](results/run_receipt.json), [물성 계수](results/property_model.json)를 제공한다. 정비열 가상 이상기체의 해석식과 음속점 질량flux 최대화 경로도 확인했다. 두 계산 경로는 같은 Cantera 물성을 공유하므로 물성 모델의 독립 검증이 아니다.

R0는 native SP 정밀도로 일부 비초크 상태가 선언된 엔트로피 기준을 넘었고 주 검사가 이를 빠뜨렸다. [보존본](history/r0/RETENTION.json)은 수정하지 않았다. R1에서는 동일 식과1e−10 엔트로피 기준을 유지하고 명시적 T 근을 구했다. R1 작성자821개 검사는 PASS다. 소스 해시·실험·모델 적용성은 독립 항목이며 [F 검토](../06_independent/REPORT_KO.md)를 따른다.

방법 근거: [Cantera3.2 공식 노즐 예제](https://cantera.org/3.2/examples/python/thermo/isentropic.html), [O’Keefe 기술자료](https://www.okeefecontrols.com/wp-content/uploads/TechBrief-GAS-FLOW-5.18.19.pdf) pp.1–3. 조회 응답은 [evidence](../07_release/evidence/)에 저장했다. 제조사 글의 수치/표준 상태 및 인쇄 오류 가능성을 이번 모델의 물성 상수로 무비판적으로 복사하지 않았다. 실제 프로판 교정·변동 Cd·압력파/열·계량부와 연소실의 피드백은 미검증이다.
