# 열역학·기화 계산 재현

이 모듈은 순수 프로판, 순수 n-부탄, 순수 에탄올, 순수 n-도데케인 및 순수 메탄을 동일한 열역학 기준으로 비교한다. 계산 범위는 CoolProp HEOS 평형 물성과 Cantera의 **반응식 0개인 이상기체 HP 평형**이다. C7의 U형 유로, 연소 반응 속도, 분무, 시동, 자율 진동, 추력 또는 600초 운전을 모사하지 않는다. 기존 C7 파일을 수정하지 않는다.

`inputs.json` 및 `gates.json`은 첫 수치 실행 전에 총괄이 해시와 함께 동결한다. `run_thermochemistry.py`는 두 입력과 자기 파일 해시, 라이브러리 버전, 실제 사용한 NASA7 계수와 종 목록, 원문 데이터·CoolProp 유체 JSON을 각 실행 폴더에 보관한다. 이전 실행 폴더를 덮어쓰지 않는다.

설치 환경은 `/workspace/.venvs/rocket-c8`이며 Cantera 3.2.0, CoolProp 7.2.0을 사용한다. 병렬 실행하지 않고 총괄 자원 감시기로 실행한다. 저장소 루트를 기준으로 한 명령은 다음과 같다. 작업 ID와 출력 폴더가 이미 존재하면 새 ID/폴더를 사용한다.

```bash
cd /workspace/rocket-planer/Valveless/C8_Fuel_Injector
python 07_release/run_job.py --seconds 180 thermo_pilot_reproduction -- /workspace/.venvs/rocket-c8/bin/python 03_thermochemistry/run_thermochemistry.py --mode pilot --output 03_thermochemistry/results/pilot_reproduction
python 07_release/run_job.py --seconds 1800 thermo_campaign_reproduction -- /workspace/.venvs/rocket-c8/bin/python 03_thermochemistry/run_thermochemistry.py --mode campaign --output 03_thermochemistry/results/campaign_reproduction
```

총괄의 최초 pilot 검토 후에 campaign을 실행한다. 감시기는 BLAS/OpenMP 스레드를 1개로 제한하며 전체 cgroup 메모리, 디스크 여유 및 시간 제한을 확인한다. 수치 실패는 출력·로그를 보존하고 코드 2로 종료한다. 이원 혼합물 VLE 미지원은 별도 상태에 보존하고 주 연료 계산을 계속한다.

최종 실제 실행은 `results/campaign_r1`이며, `results/pilot`에 최초 Gibbs 초기화 실패, `results/expanded_seed_diagnostic.json`에 원인 재현, `results/pilot_r1`에 수정 pilot을 보관했다. 초기화 변경은 `SEED_POLICY_R1.json`을 따른다. 기존 입력·코드는 `history/`에 있다. 저장 원자료에서 보고서·그림만 다시 만드는 명령은 다음과 같다.

```bash
/workspace/.venvs/rocket-c8/bin/python 03_thermochemistry/render_figures.py --results 03_thermochemistry/results/campaign_r1
/workspace/.venvs/rocket-c8/bin/python 03_thermochemistry/build_report.py --results 03_thermochemistry/results/campaign_r1
/workspace/.venvs/rocket-c8/bin/python 03_thermochemistry/inspect_data_provenance.py
```

원래 실행 폴더의 그림은 수치 실행 당시 출력으로 보존한다. 보고서의 `report_figures/` 그림은 같은 원자료에서 제목 잘림을 수정해 다시 렌더링한 것이다. 수치 원자료나 동결 계산 코드는 바꾸지 않았다.

마지막 명령은 설치 라이브러리 해시·이원 상호작용 파라미터를 읽고, 기상 공급 모델의 상 한계 확인용 프로판/n-부탄 포화압 300 K 두 점만 계산한다. `gas_phase_limits_300K.json`에서 n-부탄 3 bar/300 K를 안정한 순수 증기 저장 상태로 취급할 수 없음을 확인한다. 대규모 재계산이나 용기 과도 계산은 아니다.

발열량 참조는 모두 300 K, 101325 Pa다. 도데케인 연료 NASA7 계수의 유효 하한 300 K 때문에 표준 298.15 K 발열량으로 표시하지 않는다. 초기 연료는 300 K, 공기만 300/450/600 K로 바꾼다. 공기는 O₂:N₂=1:3.76 몰비의 단순 건조 공기이며 아르곤·수분을 포함하지 않는다. 압력 0.8/1.0/1.2 bar, 당량비 0.7/0.85/1.0/1.15/1.3은 공통 선별 격자이지 측정된 엔진 운전점이나 공급 설정이 아니다.

에탄올·도데케인의 초기 액체 엔탈피는 `NASA 이상기체 h + CoolProp(동일 온도의 액체 h − 이상기체 h)`의 **몰 기준 차이**로 계산한다. CoolProp의 절대 엔탈피를 NASA 절대 엔탈피에 더하지 않는다. CoolProp의 J/mol 차이를 J/kmol로 바꾼 뒤 Cantera 분자량으로 질량 기준을 얻는다. 액체 참조 압력은 101325 Pa이며 펌프 일·열손실은 포함하지 않는다. 프로판·n-부탄·메탄은 이상기체 연료 입구 기준이다. 저장 용기의 기화 부담은 별도의 포화 잠열로 제시하며 소비 유량·전열 면적·용기 재고 없이 600초 공급 가능 여부로 바꾸지 않는다.

원자료는 `equilibrium_states.jsonl`에 모든 초기/최종 질량·몰분율, 1 kg 입력 기준 종 몰수, 원소량, 초기 엔탈피 항목과 최종 TP/h를 보관한다. `models_metadata.json`의 NASA7 계수·분자량·원소 구성·참조 압력으로 작성자 함수를 가져오지 않고 다시 계산할 수 있다. `equilibrium_summary.csv`, `sensitivity_comparison.csv`, `property_checks.json`, `run_receipt.json`은 요약과 사전 기준 판정이다.

주 종 목록, 확장 CHON 기체 종 목록, Gibbs/VCS 해법 및 허용오차 1e−9/1e−11의 민감도를 비교한다. 확장 목록에도 고체 탄소·그을음과 액상 생성물은 없으므로 특히 연료 과농 조건에서 실물 배출·침적을 예측하지 않는다. 온도 최댓값을 연료의 성능 순위로 해석하지 않는다.

순수 n-부탄은 시판 혼합 LPG가 아니다. 프로판/n-부탄 이원 VLE 16점은 조성을 임의로 정한 민감도다. 주어진 액체 x에서의 bubble 압력·증기 y와, 별도로 동일 숫자의 증기 z에서의 dew 압력·액체 x를 구별한다. 상업용 이소부탄/펜탄·실제 로트 조성·인출에 따른 조성 변화·용기 냉각은 포함하지 않는다. 도데케인도 등유의 실제 조성·증류·유동점·그을음을 대체하지 않는다.
