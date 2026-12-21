# 밸브식 C5 · 새 관로 형상과 로컬 3D

**실제360° 금속 조립체·표시용 절개·실제 가스 체적을 따로 저장했습니다.** 두 후보는 조건부 냉간 검토용이며 작동·추력·열내구·분무·제작은 검증되지 않았습니다.

- [로컬 3D HTML](viewer/dist/index.html) · [형상·경계 보고서](report_KO.md) · [검증 JSON](FINAL_GEOMETRY_VERIFICATION.json).
- [치수 도면](images/dimensions_and_sections.png) · [실제 단면](images/actual_mesh_sections.png) · [서비스관과 물리 캡](images/fuel_path_and_cold_cap.png) · [가정한 위상 화살표](images/gas_phase_assumed_arrows.png).
- [음향 길이 후보 전체 BLEND](candidate/acoustic_layout/acoustic_layout_lifted_physical_full360.blend) · [절개 BLEND](candidate/acoustic_layout/acoustic_layout_lifted_presentation_cutaway.blend) · [가스 BLEND](candidate/acoustic_layout/acoustic_layout_lifted_fluid_full360.blend).
- [최소 변경 폴더](candidate/minimum_change/) · [음향 길이 변경 폴더](candidate/acoustic_layout/) · [편집 재생성 검사](qa/intentional_parameter_edit_regeneration.json).

입력 `P5-R1`, SHA-256 `d630e9327610a5fa5f3f35a21a99c85a76565dac515d06cd6e14ccb84904b959`. 원본 BLEND·그림은 보존했습니다. 새 형상은 SI m, 화면 치수는 mm입니다. 전체 관로에서 프레임을 제외했습니다. 닫힌 리드 가스는2영역, 지정 들림 가스는1영역입니다. 들림은 FSI 검증 상태가 아닙니다. 연료 서비스관은 중공이지만 냉간 물리 캡으로 막았습니다.

로컬 실행은 `python -m http.server 8768 --bind 127.0.0.1 --directory viewer/dist` 후 `http://127.0.0.1:8768/`입니다. HTML은 자체 포함이며 외부 실행 요청이 없습니다. 관리형 Chromium의 파일 URL은 정책으로 차단되어 로컬 HTTP 후 오프라인 검사를 수행했습니다.

## 재생성

```bash
# 이 06_geometry 폴더에서 실행합니다. Blender 4.3.2, Node/npm, Chromium은 별도 설치합니다.
python -m venv .venv
. .venv/bin/activate
python -m pip install -r tools/requirements.txt
blender -b -t 2 --python-exit-code 1 --python tools/baseline_audit.py -- Valved baseline
python tools/normalize_geometry.py --parameters ../shared/parameters.json --out normalized_geometry.json --expected-sha d630e9327610a5fa5f3f35a21a99c85a76565dac515d06cd6e14ccb84904b959
python tools/solid_model.py --parameters ../shared/parameters.json --normalized normalized_geometry.json --out candidate
python tools/run_pipeline.py --root "$PWD" --stage import
python tools/run_pipeline.py --root "$PWD" --stage audit
python tools/validate_exports.py --root "$PWD"
python tools/make_images.py --root "$PWD"
blender -b -t 2 --python-exit-code 1 --python tools/render_saved.py -- --root "$PWD"
(cd viewer && npm ci && npm run build)
python tools/browser_qa.py --root "$PWD"
python tools/check_regeneration.py --root "$PWD" --scratch /tmp/pulsejet-cad-parameter-check
python tools/write_report.py --root "$PWD"
```


의도적인 새 파라미터 편집에는 `--expected-sha`를 생략하고 새 `revision`과 별도 출력 경로를 사용합니다. 지원 위상·검사 허용오차·의존성의 상세 조건은 [보고서](report_KO.md)에 있습니다. Blender4.3.2, Python3.12, manifold3d3.5.1, NumPy2.5.4, Matplotlib3.10.8, Playwright1.62.0, Node/npm, Three.js0.186.1, esbuild0.28.2, Chromium을 사용했습니다. 모든 커널은 이 폴더 안에 있습니다.
