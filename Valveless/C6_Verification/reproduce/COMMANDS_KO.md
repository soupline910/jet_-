# Valveless C6 재현 명령

원본 C5/ThreeJS/archive는 읽기 전용 근거다. 아래 출력은 C6로만 쓴다. `execution_manifest.json`과 SHA 이름의 `reproduce/versioned_sources/`는 실행 당시 코드 바이트를 보존한다. snapshot은 감사용 원본이며 원래 `reproduce/` 위치를 기준으로 상대 경로가 정의되어 있다.

## 경량 재계산

저장소 루트 `/workspace/rocket-planer`에서 single-thread 환경으로 실행한다.

```bash
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 python Valveless/C6_Verification/reproduce/pulse_replay.py --engine Valveless
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 python Valveless/C6_Verification/reproduce/pulse_replay.py --engine Valveless --skip-low-order --output-label source_h_form_v3
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 python Valveless/C5_Integrated_Pulsejet/05_combustion_thermal/combustion_thermal_model.py --parameters Valveless/C5_Integrated_Pulsejet/shared/parameters.json --acoustic-dir Valveless/C5_Integrated_Pulsejet/02_system/results --acoustic-code Valveless/C5_Integrated_Pulsejet/02_system/acoustic_network.py --out Valveless/C6_Verification/postprocess/thermal_full_p5_recomputed
```

C6의 이미 존재하는 결과도 감사 이력이다. 새 실험에서는 새 `--output-label`/`--out`을 선택한다. 이번 캠페인의 첫 primary 결과와 source-h-form v2 결과, h-form 이전 native 진단은 각각 보존되어 있다. 2개 실제 후보만의 thermal 부분 실행과 baseline_proxy를 포함한 원래 전체 CLI 실행을 혼동하지 않는다.

## 준비된 역사적 실패와 두 변형

`cases/exact_coarse`, `cases/dt_half`, `cases/outer8`의 `c6_preparation_manifest.json`은 원본 coarse의 `0`, `constant/polyMesh`, `system` 복사 hash를 기록한다. exact는 바이트 동일, 두 변형은 각각 deltaT 또는 nOuterCorrectors 한 항목만 다르다. endTime20ms는 원본 그대로다. U=0,100Pa Gaussian, 실제 초기 `.14g` p/T, slip/단열벽·mouth BC, EOS 및 형상을 바꾸지 않았다.

총괄의 순차 큐가 메모리/디스크 admission과 deadline을 확인한 뒤 실행한다. `run_job.py`의 실제 실행 manifest가 권위이며 담당은 독자적으로 heavy job을 실행하지 않았다. 실행 형태는 아래와 같다. case마다 해당 label과 경로를 사용한다.

```bash
python Shared/C6_Verification/tools/run_job.py --id C6_VALVELESS_EXACT_COARSE --kind solver --incremental-mib 512 --output-mib 448 --deadline 1800 --input-manifest Valveless/C6_Verification/cases/exact_coarse/c6_preparation_manifest.json -- bash -c 'ulimit -c 0; source "$1"; exec rhoPimpleFoam -case "$2"' c6 /workspace/rocket-planer/Turbojet/C5_Integrated_Core/04_diffuser/foam_env.sh /workspace/rocket-planer/Valveless/C6_Verification/cases/exact_coarse
```

이 wrapper의 기본 `C5_OPENFOAM_ROOT`는 `/workspace/work/turbojet_c3/02_cfd/tools/openfoam`이다. 실제 binary/build/library hash는 공통 tool lock과 job record를 따른다. v1912는 역사적 실패와 작은 수학 검증 전용이다. v2512 production 설치/다운로드 장애를 이 실행으로 해소했다고 쓰지 않는다.

새 raw 결과의 후처리는 다음처럼 새 label에 쓴다.

```bash
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 python Valveless/C6_Verification/reproduce/pulse_replay.py --engine Valveless --case Valveless/C6_Verification/cases/exact_coarse --skip-low-order --output-label exact_coarse
```

같은 형태로 dt_half/outer8를 분석한다. 이 후처리는 producer parser를 재사용하므로 독립 검산은 별도 `independent_checks/` 담당이 수행한다. 매 저장 끝점 장부와 solver 내부 stage 장부를 구분한다. 에너지 FAIL을 얻어도 clipping/역류 제거/문턱 완화/무제한 재시도를 하지 않는다.

## 수학 관 검증과 재시작

Valveless C6 아래 공통 fixture를 둔다. `tube_uniform_n50`, `tube_simplewave_n50/n100/n200`, `tube_simplewave_n100_half_dt`, `tube_simplewave_n100_restart`는 엔진 형상과 별개다. 각각 fixture_manifest에 exact input/source hash와 expected command를 저장했다. mesh/checkMesh/solver는 총괄 큐에서 실행했다. 고정 관의 이 검증을 GCL/ALE 또는 moving-valve FSI 검증으로 부르지 않는다.

```bash
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 python Valveless/C6_Verification/reproduce/native_tube_postprocess.py Valveless/C6_Verification/cases/tube_uniform_n50 Valveless/C6_Verification/cases/tube_simplewave_n50 Valveless/C6_Verification/cases/tube_simplewave_n100 Valveless/C6_Verification/cases/tube_simplewave_n200 Valveless/C6_Verification/cases/tube_simplewave_n100_half_dt
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 python Valveless/C6_Verification/reproduce/restart_compare.py
python Valveless/C6_Verification/reproduce/write_reports.py
```

재시작은 actual checkpoint의 U_0/p_0/rho_0/phi_0, `uniform/time` 등 실제 파일을 보존하고, 지원되지 않은 h/T/contact/coupling 상태를 있다고 가정하지 않는다. fixed periodic 100+100과 연속200의 동등성을 실제 비교한다. 실패하면 장기 이어달리기 주장은 차단한다. 움직이는 CV와 coupling state의 재시작은 별도 미검증 경로다.

## 실행 장애와 재개

첫 경량 명령에 사용하려던 `/usr/bin/time -v`는 이 환경에 없어 exit127이었다. 수치 계산은 그 명령에서 시작하지 않았으며 설치 대신 Python `resource.getrusage`로 실제 RSS를 기록하여 재실행했다. solver 설치/컴파일/FEA는 본 담당이 실행하지 않았다.

실제 연료·분무기·flame response·열경계·재료/밸브 교정 입력은 `input_ledger.json`에 있다. 이 값 없이 Cantera 연료나 hot/FSI 운전점을 임의로 대입하지 않는다. 독립 cold/산술/형상 분기는 계속한다.

## 추가로 실제 실행한 matched 1D와 최종 집계

원래 `02_system/compare_cold_cfd.py` CLI는 `--out`과 별개로 C5 보고서도 쓰므로 실행하지 않았다. 아래 새 wrapper는 원래 `cold_cfd.equivalent_network` 함수만 사용하여 C6에 새20 ms transient와 비교를 기록한다. 실제 U/sixport 모델을 직선 CFD와 비교한 결과로 혼동하지 않는다. numerical은 새 threshold가 없어 INSUFFICIENT다.

```bash
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 python Valveless/C6_Verification/reproduce/matched_cold_1d.py --engine Valveless
python Valveless/C6_Verification/reproduce/summarize_refinement.py
python Valveless/C6_Verification/reproduce/finite_window_table.py
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 python Valveless/C6_Verification/reproduce/make_figures.py
python Valveless/C6_Verification/reproduce/correct_segment_scope.py
python Valveless/C6_Verification/reproduce/finalize_evidence.py
```

`correct_segment_scope.py`는 원래101시점/0–0.2 ms summary/history를 그대로 보존하고 SEGMENT1_WAVEFORM 정정본만 추가한다. 숫자나 재시작 FAIL은 바꾸지 않는다. native postprocessor의 이후 claim_scope는 실제 첫/마지막 raw 시각에서 생성된다. `finalize_evidence.py`는 세 native job의 exit/time/step, 입력·root manifest SHA, 기존 원시 hash ledger, 상태의 terminal/typed reason을 확인한 뒤 새 집계·보고·evidence manifest를 고정한다. solver를 실행하지 않는다.

prep manifest의200-step 문구와 prepared/no-solver scope는 준비 시점의 기록이다. 작은 native 관 pilot과 실제 비용을 확인한 뒤 총괄이 본20 ms 연속 진단을 승인했다. 실제 실행 길이는 root의 job receipt10000/20000step와401 raw가 권위다. 엔진 case는 재시작하지 않았다.

비용은 `logs/lightweight_cost_ledger.json`에 구분했다. 최초 aggregate에 이미 든 두 후보 thermal 함수를 다시 합산하지 않는다. 별도 full thermal CLI 및 matched1D는 각 공동 receipt의 conservative upper bound를 두 엔진을 합쳐 한 번만 예산에 넣고, 그 안의 numerical-section timer를 더하지 않는다. 이 상한에는 명령 사이의 idle/다른 업무도 들어가며 실제 process runtime이라고 쓰지 않는다. 원래 thermal의 정확한 timer/RSS는 남지 않았고 이를 추측하지 않는다.
