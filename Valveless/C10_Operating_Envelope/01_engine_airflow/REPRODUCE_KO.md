# A01 R0 저장 결과와 재현 절차

재개 시 수행한 작업은 동결 파일 해시 확인, 저장 CSV/JSON의 가벼운 산술 감사와 보고서 작성이다. `acoustic_study.py`를 import하거나 다시 실행하지 않았다. 기존 `pilot_r0`와 `campaign_r0`는 총괄이 완료한 원시 결과이며 수정하지 않았다.

## 자료 위치

| 자료 | 위치 |
|---|---|
| 명목 형상 사본 | `inputs/master_nominal_snapshot.json` |
| 공통 입력 사본 | `inputs/common_parameters_snapshot.json` |
| 온도/끝 관성/근 탐색 입력 | `inputs/model_inputs.json` |
| 계산 전 수치/식별성/적용성 게이트 | `inputs/gates_prerun.json` |
| 코드·입력·출처 동결 해시와 원본 명령 | `PRERUN_FREEZE_R0.json` |
| 1차 구현 | `code/acoustic_study.py` |
| 원시 결과 | `results/pilot_r0/`, `results/campaign_r0/` |
| 출처 원장·보존 응답 | `sources/SOURCE_LEDGER.json`, `sources/raw/*.json` |
| 재개 후 출처 범위 보정 | `sources/SOURCE_AUDIT_R0.json` |
| 재개 후 저장 수치·해시 감사 | `NUMERICAL_AUDIT_R0.json` |
| 한국어 해석·판정 | `REPORT_KO.md` |

각 결과 디렉터리에는 `geometry_segments.csv`, `analytic_checks.csv`, `modes.csv`, `convergence.csv`, `mode_shapes.csv`, `mean_pressure_scaling.csv`, `inputs_frozen.json`, `gates_frozen.json`, `gates.json`, `summary.json`, `run_manifest.json`이 있다. campaign에는 `temperature_scaling.csv`도 있다. 두 PNG는 가정 온도/끝 관성과 임의 정규화 모드를 그린 보조 그림이다.

코드는 Python 3.12.14, NumPy 2.3.5, SciPy 1.17.0으로 실행되었다. Matplotlib는 그림 작성에 사용하며 그림 부재가 계산 게이트를 바꾸지는 않는다. 표/JSON은 `run_manifest.json`의 소프트웨어 버전·입력 해시와 함께 판독한다.

## 저장 파일만 검사하는 명령

아래 명령은 솔버를 실행하거나 파일을 쓰지 않는다. 동결 12개 파일과 사후 감사가 기록한 결과 파일 해시를 대조하고, 각 실행의 입력/게이트와 PASS 기록을 확인한다. 이는 계산 재실행 또는 독립 물리 검증이 아니다.

```bash
/workspace/.venvs/rocket-c8/bin/python - <<'PY'
from pathlib import Path
import hashlib, json

base = Path('/workspace/rocket-planer/Valveless/C10_Operating_Envelope/01_engine_airflow')
read = lambda rel: json.loads((base / rel).read_text())
digest = lambda rel: hashlib.sha256((base / rel).read_bytes()).hexdigest()
freeze = read('PRERUN_FREEZE_R0.json')
for rel, expected in freeze['files_sha256'].items():
    assert digest(rel) == expected, rel
audit = read('NUMERICAL_AUDIT_R0.json')
assert audit['status'] == 'PASS_SAVED_OUTPUT_DOCUMENTARY_AUDIT'
for stage, saved in audit['stages'].items():
    for rel, expected in saved['result_files_sha256'].items():
        assert digest(rel) == expected, rel
    gates = read(f'results/{stage}/gates.json')
    manifest = read(f'results/{stage}/run_manifest.json')
    assert gates['numerical'] == 'PASS'
    assert all(x['status'] == 'PASS' for x in gates['checks'])
    assert read(f'results/{stage}/inputs_frozen.json') == read('inputs/model_inputs.json')
    assert read(f'results/{stage}/gates_frozen.json') == read('inputs/gates_prerun.json')
    assert manifest['script_sha256'] == freeze['files_sha256']['code/acoustic_study.py']
    assert manifest['execution'] == 'COMPLETED'
    assert manifest['numerical_pass'] is True
    print(stage, 'saved numerical PASS;', len(gates['checks']), 'gates;',
          'experimental', gates['experimental_validation'])
print('Frozen hashes:', len(freeze['files_sha256']), 'matched; saved result hashes matched.')
PY
```

감사 수치 재집계는 표준 라이브러리로 CSV를 읽어 수행했다. 해석 관은 (c=\sqrt{1.4\,287.05\,293.15}), (L=1) m에서 PP (f_m=cm/2), CP (f_m=c(2m-1)/4)와 대조했다. 원뿔 분할 상대오차는 `abs(f_cell/f_exact - 1)`, 변화는 `abs(f_64/f_32 - 1)`, 차수는 `log2(error_previous/error_current)`로 다시 계산했다. `f_exact`는 같은 프로파일/끝조건/모드의 저장 `modes.csv`와 일치시켰다. 균일 온도는 `f_T/(f_cold*sqrt(T/293.15))`, 압력 민감도는 저장된 1.2배 압력 사례와 냉간 무플랜지 주파수의 비를 확인했다. 행렬식·전체 경계 잔차는 저장 진단값의 최대값을 재집계했다. 이 두 지표를 별도 전파 구현의 결과로 표현하지 않는다.

사후 감사의 전체 산술 결과, 파일별 SHA256, 표본 좌표/끝 경계 대입 결과는 `NUMERICAL_AUDIT_R0.json`에 있다. 출처 감사는 저장 Exa 텍스트 안의 URL/짧은 검색 앵커 위치와 해시를 남긴다. 원본 PDF/HTML 자체의 바이트 검증은 하지 못했다.

## 원본 실행 명령과 새 재현 실행

다음은 총괄이 R0 때 실행한 동결 명령이다. `PRERUN_FREEZE_R0.json` 및 결과 `run_manifest.json`과 대응한다.

```bash
env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 /workspace/.venvs/rocket-c8/bin/python /workspace/rocket-planer/Valveless/C10_Operating_Envelope/01_engine_airflow/code/acoustic_study.py --stage pilot --out /workspace/rocket-planer/Valveless/C10_Operating_Envelope/01_engine_airflow/results/pilot_r0
env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 /workspace/.venvs/rocket-c8/bin/python /workspace/rocket-planer/Valveless/C10_Operating_Envelope/01_engine_airflow/code/acoustic_study.py --stage campaign --out /workspace/rocket-planer/Valveless/C10_Operating_Envelope/01_engine_airflow/results/campaign_r0
```

기존 결과 디렉터리는 보존한다. 코드는 출력 디렉터리가 이미 존재하면 종료하므로 위 원본 경로를 다시 사용하지 않는다. 새 실행은 총괄 직렬 큐에서 할당한 **아직 존재하지 않는** 출력 경로를 사용한다. 예:

```bash
env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 /workspace/.venvs/rocket-c8/bin/python /workspace/rocket-planer/Valveless/C10_Operating_Envelope/01_engine_airflow/code/acoustic_study.py --stage pilot --out /workspace/rocket-planer/Valveless/C10_Operating_Envelope/01_engine_airflow/results/replay_pilot_r0_NEW_ID
env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 /workspace/.venvs/rocket-c8/bin/python /workspace/rocket-planer/Valveless/C10_Operating_Envelope/01_engine_airflow/code/acoustic_study.py --stage campaign --out /workspace/rocket-planer/Valveless/C10_Operating_Envelope/01_engine_airflow/results/replay_campaign_r0_NEW_ID
```

두 명령은 순차 실행하며 실행 중 동결 파일을 바꾸지 않는다. 재개 담당은 이 예시 명령을 실행하지 않았다. 사전 예상 자원은 pilot 10 s / campaign 30 s, RSS 200 MiB, 디스크 5 MiB, 1스레드였다. 저장 manifest의 코드 내부 관측 wall/RSS는 각각 0.639269 s / 98080 KiB와 0.660746 s / 100184 KiB다. 전체 프로세스 wall, 그림 import 전후 시점 등 실행 래퍼와 측정 범위가 다를 수 있다. 사전 pilot 상한 180 s와 전체 작업 계약의 자원·직렬 큐 규칙을 유지한다.

새 결과는 원본과 `modes.csv`·형상·수렴·게이트 수치와 입력 해시를 대조한다. wall/RSS·출력 경로·실행 시각 등 환경 의존 항목과 PNG 바이트의 완전 동일성은 물리 수치 일치 기준으로 사용하지 않는다. 다른 버전/코드/입력으로 실행하면 새 revision과 사전 동결이 필요하다. FAIL이면 원시 결과를 남기고 사전 게이트를 바꾸지 않는다.

독립 검증은 주 구현 함수를 import하지 않는 F 담당의 별도 코드/해석 결과로 수행한다. 동일 1D 방정식의 재현·독립 일치와 실제 U자 3D·열간 실험 검증은 각기 다른 판정이다. 실제 진폭·평균 후압·신기·연료 수요가 미확보인 상태는 재현 실행 후에도 유지한다.
