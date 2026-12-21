# 재현과 재개

작업 디렉터리는 `/workspace/rocket-planer`다. 저장된 C6 결과도 감사 근거이므로 재실행할 때는 **새 case/output 디렉터리와 새로운 run ID**를 사용한다. 아래 근거 경로의 명령을 무조건 기존 출력 위에 반복하지 않는다. 원본 C5와 ThreeJS는 읽기만 한다.

먼저 기록된 `BASELINE.json`, `tool_lock.json`, 원본 parameter/geometry/input hash를 확인한다. 현재와 다르면 다른 버전으로 기록한다. 현재 solver/source/라이브러리 경로는 이 클라우드 작업공간에 종속되어 있다. 환경이 교체되면 동일 도구를 복구하고 해시·native 도움말·간단 검증을 다시 확인해야 한다.

| 분기 | 정확한 재현 근거 |
|---|---|
| Turbojet 저차·root/S3·음의 온도 |[reproduce/REPRODUCE_KO.md](../../Turbojet/C6_Verification/reproduce/REPRODUCE_KO.md), root `resource_pilot/jobs/C6_T_NEGT_*.json` |
| Valveless raw·native·변형 |[reproduce/COMMANDS_KO.md](../../Valveless/C6_Verification/reproduce/COMMANDS_KO.md), 각 case의 `c6_preparation_manifest.json` |
| Valved raw·native·변형 |[reproduce/COMMANDS_KO.md](../../Valved/C6_Verification/reproduce/COMMANDS_KO.md), 각 case의 `c6_preparation_manifest.json` |
| 독립 검산 |[독립 요약](independent_checks/REPORT_KO.md)에서 엔진별 독립 파서/명령으로 이동 |
| Blender 새 프로세스 감사 |공통 실행기 `Turbojet/C6_Verification/geometry/run_fresh_blender.py`, 각 engine `geometry/model_inventory.json` 및 root job의 실제 명령/입력 manifest |
| 전도/팽창6개 coupon |[structure 보고](../../Turbojet/C6_Verification/geometry/structure/REPORT_KO.md), `coupon_manifest_syntax_nset_wrap.json`, `C6_STRUCT_THERMAL_SYNTAX_FIX.json` |

기존 case를 검토할 때는 `0`, `constant`, `system`과 입력 manifest를 새 디렉터리에 복사하고 입력 hash를 확인한다. 원본 실패 exact 재현과 numerical retry는 물리·BC·격자를 유지한다. 이번 실패당 baseline1회+두 단일 변경 한도는 이미 사용했다. 새 원인과 별도 예산 없이 같은 실패를 재실행하는 루프를 만들지 않는다.

실제 native 명령·환경·deadline·input manifest SHA·실행 로그·exit code는 `resource_pilot/jobs/<RUN_ID>.json/.log`가 권위다. 최신 `run_job.py`에는 실제 memory/disk/inode admission과 관측된 saved-field positivity/로그/진전/deadline 감시가 있다. 모든 fault path를 시험한 supervisor로 인증한 것은 아니다. 모든 heavy mesh/CFD/FEA/compile job은 하나씩 수행했다. 향후 preCICE는 한 case의 모든 participant를 함께 실행하는 단일 job supervisor가 추가로 필요하다. 현재 단독 solver wrapper를 검증된 coupling supervisor로 사용하지 않는다.

현재100+100step 재시작 checkpoint는 `Valveless/C6_Verification/checkpoints/tube_restart_0p0002/`에 있다. manifest와 실제 old-time field를 보존했지만 연속200step과의 사전 동등성 시험은 FAIL이다. 따라서 이 checkpoint의 존재만으로 동일 계산을 이어갈 수 있다고 쓰지 않는다. 현재 원본/두 변형 실행은 중단 없이20ms를 계산했다. 그 full field는 매50µs 저장되었으며 solver substep 전체 예산을 포함한다고 주장하지 않는다. 가장 긴 단일 실행도 기록된 deadline 안에 끝났고, 성공한 장기 재시작은 없다.

환경·native 시험과 원시 입력을 복구한 뒤의 경량 인덱스 재생성 명령:

```bash
python Shared/C6_Verification/tools/build_common_ledgers.py
python Shared/C6_Verification/tools/summarize_resources.py
python Shared/C6_Verification/tools/assemble_campaign.py
```

이 명령들은 solver를 실행하지 않는다. 공통 대장과 상태 표를 다시 쓰므로 이미 최종 검토된 파일 해시가 달라진다. 재생성 후 새 artifact/review packet을 만들어 어떤 버전을 검토했는지 분리해야 한다. SHA 목록의 제외 범위는 artifact manifest에 명시되어 있다.

현재 묶음의 파일 바이트만 읽어서 확인하려면 `python Shared/C6_Verification/tools/freeze_artifacts.py --check`를 사용한다. `--check` 없이 실행하면 새 해시 목록을 쓰므로 최종 검토 후에는 새 버전으로 취급한다.

다음 actual3D/회전/접촉/연소 단계는 [NEXT_INPUTS_KO.md](NEXT_INPUTS_KO.md)의 선행 조건을 통과한 분기만 진행한다. 새 도구 설치·실제 형상 pilot의 비용을 측정하지 않았으므로 이 작은 wedge 비용으로 필요한 장기3D/FSI walltime을 약속하지 않는다.
