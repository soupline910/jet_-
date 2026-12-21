# C10 재현 순서

원본 C1–C9·ThreeJS를 수정하지 않는다. 아래 명령은 저장소 루트 `/workspace/rocket-planer` 기준이다. 모든 출력 폴더는 새 이름을 쓰고, 원래 FAIL·중단·성공 결과를 덮어쓰지 않는다. Python 경로는 실제 환경에 맞춰 바꿀 수 있지만 버전/물성 자료 차이는 새 입력으로 기록한다.

실행 환경: Python3.12.14, NumPy2.3.5, SciPy1.17.0, Cantera3.2.0, matplotlib3.10.8. PDF는 ReportLab4.4.9·PyMuPDF1.26.6·fonttools4.61.1와 Noto Sans CJK를 사용한다. C9에서 계승한 공급 물성은 기존 CoolProp7.2.0 계산 결과이며 C10 공급 코드는 그 저장 JSON을 사용한다. 원래 C9 물성 생성까지 재현하려면 C9 전체가 필요하다.

## 읽기 및 무결성

- [통합 보고서](../REPORT_KO.md), [최종 상태](RELEASE_STATUS.json), [독립 보고서](../06_independent/REPORT_KO.md)를 먼저 읽는다.
- `ARTIFACT_MANIFEST.json`은 파일별 SHA-256이다. ZIP과 최종 PDF의 SHA-256은 `DOWNLOAD_SHA256.txt`에 있다.
- Full ZIP은 `Valveless/C10_Operating_Envelope`와 핵심 계산에 필요한 C7/C9 입력 5개를 저장소 상대 구조로 담는다. 전체 과거 계보/모든 C9 해시 감사에는 원래 저장소가 필요하다. Summary ZIP은 읽기용이며 원시 계산 재현 묶음이 아니다.
- 날짜·로그 시각·PDF 메타데이터까지 같은 바이트를 재생성한다는 뜻은 아니다. 수치 관심량·게이트·입력 해시를 대조한다.

## 주 계산

다음은 계산식 재현 명령이다. 원래 실행은 `07_release/run_job.py`가 CPU 라이브러리 스레드 1, 메모리/디스크/시간 한도와 직렬 잠금을 적용했다. 해당 wrapper의 Linux cgroup 경로가 없는 환경에서는 같은 자원 감시를 별도로 구성해야 한다.

```bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1

/workspace/.venvs/rocket-c8/bin/python Valveless/C10_Operating_Envelope/01_engine_airflow/code/acoustic_study.py --stage campaign --out /workspace/rocket-planer/Valveless/C10_Operating_Envelope/01_engine_airflow/results/reproduce

/workspace/.venvs/rocket-c8/bin/python Valveless/C10_Operating_Envelope/02_feed_transient/run_feed_transient.py --phase campaign --out Valveless/C10_Operating_Envelope/02_feed_transient/results_reproduce

/workspace/.venvs/rocket-c8/bin/python Valveless/C10_Operating_Envelope/02_feed_transient/id6_extension/run_id6_extension.py --out Valveless/C10_Operating_Envelope/02_feed_transient/results_id6_reproduce

/workspace/.venvs/rocket-c8/bin/python Valveless/C10_Operating_Envelope/03_thermal_interface/thermal_fv.py --out results_reproduce

/workspace/.venvs/rocket-c8/bin/python Valveless/C10_Operating_Envelope/05_combustion_selection/code/run_preheat_screen_r1.py --mode campaign --inputs Valveless/C10_Operating_Envelope/05_combustion_selection/inputs_r2.json --out Valveless/C10_Operating_Envelope/05_combustion_selection/raw/reproduce_r2
```

ID6 추가 코드의 원래 ID4 비교 기준은 보존된 `results_campaign_r2`다. 새 주 계산을 비교 기준으로 쓰려면 입력 경로를 명시적으로 개정하고 새 해시를 기록한다. 이 명령을 실행했다고 기존 입력과 다른 열간 운전 조건까지 검증된 것은 아니다.

## 보존된 원시 결과의 독립 검산

아래는 주 계산의 함수를 가져오지 않고 저장 원시값을 다시 계산한다. 기존 F 결과 이름을 피했다. F ID6 스크립트는 F의 독립 적분 도우미만 사용하며 B의 계산 함수를 사용하지 않는다.

```bash
/workspace/.venvs/rocket-c8/bin/python Valveless/C10_Operating_Envelope/06_independent/audit_airflow.py --stage campaign_r0 --out Valveless/C10_Operating_Envelope/06_independent/raw/reproduce_airflow.json
/workspace/.venvs/rocket-c8/bin/python Valveless/C10_Operating_Envelope/06_independent/audit_feed.py --stage results_campaign_r2 --out Valveless/C10_Operating_Envelope/06_independent/raw/reproduce_feed.json
/workspace/.venvs/rocket-c8/bin/python Valveless/C10_Operating_Envelope/06_independent/audit_id6.py --out Valveless/C10_Operating_Envelope/06_independent/raw/reproduce_id6.json
/workspace/.venvs/rocket-c8/bin/python Valveless/C10_Operating_Envelope/06_independent/audit_thermal.py --stage results_campaign_r2 --out Valveless/C10_Operating_Envelope/06_independent/raw/reproduce_thermal.json
/workspace/.venvs/rocket-c8/bin/python Valveless/C10_Operating_Envelope/06_independent/audit_thermo_r2.py --stage campaign_r2 --out Valveless/C10_Operating_Envelope/06_independent/raw/reproduce_thermo.json
/workspace/.venvs/rocket-c8/bin/python Valveless/C10_Operating_Envelope/04_connections/build_connections_evidence.py --verify-only
```

프로그램의 `exit 2`는 일부 분기에서 원시 결과를 쓴 뒤 게이트 FAIL을 알리는 값이다. argparse의 잘못된 인수도 같은 종료값을 쓰므로 원시 결과 파일과 stderr를 함께 읽는다. `RUN_COMPLETED`와 수치 PASS, 모델 적용성, 실험 검증을 구별한다.

## 실패 계보와 보고서

E의 R0·R1 실패는 `05_combustion_selection/raw/campaign_r0`, `campaign_r1`에 남아 있다. B/C의 이전 코드와 직렬화 실패는 각 `code_archive`/`frozen_r1` 및 [jobs](jobs)에 있다. F의 경로·직렬화·메타데이터 비교 오류도 `06_independent/code_archive`와 실행 로그에 보존했다. 게이트를 바꾸어 과거 실패를 지우지 않았다.

PDF 재생성은 `07_release/build_pdf.py`, 전체 묶음 재생성은 `07_release/package_release.py`다. 후자는 원래 저장소의 기준 해시·추적 파일 차이·보고서 링크·PDF 대응·ZIP CRC와 모든 파일 해시를 검사한다. 환경/원본이 바뀌었다면 그 차이를 새 버전으로 남긴다.
