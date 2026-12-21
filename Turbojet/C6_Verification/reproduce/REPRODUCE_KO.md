# C6 Turbojet 재현·재개

저장소 루트 `/workspace/rocket-planer`에서 실행한다. 원본 C5 입력/코드는 읽기 전용이다. 아래 저차 모델은 Python 표준 라이브러리, 국소 근 진단은 현재 NumPy/SciPy를 쓴다. 모든 BLAS/OpenMP thread를1로 제한한다. 결과를 다시 만들 때는 이미 있는 결과를 덮어쓰지 말고 새 `--out` 경로와 새 run ID를 쓴다.

```bash
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 timeout 180s python Turbojet/C5_Integrated_Core/02_system/integrated_solver.py --parameters Turbojet/C5_Integrated_Core/shared/parameters.json --out Turbojet/C6_Verification/raw/matching_new_replay
```

현재 보존 출력은 `raw/matching/`다. 후속 producer 진단의 기본 입력은 이 고정 경로다. 다른 결과에 적용하려면 스크립트를 새 버전으로 복사해 입력 경로/해시를 바꾸고 원래 실행과 구별한다.

```bash
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 python Turbojet/C5_Integrated_Core/02_system/audit_interfaces.py --results Turbojet/C6_Verification/raw/matching/results.json
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 python Turbojet/C6_Verification/reproduce/root_diagnostics.py
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 python Turbojet/C6_Verification/reproduce/forensic_negative_T.py
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 python Turbojet/C6_Verification/reproduce/feed_diagnostics.py
```

이들 자체 점검은 독립 V&V와 구별한다. 국소 근 진단은 기존 C5 F의 별도 방정식을 호출하므로 새로 독립 구현한 checker가 아니다. source/input 공유의 모델형식 한계도 유지한다.

원시 실패 case의71개 archive member는 `postprocess/raw_source_hash_checks.json`에 기록한 원래 경로에서 모두 크기/SHA256가 일치했다. 중복 복원하지 않았다. 새 환경에서 파일이 없으면 `Shared/ReviewData/restore_raw.py --help`와 구현을 읽고, 엔진 단위의 지원 옵션으로 빈 별도 destination에 복원한다. 단일 member 복원을 지원한다고 가정하지 않는다.

선택 사례는 1,000셀 `baseline/100x10`이다. `postprocess/reproduction_cases_manifest.json`은 모든 입력·격자의 원본/새 SHA256를 연결한다. `C6_T_NEGT_EXACT`는 원본 입력의 정확한 바이트 복사다. `DT_HALF`는 deltaT만 절반, `OUTER4`는 nOuterCorrectors만2→4다. 세 경우는 기하·물성·경계·운전점이 같다. 음의 T clipping이나 역류 제거를 하지 않는다.

총괄 queue에서만 다음처럼 실행한다. 현재 admission과 campaign 잔여 시간은 매 시작 직전에 다시 측정한다. 아래는 예약 명령이며 실행 완료를 뜻하지 않는다.

```bash
python Shared/C6_Verification/tools/run_job.py --id C6_T_NEGT_EXACT --kind solver --incremental-mib 256 --output-mib 200 --deadline 1800 --input-manifest Turbojet/C6_Verification/postprocess/reproduction_cases_manifest.json -- bash Turbojet/C6_Verification/reproduce/run_selected_case.sh Turbojet/C6_Verification/cases/C6_T_NEGT_EXACT
```

첫 native solver 검증 pilot은200 accepted steps/180초 중 먼저 도달하는 한도이며, 총괄의 두 단계 검증 pilot 결과를 보고 원본 재현을 확대한다. 기존 사례의2337개 완료 step/14.42 CPU초/14 wall초는 역사적 측정값이다. 새 환경의 보증이 아니다. 두 variant도 별도 ID로 한 번씩만 큐에 넣는다. baseline과 동시에 실행하지 않는다.

정확한 실패 재현은 고유 실패 탐지까지를 뜻한다. 작은 선형 잔차·양의 saved fields·solver exit와 성능 검증을 혼동하지 않는다. 실패 직전 셀/경계와 에너지 항을 알려면 별도 계측 복사본에서 매 step의 p/rho/T 극소·극대·에너지/압력 일과 flux를 저장해야 한다. 계측 변경과 추가 저장량을 새 manifest로 고정하고, 이미 허용한 variant 한도를 넘어 무한 재시도하지 않는다.

장기 restart는 아직 tiny continuous-vs-restart 동등성 검증을 하지 않았다. 저장된 마지막 field를 원본 초기 상태와 같다고 이어 붙이지 않는다. 현재 raw는 매 저장 시간의 장을 보존하며 실패 순간 셀 dump와 누적 에너지 적분은 없다.
