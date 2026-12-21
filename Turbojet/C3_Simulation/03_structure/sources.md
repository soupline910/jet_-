# 출처·다운로드·라이선스·추적

확인일2026-10-21 UTC. 원문/모델 입력은 읽기 전용으로 확인했으며 이 하위 작업은 Git·원본 저장소 변경·외부 게시를 수행하지 않았다.

| ID | 출처 | 확인·용도 |
|---|---|---|
|S01|작업 저장소 `Shared/Blender/generate_concepts.py`, `Turbojet/03_turbojet_concept.blend`, `Turbojet/C2_Engineering/03_rotor/report_KO.md`|C1 치수/64분할/실원판·축 중첩/상징 날개/원심응력 기준식. 코드/파일 SHA256 및 원문 발췌는 `sources/input_provenance.json`, `sources/C1_geometry_source_excerpt.py.txt` |
|S02|[공식 Debian CalculiX 디렉터리](https://deb.debian.org/debian/pool/main/c/calculix-ccx/)|실제 `calculix-ccx_2.20-1_amd64.deb` 다운로드·로컬 추출·실행. 패키지의 upstream 홈페이지는 `http://www.calculix.de`. 실제 받은 것은 공식 Debian 바이너리다 |
|S03|[공식 CalculiX deb](https://deb.debian.org/debian/pool/main/c/calculix-ccx/calculix-ccx_2.20-1_amd64.deb)|SHA256 `a448239f3caf5a324f9589a636e595e3e676153489f75843e509decb6809f346` |
|S04|[공식 SPOOLES deb](https://deb.debian.org/debian/pool/main/s/spooles/libspooles2.2_2.2-14_amd64.deb)|SHA256 `51faa6a5aad9aba20beadffba5d4d9e28fa7a5ef426a1d4fa16c825fd80034a0`. 누락된 라이브러리를 전용 경로에 복원 |
|S05|[공식 CalculiX 2.20 소스](https://deb.debian.org/debian/pool/main/c/calculix-ccx/calculix-ccx_2.20.orig.tar.bz2)|실제 다운로드 SHA256 `b9a6075e181a777bbcfadd3ad21a70749dfdbb439373df3b4895cd2f438343ab`. `dloads.f`의 CENTRIF 파싱, `bodyadd.f`의 하중 타입, `e_c3d.f`의 `om=omx*rho` 및 축에 수직인 원심력, `elements.f`의 CPS8/C3D20R 분류, `ccx_2.20.c`의 버전 STOP 확인 |
|S06|[Debian bookworm Release](https://deb.debian.org/debian/dists/bookworm/Release), [서명](https://deb.debian.org/debian/dists/bookworm/Release.gpg), [Packages.xz](https://deb.debian.org/debian/dists/bookworm/main/binary-amd64/Packages.xz)|Debian archive keyring 기반 Release 서명 확인, Packages.xz SHA256 대조, 공식 인덱스와 두 deb SHA256 일치. 최소 검증 기록 및 서명 로그 보관 |
|S07|CalculiX 공식 deb의 `usr/share/doc/calculix-ccx/copyright`, Debian 시스템 `/usr/share/common-licenses/GPL-2`|GPL-2-only 본문과 Debian 패키징 고지, 내장 일부 LAPACK BSD 고지. `licenses/calculix-ccx.copyright`, `licenses/GPL-2.txt` 보관 |
|S08|SPOOLES 공식 deb의 `usr/share/doc/libspooles2.2/copyright`|배포 전체가 public domain이며 보증 없음. `licenses/libspooles2.2.copyright` 보관 |

추출된 `ccx` 실행파일 SHA256은 `81c2328069d346262e6327941d598f9f5746a5a4d71eda378ea300f35ef4ed5f`다. 개별 실행의 `execution.json`에도 기록했다. 세 서명은 환경에 설치된 Debian archive keyring으로 암호학적으로 확인됐으며 GPG의 일반적인 개인 trust 인증이 없다는 메시지도 원문 로그에 보존했다.

해석식은 S01 C2 실원판식에서 출발해 방사 평형·평면응력 구성식·자유 내외주 조건으로 원환판까지 독립 정리했다. FEA 결과를 정답으로 사용해 기준식을 맞추지 않았다. `scripts/rotor_fea.py::theory()`와 실제 외부 `ccx` subprocess는 별개의 계산 경로다. 응력 외삽/절점 평균/유한 두께/다각형 외곽의 차이는 보고서에 구분했다.

수행 환경의 status connector는 두 번 모두 `The environment configuration changed. Try again.`을 반환했다. 해당 응답을 자격증명 준비 완료로 해석하지 않았다. 실행 환경의 비밀 없는 네트워크 정책을 실제 확인해 허용된 공식 호스트를 상속 프록시/TLS 검증 경로로 사용했다. 자격증명 값·비밀 파일·전체 환경변수는 읽거나 출력하지 않았다. 관련 최소 기록은 `sources/network_policy_summary.json`이다.

이 출처와 숫자는 솔버/기하/수치 검증을 추적하기 위한 것이며 실제 소재 인증·제작 적합성·허용 rpm의 출처가 아니다.
