# C3 시스템 동역학 — 실제 SciPy 설치·실행 결과

**공식 PyPI에서 SciPy 1.17.0을 새로 내려받아 설치하고 `solve_ivp`를 실제 실행했다.** 이 폴더는 자작 오픈소스 차량 수요측 모델이다. SciPy는 공개 범용 수치해석 엔진이며, 이 모델이 압축기·터빈 맵을 가진 공개 터보제트 시뮬레이터라는 뜻은 아니다.

- [한국어 보고서](report_KO.md), [출처·범위](sources.md)
- [결과 JSON](results.json), [수치 검증표](verification.csv), [수렴 비교](convergence.csv)
- [가속·바람 PNG](plots/acceleration_and_wind.png), [정속 요구힘·질량 PNG](plots/hold_required_force_and_mass.png), [수렴 PNG](plots/solver_convergence.png)
- [설치 증거·공식 wheel SHA-256](provenance/engine_install.json), [wheel 재다운로드 소스](setup_engine.py), [실제 설치 로그](logs/pip_install.log)
- [모델](model.py), [시나리오 실행](run.py), [해석해 검증](verification.py), [자작 코드 MIT LICENSE](LICENSE), [SciPy 원본 라이선스](third_party/scipy_LICENSE.txt)

```bash
cd /workspace/work/turbojet_c3/04_dynamics
python setup_engine.py
.venv/bin/python run.py > logs/run_stdout.json 2> logs/run_stderr.log
```

현재 결과만 다시 만들 때는 두 번째 Python 명령으로 충분하다. 설치 스크립트는 `venv --system-site-packages`를 만들며, NumPy 2.3.5·Matplotlib 3.10.8은 기존 환경의 설치를 재사용했다. SciPy는 새 wheel을 `--ignore-installed --no-deps`로 실제 설치했다. 다른 환경의 의존성 전제는 [보고서](report_KO.md)에 있다. 모든 계산 스크립트는 BLAS/OpenMP 등의 스레드 수를 각각 1로 제한한다.

현재 원요구의 상태는 **미입증**이다. 수치 검증 30개가 지정 오차 안에 든 것은 ODE 구현과 수치해석의 검증이며, 실제 DIY 압축기·엔진·카트가 30kg·약15m/s·600초·50만원을 동시에 충족했다는 판정이 아니다.
