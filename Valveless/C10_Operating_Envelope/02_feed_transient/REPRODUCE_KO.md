# C10 공급 동특성 · 재현 절차

2026-11-01 UTC. 실행 위치는 `/workspace/rocket-planer/Valveless/C10_Operating_Envelope`, Python은 `/workspace/.venvs/rocket-c8/bin/python`이다. 무거운 적분은 총괄의 직렬 큐만 사용한다. 기존 출력 폴더는 덮어쓰지 않는다. 아래 명령의 재실행에는 사용하지 않은 새 job 이름과 새 `--out` 경로가 필요하다.

## 동결 확인

본 캠페인 정본은 [FROZEN_READY_R2.json](FROZEN_READY_R2.json)의 `sources_sha256`이다. 동결 문서의 READY/PENDING은 실행 전 보존 기록이며 최종 실행 판정은 결과 manifest와 job receipt에서 읽는다. 코드 SHA256은 `994cc2100ef9dbeea0fcc4840ba4cbfce40b28b7e2c6e082b89385fc40a8f6aa`, 입력은 `082a2b688c18cd911759204e837dc8052d51b59e950df5d336cac9ddc1bc5f4f`, 게이트는 `ae2e6f79f3fa679427e286ae0d0d451d4b5dc7d8fb729b7b20747ff8da3ba800`이다. 모델 계획·공유 입력·C9 물성/곡선/교정 입력도 함께 해시로 묶었다.

시간 적분 없이 현재 바이트와 동결 해시를 비교한다.

```bash
/workspace/.venvs/rocket-c8/bin/python - <<'PY'
import hashlib, json
from pathlib import Path
frozen = json.loads(Path('02_feed_transient/FROZEN_READY_R2.json').read_text())
bad = []
for name, expected in frozen['sources_sha256'].items():
    p = Path(name)
    if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest() != expected:
        bad.append(name)
print(json.dumps({'frozen_hashes_match': not bad, 'mismatches': bad}, indent=2))
raise SystemExit(bool(bad))
PY
```

작성자 사전 검사는 시간 적분 없이 42개 자기 공기 원시점, 46개 정상 해, 임의 부호 상태의 순간 수지, 전체 시간 극값·원시 수지 필드·strict JSON 보존을 검사한다. 기존 [preflight_R2.json](preflight_R2.json)을 보존하며 새 파일명으로 실행한다.

```bash
/workspace/.venvs/rocket-c8/bin/python 02_feed_transient/check_preflight.py > 02_feed_transient/preflight_review.json
```

이 사전 검사와 주 계산 작성자의 후처리는 독립 검산이 아니다. 독립 검산은 `06_independent`의 별도 원시 재구성/적분을 참조한다.

## 총괄 직렬 실행 명령

실제로 사용한 R2 파일럿 명령이다. 파일럿은 정상파 100단계와 실제 네트워크 100단계, 합계 200 accepted steps다.

```bash
/workspace/.venvs/rocket-c8/bin/python 07_release/run_job.py --seconds 180 --estimated-memory-gib .5 --estimated-output-gib .02 b02_pilot_r2 -- /workspace/.venvs/rocket-c8/bin/python 02_feed_transient/run_feed_transient.py --phase pilot --out 02_feed_transient/results_pilot_r2
```

동결 캠페인은 46개 주 사례, 12개 공간/시간 세분화 사례, 해석 정상파와 11532개 선형 전달행렬 표본을 만든다. 실행 전 자원 예상은 900초/증분 RSS 512 MiB/출력 180 MiB이며 실측 영수증과 구별한다.

```bash
/workspace/.venvs/rocket-c8/bin/python 07_release/run_job.py --seconds 1800 --estimated-memory-gib .5 --estimated-output-gib .20 b02_campaign_r2 -- /workspace/.venvs/rocket-c8/bin/python 02_feed_transient/run_feed_transient.py --phase campaign --out 02_feed_transient/results_campaign_r2
```

입력의 campaign 내부 상한은 7200초, 사례별 상한은 1800초다. 이번 외부 job deadline 1800초가 먼저 적용된다. 메모리·디스크·스레드 한도와 실행 전후 해시는 `07_release/jobs/<job>/receipt.json`에 남는다. 프로세스 종료 성공, 수치 게이트, 선형 모형 적용성, 실제 엔진 승인은 각각 따로 확인한다.

## 산출물 읽는 순서

1. `07_release/jobs/b02_campaign_r2/receipt.json`: 실행 완료/실패/중단, exit code, 자원, 실행 중 기존 입력 변경 여부.
2. `results_campaign_r2/manifest.json`, `checks.json`: 사례 수·수치 게이트·동결 해시. `numerical_status`만으로 실물 승인을 판단하지 않는다.
3. `case_summary.csv`와 `case_*/summary.json`: 설정, 계산된 q0, 부호 있는 팁 유량, 전 시간 극값, 모델 범위 판정, 원시 수지 성분·정규화 분모.
4. `case_*/metadata.json`, `raw_scalars.npz`: 필드명·노드/관 계수·평형 해·마지막 20주기의 모든 accepted sample. `run_extrema`는 보존 창보다 앞선 주기와 램프도 포함한다.
5. `period_window_history.json`: 실제 도달한 30→60→120주기의 이전/마지막 각 10주기 평균·AC RMS 검사. 일찍 통과하면 뒤 기간을 검사했다고 말하지 않는다.
6. `refinement.csv`, `refinement/*/summary.json`: 공간 30/60/120 hose edges와 별도 CFL 0.4/0.2/0.1 비교. 작은 진폭 a=0.0001, 0.5 bar_g, B39로 정확 전달행렬과 비교한다.
7. `linear_transfer_sweep.csv`, `transfer_peak_bounds.csv`: 주파수 20–500 Hz, B39, 두 소스압과 세 길이의 선형 이득·외삽 진폭 진단. `a_joint_linear_limit`는 강제 후압 양성 조건을 포함하지 않고 `1e30` sentinel을 사용하므로 실제 물리 임계진폭이 아니다. 실제 엔진의 주파수/진폭 선택이 아니다.

NPZ는 다음처럼 원시 배열과 열 이름을 읽는다. 양의 유량은 소스→챔버이며 음수를 제거하지 않는다.

```python
import numpy as np
with np.load('02_feed_transient/results_campaign_r2/case_001/raw_scalars.npz') as f:
    fields = f['fields'].tolist()
    data = f['data']
    q_tip = data[:, fields.index('qtip_kg_s')]
```

질량 잔차는 `Δδm−∫(q_source−q_tip)dt`, 선형 엔탈피 잔차는 그 식에 h0를 곱한 장부다. 별도 음향 잔차는 `ΔE−(W_source+W_chamber−W_meter−W_friction)`다. 부호 있는 잔차와 정규화 분모를 함께 비교한다. 실제 비선형 엔탈피·반응 열·역화 검증은 포함하지 않는다.

## ID6 한정 확장 재현

확장은 [id6_extension/FROZEN_READY_R0.json](id6_extension/FROZEN_READY_R0.json)의 `source_hashes`로 고정했다. R2 식·입력·게이트를 보존하고 확장 코드가 R2를 import한다. 확장 코드 SHA256은 `de14c14e4319bb11cd49199badd89d5d80961a0698845e36e2c73af2c2f5611d`, 입력은 `e15192ef99209466e4b655b193f006da2c78e833de4923da55087c5e2262ba37`이다. 게이트는 R2와 바이트 동일하다. 동결 확인 코드는 위 예제의 파일명을 바꾸고 key를 `source_hashes`로 바꿔 동일하게 실행할 수 있다.

시간 적분 없는 작성자 계약 검사와 사전 정상 해 점검 명령이다. 저장할 때 기존 `preflight_r0.json`을 덮어쓰지 않는다.

```bash
/workspace/.venvs/rocket-c8/bin/python -m unittest discover -s 02_feed_transient/id6_extension -p test_extension_contract.py -v
/workspace/.venvs/rocket-c8/bin/python 02_feed_transient/id6_extension/run_id6_extension.py --preflight
```

총괄이 실제 실행한 직렬 큐 명령이다. 재실행에는 새 job 이름과 새 출력 경로가 필요하다.

```bash
/workspace/.venvs/rocket-c8/bin/python 07_release/run_job.py --seconds 180 --estimated-memory-gib .5 --estimated-output-gib .03 b02_id6_r0 -- /workspace/.venvs/rocket-c8/bin/python 02_feed_transient/id6_extension/run_id6_extension.py --out 02_feed_transient/results_id6_r0
```

[ID6 receipt](../07_release/jobs/b02_id6_r0/receipt.json)는 `RUN_COMPLETED`, exit 0, wall 9.773939 s, child peak RSS 75620 KiB, 실행 중 기존 입력 변경 0을 기록한다. [manifest](results_id6_r0/manifest.json)는 수치 PASS, 주 2개·세분화 6개, 실제 엔진 `MISSING_INPUT`을 기록한다. [checks](results_id6_r0/checks.json), [ID4_ID6_comparison.csv](results_id6_r0/ID4_ID6_comparison.csv), [refinement.csv](results_id6_r0/refinement.csv)를 순서대로 읽는다. 각 사례의 원시 파일 형식은 R2와 같다.

두 주 사례는 냉간 계량 B39/B55, 2 bar_g, ID6, L=0.35 m, 100 Hz, a=0.01, 293.15 K다. 세분화 여섯 개는 **B55의 같은 a=0.01 사례**에서만 공간 30/60/120과 시간 CFL 0.4/0.2/0.1이다. B39의 개별 triple 또는 확장 진폭에서 새 정확 전달행렬 검사를 했다고 해석하지 않는다. ID6 온도장과 공급 동특성을 연성하지 않았다.

## 보존 출력과 보고서의 검산

본 캠페인 receipt wall 67.349584 s와 공급 manifest solver+후처리 66.844833 s는 서로 다른 시간 계측이다. 공급 소스 해시는 일치하지만 프로젝트 전체 receipt에는 다른 분기의 `03_thermal_interface/thermal_fv.py` 변경이 있다. 그 파일은 공급 source set에 포함되지 않는다. 전체 프로젝트 무변경으로 요약하지 않는다.

[REPORT_KO.md](REPORT_KO.md), [SELECTION_SUMMARY_KO.md](SELECTION_SUMMARY_KO.md), [selection_summary.json](selection_summary.json)은 위 보존 출력을 읽어 만든 문서다. `selection_summary.json`의 `evidence_sha256`은 핵심 결과 파일의 현재 바이트를 묶는다. [source_scope.json](source_scope.json)은 C9의 B02/B03/B05/G01 추출문과 원시 도구 응답 해시를 재확인한다. 새 외부 자료 조회나 시간 적분은 보고서 작성에 포함되지 않았다.

본 캠페인 독립 원시 재구성 결과는 [feed_ledger_audit_r2.json](../06_independent/raw/feed_ledger_audit_r2.json)에 있다. 58개 원시 사례·767개 검사에서 PASS이며 주 코드 import 없이 검사했다. 보존된 마지막 20주기 scalar와 선택한 마지막 주기 snapshot이라는 범위를 함께 읽는다. ID6 독립 검산은 [id6_raw_difference_audit_r1.json](../06_independent/raw/id6_raw_difference_audit_r1.json)에 별도로 있으며 8개 원시 사례·115개 검사 PASS다. 부호 있는 포트/일 적분·평균/RMS/복소응답·ID4 대응을 검사했으며 B55 세분화만 포함한다. 저장되지 않은 앞선 상태와 전 실행 극값은 독립 재구성 범위 밖이다. R0의 stdout/파일 NumPy boolean 직렬화 실패 기록은 F 담당 보존본에 남아 있고 R1의 수치 식·게이트는 바뀌지 않았다.

## 실패 이력

R0 사전 점검의 계측 누락은 `code_archive/C10-FEED-R0-PREAUDIT`에 보존했다. R1 파일럿은 적분 후 NumPy boolean의 stdout JSON 직렬화에서 exit 1로 실패했다. 부분 수치 manifest가 PASS여도 성공 실행으로 세지 않는다([FAILURE_RECORD_R1.json](FAILURE_RECORD_R1.json)). `code_archive/C10-FEED-R1-FROZEN`과 `results_pilot_r1`을 보존했다. R2는 JSON 변환만 통일했고 방정식·물리 입력·사례·게이트는 바꾸지 않았다.
