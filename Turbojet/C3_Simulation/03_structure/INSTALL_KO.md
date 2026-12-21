# CalculiX 설치·재현

이 패키지는 Linux amd64에서 **실제 공개 FEA 솔버 CalculiX CrunchiX 2.20**을 사용한다. 공식 Debian `bookworm` 저장소의 `calculix-ccx_2.20-1_amd64.deb`와 `libspooles2.2_2.2-14_amd64.deb`를 현재 산출물의 `tools/root`에만 추출한다. 루트 권한·시스템 패키지 변경은 필요하지 않다. 패키지 URL·SHA256·실행파일 SHA256·라이선스는 `solver_manifest.json`에 고정했다.

Python 3.12.14, NumPy 2.3.5, Matplotlib 3.10.8에서 실제 실행했다. 원래 환경에는 Python 및 아래 시스템 라이브러리가 이미 있었다. Python 패키지가 없는 환경은 필요에 따라 별도 가상환경에 `requirements.txt`를 설치한다.

```bash
python3 -m venv tools/python-env
tools/python-env/bin/python -m pip install -r requirements.txt
ROTOR_PYTHON=tools/python-env/bin/python bash reproduce.sh
```

기존 Python에 NumPy/Matplotlib이 있으면 가장 짧은 전체 재현 명령은 다음과 같다.

```bash
bash reproduce.sh
```

다운로드한 deb·실행파일·전체 Debian 패키지 인덱스는 배포 저장소/ZIP에서 생략할 수 있다. 이 명령은 공식 URL에서 두 deb를 다시 받아 고정 SHA256을 확인하고 `tools/root`를 복원한다. 전체 16개 실제 솔버 작업과 79개 수치 검증, CSV/JSON, 그림을 다시 생성한다. 동일 환경에서 솔버 계산 시간 합계는 수십 초 이내였으며 네트워크/하드웨어에 따라 달라진다. 입력 deck/원시 출력은 `runs/`에 보관된다. 각 솔버 호출은 2스레드로 제한된다.

명령을 나누어 수행할 수도 있다.

```bash
python3 scripts/install_solver.py
python3 scripts/rotor_fea.py --stage all
python3 scripts/verify_and_plot.py
```

`--stage benchmarks`, `--stage c1`, `--stage regressions`는 해당 모델군만 재실행한다. `--stage postprocess`는 기존 요약 JSON/CSV를 다시 모으며 솔버를 실행하지 않는다. 솔버 소스까지 받으려면 `python3 scripts/install_solver.py --source`를 사용한다.

필요한 시스템 ABI는 glibc 2.34 이상, `libarpack.so.2`, `liblapack.so.3`, `libblas.so.3`, `libgfortran.so.5`, `libgcc_s.so.1`이다. `libspooles.so.2.2`는 설치 스크립트가 전용 경로에 복원한다. Debian 12의 시스템 패키지 이름은 `libarpack2 liblapack3 libblas3 libgfortran5 libgcc-s1 libc6`이고, Debian 13에서는 ARPACK 패키지 이름이 `libarpack2t64`다. 설치 스크립트는 누락 라이브러리를 검사하며 시스템에 임의 설치하지 않는다. 실제 사용한 시스템 버전은 `sources/runtime_versions.json`에 기록했다.

최초 다운로드는 허용 호스트가 `deb.debian.org`임을 `/etc/codex/network-policy.json`에서 먼저 확인했다. TLS 검증과 상속된 프록시/CA 설정을 유지했다. 자격증명 값이나 전체 환경변수를 읽거나 출력하지 않았다. 공식 Debian Release 서명은 환경의 Debian archive keyring으로 확인했고, Packages.xz SHA256 → deb SHA256이 일치했다. 서명 로그와 최소 검증 기록은 `sources/debian_release_signature.log`, `sources/debian_package_verification.json`에 있다.

이 재현 명령은 수치 계산을 재현한다. **허용 rpm·실제 재료 강도·운전 승인·제작 지시를 제공하지 않는다.**
