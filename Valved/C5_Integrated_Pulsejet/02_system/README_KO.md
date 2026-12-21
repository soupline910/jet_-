# 연결 음향 계통 — 조건부 수치 검토

[보고서](report_KO.md) · [사전 수치 문턱](NUMERICAL_GATES_KO.md) ·
[근거](sources.md) · [공통 입력](../shared/parameters.json)

[일치시킨 냉간 1D–CFD 이력 차이](COLD_1D_CFD_COMPARISON_KO.md)는 주 모델과 구분한
zero end/radiation/loss 보조 경우만 비교한다. CFD 완료 후
`bash Valved/C5_Integrated_Pulsejet/02_system/compare_cold_cfd.sh --require-complete`로 갱신한다.

분포 챔버–흡입 분기–꼬리 분기를 **하나의** 유한체적 선형 음향계로 연결한다.
실제 실행한 냉간 과도장과 수동 에너지/질량 장부를 저장한다. 밸브식의 고정 개방과
물리 시트 하류면 강체 폐쇄(19.25mm 하류 포켓 포함)는 서로 다른 조건부 경계다. 이동 리드·열간 반응유동·평균 가스
교환·추력·자립 운전은 이 모델로 입증하지 않는다.

저장소 루트에서 아래를 실행한다. 엔진별 `run.sh`는 자기 폴더의 공통 입력만 읽는다.

```bash
bash Valveless/C5_Integrated_Pulsejet/02_system/run.sh
bash Valved/C5_Integrated_Pulsejet/02_system/run.sh
```

Python 3, NumPy, SciPy가 계산에 필요하며 Matplotlib은 그림 생성에 필요하다.

- `results/results.json`: 입력/코드 해시, 모든 명목 경우·수치 문턱·한계.
- `results/case_summary.csv`, `sensitivities.csv`, `refinement.csv`: 비교와 불확실성 원시 숫자.
- `results/<candidate>__<boundary>.npz`: 매 스텝 모든 셀 p′, 모든 면 Q′와 C/M/R/B.
- 같은 이름 `.csv`: 물리 관측면 p′/Q′, 에너지·질량·압력일·역류 이력.
- `*__mesh.json`: 셀 체적, 반셀 관성, 입사 연결, 저항, 외부 끝 관성.
- `*__forced.csv`: 외부 지정 열방출 과도장과 정확한 midpoint p/q/Δt/일.
- `rayleigh_prescribed_phase.csv`: 별도의 지정 모드·열방출 상대위상 민감도. 화염응답 함수가 아니다.
- `*__ambient_mouth_CFD_comparator.csv`: B의 대기 정압 개방 경계와 일치시키기 위해
  끝 관성·방사저항을 제거한 별도 냉간 비교. 주 모델/물리 형상과 차이는 보고서 참조.
- `analytic_verification.json`, `failures.json`, `run_manifest.json`: 선행 방정식 검사·실패·정확한 재현 기록.

NPZ의 p′는 절대 정압 p₀에 대한 미소 변동이며, Q′는 챔버에서 각 입구 바깥으로
향할 때 양수인 음향 **체적** 유량이다. `ρ₀Q′`도 평균 엔진 질량 유량이 아니다.
유한 길이 초기 펄스의 비영 시간평균을 지속되는 흡입/배출로 해석하지 않는다.
F의 독립 검산은 [07_verification](../07_verification/)에서 확인한다.
