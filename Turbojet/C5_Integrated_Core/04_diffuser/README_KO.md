# 디퓨저·복귀·플리넘

**조건부 ROM 비교는 완료했으며 실제 CFD는 실패 기록으로 공개한다.** 최종 9개 OpenFOAM 실행은 모두 비물리 음의 온도로 종료했다. 수렴한 CFD 성능값·GCI·전체 코어 검증을 제공하지 않는다.

- [보고서](report_KO.md): 형상 선택, 전압/정압 정의, 손실 분해, vane 목 용량, CFD 실패와 범위.
- [원시 손실 비교](results/loss_comparison.json), [동일 총상태 CSV](results/common_boundary_loss_curves.csv), [가정 시나리오 CSV](results/assumption_scenarios.csv).
- [9개 실패 판정](cfd/numerical_validation.json), [실행별 CSV](cfd/failure_summary.csv), [벽 좌표 대응](cfd/geometry_correspondence.json).
- `cfd/cases/`: 실제 입력·mesh·시간별 p/T/U/rho/phi/난류 필드·checkMesh/solver 로그·exit code.
- `cfd/failed_attempts/`: porous 계통 대리, 정상 SIMPLE, LTS/fixedMean 진단의 실패 이력.
- [출처](sources.md), [사전 수치 gate](cfd_gates_predeclared.json).

```bash
python compare_losses.py
bash run_cfd.sh
python summarize_cfd_failures.py
python audit_geometry_correspondence.py
python make_figures.py
python verify_diffuser.py
```

첫 명령은 공유 parameters를 읽는다. CFD 명령은 현재 실패를 실제 다시 실행하는 명령이다. `C5_OPENFOAM_ROOT`로 v1912 설치 루트를 지정할 수 있다. `diffuser_model.evaluate()`는 A/B 계통 계산에 쓰는 S2→S3 API이며 연소기 압손이나 seal 공동 유동을 포함하지 않는다. R1.2 CAD에 추가된 backface cavity는 이번 CFD의 범위 밖이다.
