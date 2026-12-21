# 공개 소프트웨어·입력 출처와 설치 기록

2026-10-21 UTC에 실제 다운로드·해시 검사·로컬 추출·실행했다. 원본 저장소는 수정하지 않았다. 작업 디렉터리는 `02_cfd`다. 작업 사용자는 UID 1000이며 root가 아니다. Docker 서버 28.4.0 접근은 확인했으나 이 해석은 Docker를 사용하지 않았다.

다운로드 전에 `/etc/codex/network-policy.json`을 읽어 restricted HTTP 정책의 `deb.debian.org` 허용을 확인했다. 상속된 proxy와 TLS 검증을 유지했으며 자격증명이 필요 없는 공개 Debian 저장소를 사용했다. 환경 상태 도구는 두 번 모두 `The environment configuration changed. Try again.`을 반환했으므로 해당 도구의 준비상태 확인에 성공했다고 주장하지 않는다. 실제 HTTPS 다운로드가 성공했다.

| 항목 | 실제 취득 URL | 버전·무결성 |
|---|---|---|
| Debian 공식 패키지 인덱스 | https://deb.debian.org/debian/dists/trixie/main/binary-amd64/Packages.gz | 2026-10-21 다운로드; openfoam/libopenfoam의 파일명·SHA256 확인 |
| OpenFOAM 실행 파일 | https://deb.debian.org/debian/pool/main/o/openfoam/openfoam_1912.200626-3+b1_amd64.deb | 24,123,176 bytes; SHA256 `79959979587cae196dc92024e97501dc244768e1a36d75858776cb1fd49d386c` |
| OpenFOAM 라이브러리 | https://deb.debian.org/debian/pool/main/o/openfoam/libopenfoam_1912.200626-3+b1_amd64.deb | 45,434,872 bytes; SHA256 `3ee623d08b2eb38caa06aa1bf608f7df83ef858d79fe010a70be70089a046ce6` |
| 공식 Debian 소스 설명 | https://deb.debian.org/debian/pool/main/o/openfoam/openfoam_1912.200626-3.dsc | 다운로드한 원문 `sources/openfoam_1912.200626-3.dsc` 보존 |
| Debian 배포 upstream 원본 소스 | https://deb.debian.org/debian/pool/main/o/openfoam/openfoam_1912.200626.orig.tar.bz2 | 45,040,979 bytes; SHA256 `c75ca0f04cc4f49708296c1926cbde9d0138b3fef298fed54270dfe29e2df404`; .dsc의 값과 일치 |
| upstream 프로젝트 | https://openfoam.com/ | Debian copyright 및 원본 소스가 가리키는 공식 홈페이지 |

파일 SHA256은 HTTPS로 받은 Debian 인덱스/.dsc의 값과 대조했다. 이 작업에서 Debian InRelease 또는 .dsc의 PGP 서명을 별도로 검증하지 않았으므로 저장소 서명 검증까지 완료했다고 표시하지 않는다.

사용한 실행 파일은 `rhoSimpleFoam`, `blockMesh`, `checkMesh`, `mapFields`(실패한 정밀격자 초기화 시도), `foamToVTK`다. `tools/solver_version.txt`의 실제 출력은 `OpenFOAM- (1912)`, `patch=200626`, `label=32;scalar=64`다. 도움말 실행에 이어 실제 6개 CFD case가 2500회 반복과 `End`까지 완료되었다. 실행 파일별 SHA256은 `tools/binary_hashes.json`, 호스트 런타임 패키지는 `tools/host_runtime_packages.txt`, 실제 링크 정보는 `tools/ldd.rhoSimpleFoam.txt`에 있다.

**공식 소스에 포함된 문서**

별도 최신 문서를 추정하지 않고 다운로드한 동일 v1912 소스의 Doxygen 설명·경계조건 코드·공식 tutorial을 읽었다. 사용·보존한 파일은 `sources/upstream/`에 있다. 각 파일의 원본 archive 내부 경로와 SHA256은 `sources/source_file_hashes.json`에 기록했다.

- `applications/solvers/compressible/rhoSimpleFoam/rhoSimpleFoam.C`: 정상 압축성 solver의 설명과 방정식 구성.
- 같은 디렉터리의 `pEqn.H`: 압력 보정, 질량 flux `phi`, 압력/밀도 완화, 속도 보정.
- `src/finiteVolume/fields/fvPatchFields/derived/totalPressure/totalPressureFvPatchScalarField.{H,C}`: 압축성 총압 조건과 `psi`, `gamma`의 의미.
- `src/finiteVolume/fields/fvPatchFields/derived/totalTemperature/totalTemperatureFvPatchScalarField.{H,C}`: 총온 조건.
- `src/finiteVolume/fvMesh/fvPatches/constraint/wedge/wedgeFvPatch.H`: 축대칭 wedge 제약.
- 공식 `tutorials/compressible/rhoSimpleFoam/aerofoilNACA0012/system/fvSolution`: solver/완화 설정의 참조. 성공 case의 정확한 값은 해당 case의 `system/fvSolution`이 최종 근거다.

라이선스는 Debian 배포 copyright 기준 기본 `GPL-3+`; 일부 gzstream 파일은 `LGPL-2.1+`다. `tools/openfoam_copyright.txt`와 `tools/COPYING.GPL-3`에 원문을 보존했다. 원본 소프트웨어의 무보증 조건은 이 해석의 정확도를 보장하지 않는다.

**기존 C1/C2 입력**

저장소 HEAD `4eded97eeffc05f18f5fb939c2ef2b85432d33b1`. `input_provenance.json`에 생성 코드, 저장 .blend, 조건부 A JSON의 SHA256이 있다. 별도 형상 담당자가 실제 저장 메시 단면을 감사한 `../01_geometry/realmesh_audit.json`, `../01_geometry/sections.json`과 교차 확인했다. 생성코드의 상징적 터빈 블레이드나 절개 표현을 검증된 엔진 유로로 간주하지 않았다.

**재설치**

Debian trixie amd64와 호환되는 런타임 라이브러리 및 `dpkg-deb`, Python이 필요하다. `tools/packages.json`의 URL·버전·SHA256을 고정하여 다음을 실행한다. root, apt 전역 설치, Docker가 필요 없다.

```bash
cd 02_cfd
python tools/install_openfoam.py
source tools/foam_env.sh
rhoSimpleFoam -help
```

설치 스크립트는 원래 실행에서도 사용한 `dpkg-deb -x tools/downloads/<pinned-file>.deb tools/openfoam`을 수행한다. 임의의 최신 버전으로 대체하지 않는다. 기본 다운로드·설치 위치는 스크립트 자신의 디렉터리 기준이다. 모든 계산은 serial, `OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, `MKL_NUM_THREADS=1`로 수행했다.
