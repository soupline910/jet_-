# 독립 검증 재현

저장소 루트에서 실행한다. Python3.12/NumPy/SciPy와 Blender4.3.2가 사용되었다. 냉간 CAD Boolean 교집합 검사는 기존 환경의 Manifold3D 라이브러리(`/workspace/work/c5/e/deps`)를 사용한다. 주 계산·기하 함수를 import하지 않는다. Manifold3D가 없으면 교집합은 INSUFFICIENT이며 임의로 PASS하지 않는다.

```bash
python Valveless/C5_Integrated_Pulsejet/07_verification/run_independent_checks.py
python Valved/C5_Integrated_Pulsejet/07_verification/run_independent_checks.py
```

각 명령은 자기 엔진의 `07_verification/`만 작성한다. 새 Blender 프로세스가 원형 및 모든 후보 저장파일을 읽고 world 정점/face를 다시 추출한다. 원본이나 후보 Blend/GLB는 저장·수정하지 않는다. gzip 원시 추출은 내용과 헤더를 결정적으로 저장한다. 사전 수용기준은 재생성하지 않는다.

이미 확보한 독립 저장 추출에서 수치·메시 감사를 다시 실행하려면 `--skip-fresh-blender`를 사용한다. `--without-cfd`는 큰 원시 냉간 데이터 읽기만 생략하며 해당 과거 결과를 새 검증으로 간주하지 않는다. 개별 스크립트도 인수 없이 자기 폴더에서 실행할 수 있다. 실제 로그와 원시 산출물 해시는 `verification_manifest.json`에 보존된다.

현재 파일의 해시가 검증 당시와 같은지 확인:

```bash
python Valveless/C5_Integrated_Pulsejet/07_verification/run_independent_checks.py --check-manifest
python Valved/C5_Integrated_Pulsejet/07_verification/run_independent_checks.py --check-manifest
```

주 계산 자체의 별도 재현 명령은 각 엔진 `02_system/`, `03_gas_exchange/`, `04_valve_structure/`, `05_combustion_thermal/`, `06_geometry/`의 README/manifest를 따른다. 독립 검증의 PASS는 주 함수를 다시 호출해 얻은 같은 숫자만으로 부여하지 않았다. `independent_acoustics.py`는 다른 일반화 고유값/주파수 해법과 원시 장부, `independent_reed.py`는 모드의 닫힌 적분과 행렬지수/10점 quadrature, `independent_thermal.py`는 내측 온도 변수의 다른 근 찾기, `independent_cfd.py`는 독립 ASCII/다면체 체적 리더를 사용한다.

`FAIL`은 프로세스 실행 오류와 다르다. 재생 명령이 정상 종료해도 물리/수치 게이트의 실패가 그대로 `gate_results.json`에 남는다. 기존3204파일은 root가 시작 시 기록한 SHA256과 독립 비교하며, 새 파일 추가를 이유로 기존 SHA256SUMS를 수정하지 않는다. 실패 전 상태/의미는 `failed_states/`, 판정 변경 전 게이트는 `gate_history/`를 따른다.
