# C8 계산·검산 재현

프로젝트 루트(`/workspace/rocket-planer`)에서 실행한다. 다른 위치에서는 앞 경로를 실제 저장소로 바꾼다. 원본 결과는 덮어쓰지 않고 새 출력 폴더 이름을 사용한다. Python3.12, Cantera3.2.0, CoolProp7.2.0, NumPy2.3.5, SciPy1.17.0, Matplotlib3.10.8로 실제 실행했다. PDF에는 ReportLab4.4.9, PyMuPDF1.26.6, fontTools4.61.1 및 로컬 Noto CJK 글꼴이 추가로 필요하다.

## 1. 환경

```bash
python -m venv --system-site-packages /workspace/.venvs/rocket-c8
/workspace/.venvs/rocket-c8/bin/python -m pip install cantera==3.2.0 CoolProp==7.2.0
```

위 명령은 기존 환경에 설치된 NumPy/SciPy/Matplotlib를 사용한다. 새 컴퓨터에서는 requirements.txt의 해당 버전을 별도 설치하고 실제 버전을 확인한다. 네트워크 정책을 우회하지 않는다. 원시 NASA/HEOS 자료 및 라이브러리 버전·해시는03_thermochemistry/results/campaign_r1/data와run_receipt.json에 있다. 기존 결과를 읽는 검산은 그 저장 계수/원시 상태를 사용한다.

## 2. 순차 실행

```bash
python Valveless/C8_Fuel_Injector/07_release/run_job.py --seconds 1800 THERMO_REPRO_01 -- /workspace/.venvs/rocket-c8/bin/python /workspace/rocket-planer/Valveless/C8_Fuel_Injector/03_thermochemistry/run_thermochemistry.py --mode campaign --output /workspace/rocket-planer/Valveless/C8_Fuel_Injector/03_thermochemistry/results/reproduction_01
python Valveless/C8_Fuel_Injector/07_release/run_job.py --seconds 1800 FEED_REPRO_01 -- /workspace/.venvs/rocket-c8/bin/python /workspace/rocket-planer/Valveless/C8_Fuel_Injector/04_feed_dynamics/run_feed_screen.py --phase campaign --output reproduction_01
```

두 명령은 순차 실행한다. 첫 물성·평형 파일럿은`--mode pilot`, 공급 파일럿은`--phase pilot`로 실행할 수 있다. 상대 출력 이름의 공급 결과는04_feed_dynamics 아래에 생성된다. 실행기 job 이름도 재사용하면 안 된다. 운영 한도는 첫 campaign누적2시간·job30분·전체 cgroup메모리min(0.75L,L−2GiB)이며 초기 디스크 reserve를 유지한다. 이 실행기는 Linux cgroup v2와기록된 baseline을 사용한다. 다른 환경에서 먼저 새 자원 기준을 기록하고 한도를 검토한다.

## 3. 독립 검산

```bash
/workspace/.venvs/rocket-c8/bin/python Valveless/C8_Fuel_Injector/06_independent/review_thermochemistry.py --results /workspace/rocket-planer/Valveless/C8_Fuel_Injector/03_thermochemistry/results/campaign_r1 --output /tmp/C8_thermo_independent.json --solve-selected
/workspace/.venvs/rocket-c8/bin/python Valveless/C8_Fuel_Injector/06_independent/review_feed.py --results /workspace/rocket-planer/Valveless/C8_Fuel_Injector/04_feed_dynamics/results_r1 --output /tmp/C8_feed_independent.json --solve-selected
```

새로 생성한 결과를 검산하려면`--results`만 해당 출력으로 바꾼다. 주 계산 함수는 가져오지 않는다. 원시 상태 전체 재구성과 별도 해법 표본 검산을 구별한다. 반환 코드0과JSON의`pass:true`를 함께 확인한다. 정밀 값은 JSON/CSV를 사용하며 그림에서 재디지타이징하지 않는다.

## 4. 실제 실행과 실패 이력

THERMO_PILOT_R0는 외부time 프로그램 부재로 solver 시작 전 실패했고 Python resource기록으로 수정했다. THERMO_PILOT_R1은 확장 에탄올 초기화에서 실패했다. THERMO_SEED_DIAGNOSTIC_R0는 재현/생성물 초기화/다른 solver를 비교했고, THERMO_PILOT_R2 및 THERMO_CAMPAIGN_R1은 수정된 초기화로 완료했다. 최초 계산 코드와 입력은03/history에 남아 있다.

FEED_PILOT_R0는 최종 JSON에 NumPy스칼라를 직렬화할 때 실패했고 FEED_PILOT_R1/FEED_CAMPAIGN_R1은 수정 후 완료했다. 수치 식·입력·기준은 유지했다. 첫 코드 스냅샷은04/code_archive에 있다. INDEPENDENT_THERMO_R0와INDEPENDENT_FEED_R0는 별도 구현으로 실제 실행했다. 로그·자원·반환코드·명령/코드 해시는jobs/각job/receipt.json에 기록했다.

이 재현은 기존 모형의 재계산이다. 물리 시험·CFD·새 부품 사용 승인으로 바뀌지 않는다.
