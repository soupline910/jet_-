# C8 독립 검산 재현

판정·범위는 [REPORT_KO.md](REPORT_KO.md), 발견사항은 [findings.json](findings.json)을 따른다. 주 계산 함수를 import하지 않으며 입력·원시 결과·공유 물성 모델에 대한 해시를 결과에 저장한다. Python 환경은 `/workspace/.venvs/rocket-c8`다. 무거운 계산은 총괄 직렬 실행 계획을 따른다.

```bash
cd /workspace/rocket-planer/Valveless/C8_Fuel_Injector
/workspace/.venvs/rocket-c8/bin/python 06_independent/review_thermochemistry.py --results /workspace/rocket-planer/Valveless/C8_Fuel_Injector/03_thermochemistry/results/campaign_r1 --output /workspace/rocket-planer/Valveless/C8_Fuel_Injector/06_independent/raw/thermo_campaign_audit.json --solve-selected
/workspace/.venvs/rocket-c8/bin/python 06_independent/review_feed.py --results /workspace/rocket-planer/Valveless/C8_Fuel_Injector/04_feed_dynamics/results_r1 --output /workspace/rocket-planer/Valveless/C8_Fuel_Injector/06_independent/raw/feed_campaign_audit.json --solve-selected
/workspace/.venvs/rocket-c8/bin/python 06_independent/audit_sources.py --thermo-results /workspace/rocket-planer/Valveless/C8_Fuel_Injector/03_thermochemistry/results/campaign_r1 --output /workspace/rocket-planer/Valveless/C8_Fuel_Injector/06_independent/raw/source_audit_campaign.json
/workspace/.venvs/rocket-c8/bin/python 06_independent/audit_phase_mixture.py
/workspace/.venvs/rocket-c8/bin/python 06_independent/audit_lineage.py
```

실행된 코드·출력의 정확한 체크포인트는 기존 영수증 해시를 따른다. 새 재현은 실행 시간과 코드/입력 리비전이 다르면 새 경로로 보존한다. 원시 감사 JSON의 `pass`는 해당 수치/출처 범위에만 적용하며 엔진 실험 합격 값이 아니다.
