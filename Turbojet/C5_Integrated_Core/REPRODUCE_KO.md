# 재현 명령과 실행 범위

기준은 `shared/parameters.json` 하나입니다. 숫자를 수정한 시험은 별도 복사본/새 해시로 구분하십시오. 아래 명령은 저장소 루트 `/workspace/rocket-planer`에서 시작합니다. 경로에 C5를 붙인 것은 실행 위치 혼동을 피하기 위해서입니다.

## 수치 계산을 별도 폴더에서 다시 실행

필수: Python3.12, NumPy2.3.5, SciPy1.17.0. 그림 재생성에는 Matplotlib3.10.8이 필요합니다. 현재 환경에서는 이미 설치되어 있습니다. 설치 위치/해석기 경로는 `00_audit/software_versions.json`에 있습니다.

```bash
python Turbojet/C5_Integrated_Core/reproduce.py --out /tmp/c5-fresh-replay
```

출력 폴더는 비어 있어야 합니다. B 압축기 → C 손실망 → A 반복 연결 → 새 A 근에서 D 상태 생성 → D 공기/연료/열 → F 별도 식 재계산 순으로 실행합니다. 원래 결과의 수치와 정확히 비교하고 로그·반환코드·실행시간·해시·판정을 새 폴더에 저장합니다. 저장된 공유 입력과 기존 BLEND를 수정하지 않습니다. 저장 원본에 대한 F 검산은 새 계산과 원본이 일치한 후 실행됩니다. 동일한 물리 가정을 쓰는 계산 재현이며 실물 검증이 아닙니다.

재현 프로그램의 `PASS`는 수치와 **기존 실패 판정까지 동일하게 재현**했다는 뜻입니다. 독립 국소근 좌표는 사전 `max(상대1e−8×|값|, 절대1e−9)` 기준에서13/27개가 실패합니다. 저장 입력의 산술 재생과 방정식 잔차 검사는 별도로 통과합니다. 새 출력 `observed_verification_gates`에 이 FAIL을 보존하며 전체 품질 통과로 바꾸지 않습니다. 초기에 사전 고정 근거가 없는1e−5 좌표 기준을 쓰던 검산은 철회하고 감사 이력으로 분리했습니다.

이 작업에서 실제로 수행한 재현 결과와 로그는 `08_integration/reproduction_check/`에 보존합니다.

## Blender 후보와 그림 재생성

필수: Blender4.3.2, Python용 manifold3d3.5.1/NumPy. Blender Python의 경로 설정과 정확한 명령은 `06_geometry/README_KO.md`를 따르십시오. E 코드가 새 프로세스 재열기/실제 저장 메시/GLB를 검사하며 생성·검사 코드는 `06_geometry/tools/`에 있습니다.

```bash
blender -b --python Turbojet/C5_Integrated_Core/06_geometry/tools/generate_geometry.py -- --parameters Turbojet/C5_Integrated_Core/shared/parameters.json --variant minimal_change
blender -b --python Turbojet/C5_Integrated_Core/06_geometry/tools/generate_geometry.py -- --parameters Turbojet/C5_Integrated_Core/shared/parameters.json --variant performance_candidate
```

이 명령은 **C5 후보 출력만 재생성**하므로 완료된 검토 묶음을 보존하려면 저장소의 별도 복사본에서 실행하십시오. 생성 뒤 새 Blender 프로세스 재열기와 독립 F 간섭 검사가 필요합니다. 계산 경계 cap·표시 절개·물리 고체를 구분해야 합니다. 실제 터빈/베어링/씰/미립화기를 보완하는 명령이 아닙니다.

## 로컬 뷰어

`06_geometry/viewer/dist/index.html`은 7개 GLB와 표시 코드를 포함한 로컬 파일입니다. 파일 직접 열기가 제한된 브라우저에서는 다음처럼 localhost에서 열 수 있습니다. 외부 게시가 아닙니다.

```bash
python -m http.server 8767 --bind 127.0.0.1 --directory Turbojet/C5_Integrated_Core/06_geometry/viewer/dist
```

브라우저에서 `http://127.0.0.1:8767/`를 엽니다. 현재 작업 환경에서 E가 같은 포트로 서버를 실행한 상태라면 재실행할 필요가 없습니다. 저장된 viewer 검사에는 최초 로드 후 offline에서도 형상/역할 전환, 모바일 폭, 실제 GLB 다운로드와 원본 바이트 일치를 확인한 결과가 있습니다. Chrome/Playwright 재현은 서버를 켠 뒤 다음 명령으로 실행합니다.

```bash
python Turbojet/C5_Integrated_Core/08_integration/check_local_viewer.py
```

## 실패 CFD의 재현

필수: OpenFOAM v1912. 이번 실행에서는 기존 설치 `/workspace/work/turbojet_c3/02_cfd/tools/openfoam`을 사용했습니다. 다른 환경에서는 같은 버전을 설치하고 `C5_OPENFOAM_ROOT`를 지정하십시오. 환경 설정은 `04_diffuser/foam_env.sh`, 실제 버전/입력/실행 로그는 `04_diffuser/cfd/cases/*/*/log.rhoPimpleFoam`과 `04_diffuser/cfd/log.final_all_cases`에서 확인할 수 있습니다.

```bash
bash Turbojet/C5_Integrated_Core/04_diffuser/run_cfd.sh
python Turbojet/C5_Integrated_Core/04_diffuser/summarize_cfd_failures.py
python Turbojet/C5_Integrated_Core/04_diffuser/audit_geometry_correspondence.py
```

이 명령은 **알려진 negative-T 실패를 다시 실행**합니다. 기존 case/log를 보존하려면 별도 복사본에서 실행하십시오. solver fatal/미수렴은 설계 합격이 아닙니다. 실제 원시 입력·격자·로그·마지막 필드는 `04_diffuser/cfd/cases/`에 이미 포함했습니다. 재실행 없이 감사할 수 있습니다. CFD는 S2→S3 정지 부분모델이며 rotor/공동/연소를 포함하지 않습니다.

## 보고서와 해시

```bash
python Turbojet/C5_Integrated_Core/08_integration/build_integration.py
python Turbojet/C5_Integrated_Core/08_integration/render_report.py
python Turbojet/C5_Integrated_Core/08_integration/check_report.py
python Turbojet/C5_Integrated_Core/08_integration/finalize_manifest.py --verify
```

보고서 PDF/HTML에는 Markdown3.11/WeasyPrint70.0과 Noto Sans CJK 글꼴이 필요합니다. 이 환경에서 해당 보고서 패키지는 `/workspace/work/report_deps`에 별도 설치돼 있습니다. 다른 환경에서는 requirements의 optional report 패키지를 설치하십시오. 전체 해시의 새 생성은 검토자가 명시적으로 실행하는 `finalize_manifest.py`(옵션 없음)이며, `--verify`는 읽기 전용으로 현재 파일을 확인합니다. 생성 뒤 파일이 바뀌면 원래 검토 묶음과 다른 버전입니다.

`shared/freeze_parameters.py`는 R1 초안 제안 통합 이력으로 일반 재현에 쓰지 않습니다. 현재 동결 입력을 자동 덮어쓰지 않게 기본 실행을 막았습니다. R1.1 감사 스냅샷도 활성 입력이 아닙니다.
