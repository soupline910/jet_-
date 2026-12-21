# C9 계산 재현

원본 결과를 덮어쓰지 않는다. 아래 명령은 C9 안의 새 폴더에 결과를 만들며 작업을 순서대로 실행한다. 실제 기기를 작동하는 명령은 없다. 폴더가 이미 있으면 새 이름을 쓴다. 수치 비교는 각 사전 오차 기준을 따르며, 경로·시각·압축 헤더 때문에 출력 파일의 바이트 해시까지 같아야 하는 것은 아니다.

## 환경

현재 실행한 Python은 `/workspace/.venvs/rocket-c8/bin/python`이다. 정확 설치 버전은 [toolchain.json](toolchain.json), 필요한 패키지는 [requirements.txt](requirements.txt)에 기록했다. 별도 환경에서는 `python -m venv`와 해당 requirements로 설치한다. PDF 재생성에는 Noto Sans CJK 폰트도 필요하며, 이번 PDF의 포함 글꼴과 라이선스는 `assets/`에 있다. C9 계산은 Cantera를 실행하지 않았고, C8의 연료 방향과 LHV 표기값을 참조한다.

```bash
C9_DIR=/workspace/rocket-planer/Valveless/C9_Component_Selection
C9_PY=/workspace/.venvs/rocket-c8/bin/python
C9_REPRO="$C9_DIR/07_release/reproduction_01"
mkdir -p "$C9_REPRO"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
```

새 머신에서는 CPU quota·메모리 제한·디스크·설치 상태를 다시 측정한다. 기록된 머신의 수치를 그대로 새 자원으로 대입하지 않는다. 실제 작업 로그는 `jobs/`에 있고, `run_job.py`는 직렬 잠금·시간/메모리/디스크 제한을 적용한 당시 실행기다. 다른 자원 환경에서 쓰려면 기준 자원 파일을 새 버전으로 동결한다.

## 1. 용기 파일럿과 공급 계산

```bash
"$C9_PY" "$C9_DIR/03_supply_limits/run_supply_limits.py" --mode pilot --out "$C9_REPRO/supply_pilot"
"$C9_PY" "$C9_DIR/03_supply_limits/run_supply_limits.py" --mode campaign --out "$C9_REPRO/supply_campaign"
```

`checks.json`, `refinement_checks.json`, `raw_dt1.npz`, `capacity_600s.csv`를 보존 결과와 대조한다. 864조건 중 초기 압력에서 탈락한216개와 실제 시간 전진648개를 구분한다. 실제 용기 승인에는 표시 질량 필터뿐 아니라 기상 취출·UA·벽 열 참여·조성 확인이 필요하다.

## 2. 구경/배관 파일럿과 전체 계산

```bash
"$C9_PY" "$C9_DIR/04_system_simulation/run_coupled_screen.py" --mode pilot --out "$C9_REPRO/coupled_pilot"
"$C9_PY" "$C9_DIR/04_system_simulation/run_coupled_screen.py" --mode campaign --out "$C9_REPRO/coupled_campaign"
```

`verification.json`의 S03은 B20 때문에 **false가 맞다**. 원래 0.15–1.5g/s 전체 피복의 최소 세트도 null이 맞다. 재현의 성공은 이 실패를 PASS로 만드는 것이 아니다. `raw_phase/`에는 가정별 위상 상태를 저장한다.

## 3. 주 계산 함수를 호출하지 않는 독립 검산

```bash
"$C9_PY" "$C9_DIR/06_independent/independent_tank.py" --dt 0.25 --out "$C9_REPRO/tank_alternate.json"
"$C9_PY" "$C9_DIR/06_independent/audit_tank_outputs.py" --primary "$C9_REPRO/supply_campaign" --alternate "$C9_REPRO/tank_alternate.json" --out "$C9_REPRO/tank_audit.json"
"$C9_PY" "$C9_DIR/06_independent/audit_coupled_outputs.py" --primary "$C9_REPRO/coupled_campaign" --out "$C9_REPRO/coupled_audit.json"
```

별도 implicit 내부에너지 적분과 직접 HEOS 상태 재구성을 사용하지만 물성 EOS와 제품 출처는 공유한다. 따라서 알고리즘 검산의 독립성과 물성/실물 검증의 독립성은 다르다. 원시 장부의 독립 적분은 864개의 완주600초 궤적을 뜻하지 않는다.

## 4. 정확 호스·압력의 추가 비교

```bash
"$C9_PY" "$C9_DIR/04_system_simulation/run_hose_supplement.py" --out "$C9_REPRO/named_hose"
"$C9_PY" "$C9_DIR/03_supply_limits/run_targeted_supply.py" --inputs "$C9_DIR/03_supply_limits/targeted_inputs_r0.json" --gates "$C9_DIR/03_supply_limits/targeted_gates_r0.json" --out "$C9_REPRO/targeted_supply"
"$C9_PY" "$C9_DIR/06_independent/independent_tank.py" --case-file "$C9_DIR/06_independent/targeted_tank_audit_case.json" --dt 0.25 --out "$C9_REPRO/targeted_alternate.json"
```

정확 압력 추가 사례의 입력은 보존된 원래 CSV의 행/해시를 검증한다. 주 모델의 일부 값을 바꿔 최적화하는 명령이 아니라, 해당 입력의 재현이다. 새 hose 계산을 대신 인용하려면 새 CSV/입력/사전 기준을 별도 버전으로 동결해야 한다.

`postprocess_coupled.py`는 `--results`, `--source`, `--out`을 받아 부분합집합·상경계·보수적 공급표 교차를 수행한다. `--source`는 명시적으로 선택한 표시 질량 필터 CSV다. 기본 source는 보존된03의540행이며 새03 계산에서 재생성한 파일을 쓰려면 그 경로와 해시를 별도로 기록한다. 독립 보충 감사와 정확 공급 감사는 기본적으로 보존 기준 결과를 읽으므로 해당 스크립트의 CLI 및 manifest 경로를 확인한다.

## 실패·계보·도구 한계

- `history/`는 과거 코드·입력·문서/형식 오류를 재현하는 자료다. 최신 주 경로는 현재 루트의 스크립트다.
- `INDEPENDENT_SUPPLEMENTS_R0`는 NumPy 논리값 JSON 저장 실패, R1은 직렬화 수정 후 실제 재실행이다. 방정식/기준을 완화하지 않았다.
- `INDEPENDENT_TANK_AUDIT_R0`의 감시 프로세스는 도구 연결 중단으로 사라졌다. 원시 계산 완료와 Linux 종료 상태0을 별도로 확인했고, 최대 메모리는 미확인이다.
- 실행 후 설명만 바뀐 BOM은 정확 옛 SHA와 맞는 바이트를 사후 복원하고 현 버전과 수치 동일성을 비교했다. 기록은02/06 history와 변경 원장에 있다.
- 전체 C9 ZIP은 계산 코드·C9 입력·원시 결과·출처 응답을 포함한다. C7/C8 원본/원본 ZIP과 실행 환경 자체는 중복 포장하지 않는다. `audit_hardware_lineage.py`의 과거 기준본 검사에는 원래 저장소의 C7/C8 파일이 필요하다.

## 문서 재생성

```bash
"$C9_PY" "$C9_DIR/07_release/build_pdf.py"
```

이 명령은 현재 PDF/미리보기를 갱신하므로 별도 사본에서 실행한다. 원본 보고서·PDF가 바뀌면 독립 최종 검토와 배포 manifest를 다시 생성해야 한다. 현재 검토본의 PDF에는 한국어 글꼴과 외부 출처 링크를 포함했다.
