# C7 R1 재현과 파일 역할

모델·도면·검증은 `01_parameters/master.json`의 동일한 SHA에서 출발한다. 현재 SHA는 `8ca402aa73bad6076f3a043d9ae8d182d15407c93b94ac2c8b6397743f480146`이다. 수정하려면 새 리비전/변경 이유와 이전 바이트를 보존하고 모든 파생 파일을 재생성한다. 기존 성공 결과의 SHA만 새 값으로 덮어쓰지 않는다.

## 환경과 범위

실제 사용 버전은 [runtime.json](runtime.json) 및 [CAD 도구 버전](../02_cad/tool_versions.json)에 있다. Python3.12.14, Blender4.3.2, CadQuery2.7.0/OCP7.8.1.1.post1, NumPy2.3.5, SciPy1.17.0, ezdxf1.4.4, ReportLab4.4.9, PyMuPDF1.26.6, fontTools4.61.1을 사용했다. Linux CPUquota는4CPU상당, 메모리 한도16GiB였다. 실행 로그의 실제 RSS/시간과 사전 admission 기준을 함께 남겼다. 다른 OS/빌드에서 수치/내보내기 바이트까지 같다는 보장은 없다.

생성기에는 한국어 글꼴의 로컬 NotoCJK 원본과 TrueType 변환 코드가 필요하다. 배포 PDF/PNG는 이 도구 없이 열 수 있다. 글꼴 라이선스는 `03_drawings/assets/`에 포함했다. 전체OS/바이너리 환경 이미지는 포함하지 않았다.

이 재현은 CAD·도면·조건부 산술·기하/변환 검사다. OpenFOAM/반응해석/FSI/열간 엔진 실행을 수행하는 명령이 아니다. ZIP에는 C7 산출물과 직접 참조하는 선택된 C5/C6 근거 파일을 포함한다. 이전의 전체 수GiB CFD 캠페인은 포함하지 않으며, C6 전체 검증을 이 ZIP으로 재현했다고 주장하지 않는다. 기존 저장소에서는 원본 파일을 보존하고 C7 폴더를 사용한다. 별도 추출 디렉터리에서는 `Valveless/`와`Shared/`가 있는 최상위 디렉터리를 작업 디렉터리로 삼는다.

## 생성 순서

재생성은 해당 C7 출력 파일을 다시 쓴다. 검토 바이트를 남기려면 별도 작업 복사본에서 실행한다. 두 무거운 CAD/Blender 작업은 동시에 실행하지 않는다. 실제 제출본은 [run_build_job.py](run_build_job.py)로 직렬 실행·시간/메모리/디스크를 감시했다. 명령만 성공해도 고온 성능이 합격되는 것은 아니다.

```bash
python Valveless/C7_Fabrication/02_cad/generate.py --master Valveless/C7_Fabrication/01_parameters/master.json --expected-sha 8ca402aa73bad6076f3a043d9ae8d182d15407c93b94ac2c8b6397743f480146 --out Valveless/C7_Fabrication/02_cad
python Valveless/C7_Fabrication/04_manufacturing/build_manufacturing.py
python Valveless/C7_Fabrication/04_manufacturing/verify_dxf_readback.py
python Valveless/C7_Fabrication/05_systems/check_system_sensitivities.py
python Valveless/C7_Fabrication/05_systems/validate_systems_package.py
python Valveless/C7_Fabrication/03_drawings/build_drawings.py
blender --background --factory-startup --python Valveless/C7_Fabrication/02_cad/blender_exports.py -- --index Valveless/C7_Fabrication/02_cad/visual_export_manifest.json --mode build
blender --background --factory-startup --python Valveless/C7_Fabrication/02_cad/blender_exports.py -- --index Valveless/C7_Fabrication/02_cad/visual_export_manifest.json --mode reopen
python Valveless/C7_Fabrication/02_cad/verify_glb.py --index Valveless/C7_Fabrication/02_cad/visual_export_manifest.json
python Valveless/C7_Fabrication/02_cad/verify_chord_bounds.py --index Valveless/C7_Fabrication/02_cad/visual_export_manifest.json
```

위 마지막 곡면 오차 검사는 해석적 지지 곡면에 대한 삼각형 전체의 거리 상한과 서비스 구멍 경계의 현 오차를 다룬다. 유한 트림면 전체의 Hausdorff 거리를 증명한 것은 아니다. 해당 제한을 삭제하지 않는다.

## 독립 읽기와 검산

```bash
python Valveless/C7_Fabrication/06_verification/audit_step_package.py
python Valveless/C7_Fabrication/07_release/readback_roles.py
```

첫 명령은 저장 STEP21개를 주 생성기 함수 없이 읽고 별도 해석값·접촉/겹침·두 개구를 비교한다. 동일한 OCCT 설치 커널 사용의 한계가 있다. 두 번째 명령은 모델 역할4개를 **각각 새 Blender 프로세스**에서 읽어 `06_verification/fresh_blend/<role>/raw.json`과 원시 월드 삼각형을 저장한다. 원본BLEND를 저장하거나 수정하지 않는다.

각 역할의 별도 GLB 비교는 다음 형식이다. `<role>`은 `physical_full360`, `presentation_cutaway`, `fluid_full360`, `fluid_boundary_roles` 중 하나다. 파일 이름과 단위를 임의 변경하지 않는다.

```text
python Valveless/C7_Fabrication/06_verification/independent_mesh.py --glb Valveless/C7_Fabrication/02_cad/GLB/C7_<role>.glb --blend-raw Valveless/C7_Fabrication/06_verification/fresh_blend/<role>/raw.json --out Valveless/C7_Fabrication/06_verification/independent_<role>_mesh.json
```

그 밖의 PDF/패턴/시스템 별도 검산은 `06_verification/REPORT_KO.md`의 실제 실행 명령과 파일 해시를 따른다. 인쇄1:1은 PDF 벡터의 디지털 단위 검사와 실제 출력물100mm 체크바 측정을 구분한다. 디지털 검사는 프린터 보정을 대신하지 않는다.

## 물리/표시/유체 역할

`C7_physical_full360.blend`는 실제 금속8부품, `C7_presentation_cutaway.blend`는 설명용 절개다. `C7_fluid_full360.blend`는 개구 수학면을 포함한 폐합 체적이며, `C7_fluid_boundary_roles.blend`는 열린 벽과두 개구면을 분리한다. 수학적 mouth cap을 금속으로 제작하거나 절개면을 실제 유체 경계로 사용하지 않는다. P008은 실제 냉간 서비스 캡이며 이 mouth cap과 다르다.

STEP은mm, Blender/GLB 좌표는m다. Blender 표시 단위mm와 실제 저장 좌표m를 혼동하지 않는다. GLB의Y-up은 저장/비교 시 한 번만 변환한다. `STEP/local`은 부품 기준좌표, `STEP/assembled_parts`는 배치된 월드좌표이므로 조립변환을 두 번 적용하지 않는다.

## 실패와 보존

초기 비적응 체적 적분 실패와 R0 출력을 삭제하지 않았다. `02_cad/failed_attempts`·`07_release/jobs`·`07_release/history`에서 실패/재현/변경 이유를 확인한다.1.0mm R0의 성공 검사는 현재1.5mm R1의 성공 증거가 아니다. 사전 디지털 허용오차는 `06_verification/predeclared_gates.json`에서 그대로 유지했다.

`ARTIFACT_MANIFEST.json`은 포함 파일의 개별SHA, `DOWNLOAD_SHA256.txt`는 다운로드ZIP 해시다. 자기 자신과 ZIP을 manifest에 재귀적으로 포함하지 않는다. ZIP를 새로 만들면 ZIP 해시도 새로 기록해야 한다. GitHub 커밋/푸시는 이 C7 작업에서 수행하지 않았다.
