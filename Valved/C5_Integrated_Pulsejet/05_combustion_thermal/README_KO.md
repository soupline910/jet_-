# C5 밸브식 연소·연료·열

[검토 보고서](report_KO.md) · [현재 통합 상태/이전 경계](CURRENT_STATUS_KO.md) · [입력 출처/미정값](INPUT_PROVENANCE_KO.md) · [1차 문헌](sources/SOURCES_KO.md) · [수치 사전 기준](NUMERICAL_PLAN_KO.md)

실제 연료/노즐·연소 위상·가스교환·국부 금속온도·용접/리드 열간 수명은 미검증이다. 외부 조화 열원과 가정 벽 경계에 대한 재현 가능한 수치 장부이며 작동 승인 자료가 아니다. 현재 연료 stub의 외부 냉간 캡은 닫힌 물리 경계다.

```bash
python combustion_thermal_model.py --parameters ../shared/parameters.json --acoustic-dir ../02_system/results --acoustic-code ../02_system/acoustic_network.py --out results > run.log
python build_report.py
```

| 산출물 | 범위 |
|---|---|
| [chemical_energy_scenarios.csv](results/chemical_energy_scenarios.csv) | 243개 화학/미연소/외부열/현열 장부;실제 유량 아님 |
| [thermal_scenarios.csv](results/thermal_scenarios.csv) | 729개 원통 벽 전도·대류·복사·단열 시나리오 |
| [thermal_source_budget_screen.csv](results/thermal_source_budget_screen.csv) | 6561개 독립 열/화학 경계의 양립 필요조건;음수 보존 |
| [A_heat_source_replay.json](results/A_heat_source_replay.json) | A 원시 q′·p′의 소스 열과 정확한 midpoint 음향 일 재계산 |
| [bulk_residence_scenarios.csv](results/bulk_residence_scenarios.csv) · [evaporation_scenarios.csv](results/evaporation_scenarios.csv) | 선택한 통과유량·D²/K;실제 체류/분무시간 null |
| [delay_phase_scenarios.csv](results/delay_phase_scenarios.csv) | 유한 지연과 Rayleigh 상관;화염 피드백 아님 |
| [thermal_penetration_reference.csv](results/thermal_penetration_reference.csv) | 상수 벽/제조사 참고온도 리드의 확산 대리 |
| [경로·해시 회귀검사](results/portability_check.json) | 코드와 출력의 분리 경로·기존 기본 경로·의도한 SHA 불일치 거부 |
| [실행 해시](results/run_manifest.json) · [원시 입력](results/inputs_snapshot.json) · [실행 로그](run.log) | 동결 shared·코드·출력 추적 |

권위 shared SHA-256:`d630e9327610a5fa5f3f35a21a99c85a76565dac515d06cd6e14ccb84904b959`. 모델은 표준 Python,그림/보고서 생성에는 Matplotlib을 사용한다. 과거30 kg/15 m/s/600 s/50만원은 현재 수용기준이 아니다.
