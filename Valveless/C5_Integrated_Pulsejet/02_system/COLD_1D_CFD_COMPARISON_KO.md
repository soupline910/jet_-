# 동일 냉간 보조 경계의 1D–CFD 이력 차이

현재 완료된 비교 **4/4건**. 이 표는 두 계산의 차이를 정량화하며 실험 검증·통합 엔진 검증을 뜻하지 않는다. `F 음향규모 에너지=FAIL`인 CFD는 파형이 비슷해도 검증된 수렴 해로 승인하지 않는다. PENDING은 아직 결과/독립 검산이 준비되지 않았다는 뜻이다. 기존 문턱을 바꾸거나 이 비교에 새 합격 문턱을 만들지 않았다.

공통 입력 `abb802ff587a17f38d548d365171625064bcc04f59b475b85d60a0306cccaafa`, 비교 코드 `0a0ac892c9af3802e35ffae2d478d7388fbdf61b4c13b09ef27c16b50439171d`. 주 A solver/명목 결과는 수정하지 않고 [compare_cold_cfd.py](compare_cold_cfd.py)가 완료된 B 원시 이력만 읽었다. 원시 비교 자료와 입력 파일 해시는 [comparison_results.json](cold_cfd_comparison/comparison_results.json), [표 CSV](cold_cfd_comparison/comparison_summary.csv)에 있다.

| CFD 경우 | 챔버 p′ 상대 L2 | 챔버 차이 RMS Pa | 흡입 ṁ′ 상대 L2 | 꼬리 ṁ′ 상대 L2 | F 음향규모 에너지 | 상태 |
|---|---|---|---|---|---|---|
| coarse | 11.2147% | 1.84345 | 40.3071% | 34.1202% | FAIL | 계산됨·F 에너지 FAIL |
| medium | 8.10103% | 1.33164 | 29.3283% | 19.1027% | FAIL | 계산됨·F 에너지 FAIL |
| fine | 6.96574% | 1.14502 | 24.6873% | 13.9684% | FAIL | 계산됨·F 에너지 FAIL |
| medium_half_dt | 8.40863% | 1.3822 | 30.4572% | 20.9299% | FAIL | 계산됨·F 에너지 FAIL |


| 경우 | p′ RMS CFD/1D−1 | 흡입 차이 RMS kg/s | 꼬리 차이 RMS kg/s | B 음향규모 에너지 잔차 |
|---|---|---|---|---|
| coarse | -0.190584% | 0.000115949 | 9.23594e-05 | 4.96693% |
| medium | 0.0606026% | 8.4367e-05 | 5.17087e-05 | 3.09704% |
| fine | 0.159446% | 7.10164e-05 | 3.78109e-05 | 1.76235% |
| medium_half_dt | 0.0364123% | 8.76148e-05 | 5.66546e-05 | 1.67794% |


![일치시킨 보조 경계의 실제 압력과 signed mass flow](cold_cfd_comparison/matched_histories.png)

A는 `root.cold_cfd.equivalent_network`의 zero end correction, zero radiation, zero momentum decay 보조 경우다. 주 모델의 방사·감쇠·밸브 포트·물리 U 굽힘 결과를 가져오지 않았다. Gaussian 최고100Pa, σ=.05m를 **챔버 밖을 포함한 전체 펴진 관 경로**에 넣고 Q′=0으로 시작한다. B와 같은 대기 정압 개방·냉간 이상기체·20ms다. CFD 2µs 경우는 A 2µs 이력, `medium_half_dt`는 A 1µs 이력과 비교한다.

챔버 압력은 펴진 좌표 s=0.25–0.55m의 전체 일정 반지름 원통 체적 평균 p′다. B의 중심점 probe를 체적 평균 대신 사용하지 않는다. A는 같은 원통 챔버 셀을 체적 가중 평균한다. 서로 다른 셀 배치에서 초기 평균의 작은 차이가 남더라도 이를 맞추기 위해 진폭을 조정하지 않는다.

B의 `inlet_net_out_kg_s`, `outlet_net_out_kg_s`는 각 입구의 외향 법선에 대한 **signed net face sum**이다. B 이력에는 이미 planar 5° wedge의 원형 등가 계수 `2π/sin(5°)=72.091466484`가 적용돼 있다. 여기서 다시 곱하지 않는다. 체적 평균 압력에는 이 계수가 상쇄된다. B의 흡입구 외향은 −s, 꼬리는 +s며 A도 챔버에서 각 입구로 나갈 때 양수이므로 추가 부호 반전이 없다. 무밸브 실제 모델의 두 입구가 +X를 향하는 사실과 펴진 경로의 ±s 표기를 혼동하지 않는다.

상대 L2는 `sqrt(∫(CFD−1D)²dt / ∫1D²dt)`이고 RMS 차이는 `sqrt(∫(CFD−1D)²dt / .02s)`다. 모든 상대값의 분모는 명시적으로 1D 보조 이력이다. 저장된 CFD 시각(50µs)에 A 이력을 선형 보간하고 시간 offset·진폭 fit·초기값 재정규화를 적용하지 않는다. `∫|net ṁ|dt`와 B의 면별 gross outward+inward는 같은 양이 아니므로 gross flux를 signed history 대신 넣지 않는다.

남는 차이에는 1D와 축대칭의 횡방향 압력/속도 및 급확대장, 유한 점성·열전도와 수치 소산, 서로 다른 공간/시간 이산화, 선형 `ρ₀Q′`와 B의 비선형 `ρU·Sf`가 함께 들어간다. 따라서 이 L2 차이를 특정 물리 손실이나 실험 오차로 단정하지 않는다. F의 에너지 검사 실패가 남으면 그 실패와 모델 차이를 함께 보고한다. 이 비교는 GCI·정확한 공진 주파수·자립 운전·평균 가스 교환·추력을 제공하지 않는다. 20ms 창의 다중모드 파형에서 정밀 모드/위상 fit을 하지 않았다.

다른 파일을 고치지 않고 다음을 다시 실행하면 준비된 네 경우를 모두 갱신한다. 완료 전에는 PENDING을 보존하며, `--require-complete`를 붙이면 네 비교가 준비되지 않았을 때 종료코드2를 반환한다.

```bash
python Valveless/C5_Integrated_Pulsejet/02_system/compare_cold_cfd.py --parameters Valveless/C5_Integrated_Pulsejet/shared/parameters.json --require-complete
```

[A 주 보고서](report_KO.md) · [B CFD](../03_gas_exchange/) · [F 독립 검산](../07_verification/).

부록 초기 저장 시도의 NumPy scope bool 직렬화 오류와 수정 전 코드는 [실패 기록](failed_runs/comparison_R0_numpy_scope_bool/failure_record.json)에 보존했다. 원본 이력이나 지표 계산식은 바꾸지 않고 scalar 저장을 고쳤으며, [독립 상수 신호 수치 fixture](cold_cfd_comparison/comparison_regressions.json)에서 L2 분모·RMS 및 null/저장을 확인했다.
