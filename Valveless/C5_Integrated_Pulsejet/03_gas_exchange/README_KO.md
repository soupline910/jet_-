# 무밸브식 가스 교환·냉간 CFD

**실제4개 OpenFOAM 비정상 실행을 보존했으며, 완성 엔진 검증·GCI는 제공하지 않는다.** 독립 gate 통과 case: 0/4. 총 엔탈피 기준과 작은 초기 음향 에너지 기준의 오차를 분리했다.

- [보고서](report_KO.md), [사전 gate](cfd_gates_predeclared.json), [실행 plan](run_plan_predeclared.json).
- [결과·실패 판정](results/numerical_validation.json), [case 비교](results/case_comparison.csv).
- [원본 CAD→CFD 차이](geometry_correspondence.json), [기하 계산](results/geometry_sections.csv).
- [1차 문헌](sources.md), [구조화 근거 장부](evidence_ledger.json).
- `cfd/cases/`: 실제 mesh, time0 p/T/U,50µs마다 p/T/U/rho/phi, 로그·exitcode. time0 rho=p/(RT),phi=0은 명시된 유도값이다.
- `cfd/failed_attempts/`: 함수 객체 runtime·driver preflight·물성/outer-corrector pilot 이력.
- [재현 파일 hash](provenance_sha256.json), [내부 일관성 확인](results/artifact_verification.json), [초기 직렬화 감사](results/initialization_serialization_audit.json).

저장된 결과만 후처리하는 명령:

```bash
cd /workspace/rocket-planer/Valveless/C5_Integrated_Pulsejet/03_gas_exchange
python gas_exchange_geometry.py
python compare_cold.py
python make_figures.py
python verify_gas_exchange.py
```

원본을 보존한 fresh reproduction:

```bash
python run_cold.py --output-root /workspace/work/p5_reproduce/valveless
python analyze_cold.py /workspace/work/p5_reproduce/valveless/cases/{coarse,medium,fine,medium_half_dt}
python compare_cold.py --cases-root /workspace/work/p5_reproduce/valveless/cases --output-root /workspace/work/p5_reproduce/valveless/results
```

`--all --output-root /workspace/work/p5_reproduce_both`는 두 package8개를 합쳐 최대2개 solver process로 실행한다. 기존 case 경로는 거절한다. 생성만 보려면 `--prepare-only`를 추가한다. 다른 입력은 `--parameters /path/new_parameters.json --allow-input-revision --output-root /fresh/path`로 명시하며, 그 결과는 P5-R1 검증본과 구별된다. 지원하는 surrogate 경계·가스 모형의 schema 검사는 유지한다.

설치된 **OpenFOAM v1912 patch200626**가 필요하다. 기본 환경 wrapper는 저장소의 `Turbojet/C5_Integrated_Core/04_diffuser/foam_env.sh`를 읽기 전용으로 재사용하며, 설치 위치는 `C5_OPENFOAM_ROOT`로 지정한다. 별도 설치의 wrapper는 `--foam-env /path/foam_env.sh`로 지정한다. 실행 경로와 binary hash는 provenance에 기록했다. Python은 NumPy·Matplotlib을 사용한다.

runtime 설치 provenance·download/source·GPLv3 고지는 기존 `Turbojet/C3_Simulation/02_cfd/tools/`의 `installation.json`, `packages.json`, `binary_hashes.json`, `COPYING.GPL-3`, `source_paths.txt` 및 `install_openfoam.py`를 참고한다. 원 설치의 실제 binary root는 `/workspace/work/turbojet_c3/02_cfd/tools/openfoam`다. 이 경로가 없는 새 환경은 먼저 같은 v1912 runtime을 설치하거나 자체 wrapper를 제공해야 한다. OpenFOAM 공식 배포·소스: [v1912](https://www.openfoam.com/news/main-news/openfoam-v1912), [OpenCFD 소스](https://develop.openfoam.com/Development/openfoam). 설치·재현 명령은 gate 통과를 보장하지 않는다.
