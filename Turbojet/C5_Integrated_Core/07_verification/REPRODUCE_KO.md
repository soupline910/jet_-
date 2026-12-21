# 독립 검증 재현

독립 검증 파일만 재작성한다. 설계 코드/동결 파라미터/주 결과는 읽기 전용으로 사용한다. 현재 입력은 C5-R1.3 SHA `4efaf0a9392704611e7d11cc54700beeff8bbe1e4c341bf5e0fe0059f56ce2da`다.

저장소 `/workspace/rocket-planer`에서 전체 명령:

```bash
bash Turbojet/C5_Integrated_Core/07_verification/run_independent_checks.sh
```

필요 환경은 Python3.12/NumPy2.3.5/SciPy1.17.0와 Blender4.3.2다. 독립 원시 CFD 리더는 저장된 ASCII OpenFOAM 필드를 읽으므로 후처리 재현에 solver 재실행이나 OpenFOAM 설치가 필요하지 않다. Blender 메시 추출은 `-b -t 1`, 수치 BLAS는1 thread다. 새 원시 CFD/성능 시험을 실행하는 명령이 아니다.

스크립트의 종료코드0은 **재생 절차가 완료됨**을 뜻한다. 결과 게이트 전체가 PASS라는 뜻이 아니다. 정상적으로 재현된 최종 분류는 `system_replay.status=FAIL`(사전 국소근 좌표 일치13/27 실패), `saved_state_arithmetic_gate=PASS`, `local_root_convergence_gate=PASS`, `local_root_coordinate_gate=FAIL`, CFD9건 `FAIL`, momentum/static-feed `INSUFFICIENT`다. 다른 분류가 나오면 입력/코드 해시와 원시 데이터를 먼저 대조해야 한다.

각 단계는 독립 실행도 가능하다:

```bash
OPENBLAS_NUM_THREADS=1 python Turbojet/C5_Integrated_Core/07_verification/independent_components.py
OPENBLAS_NUM_THREADS=1 python Turbojet/C5_Integrated_Core/07_verification/independent_system.py
OPENBLAS_NUM_THREADS=1 python Turbojet/C5_Integrated_Core/07_verification/audit_momentum_transfer.py
OPENBLAS_NUM_THREADS=1 python Turbojet/C5_Integrated_Core/07_verification/independent_cfd.py --cases-root Turbojet/C5_Integrated_Core/04_diffuser/cfd/cases --out Turbojet/C5_Integrated_Core/07_verification/cfd_replay.json
python Turbojet/C5_Integrated_Core/07_verification/audit_cfd_contract.py
python Turbojet/C5_Integrated_Core/07_verification/summarize_geometry.py
python Turbojet/C5_Integrated_Core/07_verification/audit_revision_invariance.py
python Turbojet/C5_Integrated_Core/07_verification/build_verification_report.py
```

`summarize_geometry.py`는 전체 스크립트가 먼저 만든 `/workspace/work/c5/f/*_final_dump.json`이 필요하다. 원시 추출기는 저장 BLEND를 열어 평가 메시를 읽고 저장하지 않는다. source SHA 전후를 비교한다. `audit_geometry.py`는 별도 GLB parser로 실제 buffer/transform을 읽고 Blender 추출 정점과 양방향 비교한다. `check_geometry_contract.py`와 `check_rotor_clearance.py`는 E 생성기를 import하지 않고 실제 저장 삼각형에 질의를 한다. 각 JSON의 source SHA가 현재 파일과 같은지 최종 요약에서 다시 확인한다.

기존 NASA 원문 추출 응답/공식 페이지 위치는 `sources/`에 보존돼 있다. 인터넷 조회를 반복하는 명령은 이 스크립트에 없으며 NASA 예제 수치만 별도 재계산한다. 필수 source/주 코드/독립 코드/산출물의 최종 SHA는 `verification_manifest.json`에 기록한다. 과거 실패 증거 `failed_geometry/`는 재생 명령이 덮어쓰지 않는다.

R1.2 보고서/재생/게이트/manifest는 `prior_revisions/C5-R1.2/`에 보존했다. revision 비교에는 그 증거와 같은 archive의 `raw_mesh_dumps/*.json.gz`를 읽는다. 압축 파일은 이전 F raw 정점·개수·폐쇄·체적 추출물을 그대로 보존하며 새 추출물을 다시 만들어 대조할 수 있다. 이전 face connectivity arrays는 F가 보존하지 않아 topology-byte 불변성 주장과 구별한다. R1.3의 pressure-profile 단일화 gate는 실제0/p·k·omega 및 transport Pr/μ를 canonical shared값과 대조해 판정한다.
