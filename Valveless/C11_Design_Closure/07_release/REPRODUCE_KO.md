# 재현

저장소 루트에서 실행한다. 원본 C7–C10은 읽기만 하며 C11 결과 폴더는 재생성된다. 보존한 R0 실패 원시와 `history/r0`는 덮어쓰지 않는다. 현재 채택 R1 원시를 보존하려면 먼저 별도 경로로 복사한다.

실행했던 환경: Python3.12.14, Cantera3.2.0, NumPy2.3.5, SciPy1.17.0, Matplotlib3.10.8. 이 환경에서는 `/workspace/.venvs/rocket-c8/bin/python`을 사용했다. 다른 컴퓨터에서는 해당 버전의 별도 가상환경을 만든 뒤 `python`으로 바꾼다.

```bash
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 /workspace/.venvs/rocket-c8/bin/python Valveless/C11_Design_Closure/02_nozzle_envelope/code/run_envelope.py
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 /workspace/.venvs/rocket-c8/bin/python Valveless/C11_Design_Closure/03_identifiability/run_demonstration.py
```

각 명령은 이 실행 환경에서1초 미만이었다. 보고된 수치는 새 solver의 수렴 비용이 아니라 작은 대수/국소 열역학 계산 비용이다. 계산 코드·입력·설치 물성 파일의 해시는 `02_nozzle_envelope/results/run_receipt.json`에 있다. 입력·게이트·물성 계수와 전체480행을 보존했다. 실제 엔진 CFD·연소·실험의 재현 명령은 제공한 적이 없으므로 그런 명령으로 소개하지 않는다.

독립 검산은 `06_independent`의 코드와 보고서를 따른다. 주 함수를 수입하거나 Cantera를 호출하지 않는 NASA7 구현이며, 같은 계수/C9 원자료를 공유하는 한계가 있다. C7/C10/C9에서 읽는 최소 수치 의존 파일은 배포 manifest에 명시한다. C7 Blender·전체 과거 C10 연구의 재현은 원래 저장소/배포본을 사용한다.

ZIP은 새 C11과 선택한 수치 의존 파일을 저장소 상대 경로로 담는다. 로컬 압축 해제 후 README/보고서를 먼저 읽고 해시 manifest와 대조한다. 외부 URL의 미래 접근 가능성을 해시로 보장하지 않는다. 문헌 보존본은 도구 추출문과 응답이며 원본 PDF 바이너리 아카이브가 아니다.
