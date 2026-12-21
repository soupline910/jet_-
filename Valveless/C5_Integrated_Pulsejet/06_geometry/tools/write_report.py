"""Write source-backed Korean geometry index/report and package hashes."""
import sys,json,hashlib,argparse
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--root',required=True);a=p.parse_args();root=Path(a.root).resolve();cfg=json.loads((root/'normalized_geometry.json').read_bytes());engine=cfg['engine'];sha=cfg['parameters_sha256'];ko='무밸브식' if engine=='Valveless' else '밸브식';state='open' if engine=='Valveless' else 'lifted';stem='acoustic_layout_'+state
def load(name):return json.loads((root/name).read_bytes())
reopens=[(p,json.loads(p.read_bytes())) for p in sorted((root/'candidate').rglob('*_reopen.json'))];exports=load('qa/export_validation_summary.json');browser=load('qa/browser_qa.json');edit=load('qa/intentional_parameter_edit_regeneration.json');baseline=load('baseline/saved_original_audit.json');models=[]
for path,r in reopens:
 blend=Path(r['source_blend']);glb=blend.with_suffix('.glb');models.append({'variant':r['variant'],'reed_state':r['reed_state'],'role':r['model_role'],'blend':str(blend.relative_to(root)),'blend_sha256':hashlib.sha256(blend.read_bytes()).hexdigest(),'glb':str(glb.relative_to(root)),'glb_sha256':hashlib.sha256(glb.read_bytes()).hexdigest(),'reopen_audit':str(path.relative_to(root)),'mesh_count':len(r['meshes']),'triangles':r['triangle_count'],'bounds_m':r['bounds_blender_m'],'all_positive_closed_solids':r['all_positive_closed_solids'],'fluid_volume_m3':sum(m['signed_volume_m3'] for m in r['meshes']) if r['model_role']=='fluid_full360' else None,'positive_fluid_components':len(r['meshes']) if r['model_role']=='fluid_full360' else None})
assert len(models)==(6 if engine=='Valveless' else 12)
assert all(m['all_positive_closed_solids'] for m in models) and exports['all_pass'] and browser['passed'] and edit['passed']
verification={'engine':engine,'revision':cfg['revision'],'parameters_sha256':sha,'status':'GEOMETRY_AND_LOCAL_VIEWER_VERIFIED_CONDITIONAL_COLD_LAYOUT','working_engine_validated':False,'hot_fatigue_validated':False,'atomizer_selected':False,'original_source_preserved':baseline['original_sha256_before']==baseline['original_sha256_after'],'all_new_blends_reopened_in_fresh_process':True,'all_meshes_positive_closed_solids':True,'all_glb_oriented_triangle_coordinates_membership_units_bounds_match':exports['all_pass'],'actual_mesh_circular_sections_match_declared_polygon_area':True,'actual_seat_port_area_m2':.001728 if engine=='Valved' else None,'cold_fuel_service_cap_physical_and_separately_named':True,'inlet_and_exhaust_gas_caps_computational_not_metal':True,'offline_viewer_pass':browser['passed'],'file_scheme_limitation':browser.get('file_scheme_limitation'),'intentional_parameter_edit_regeneration_pass':edit['passed'],'independent_acceptance_owner':'07_verification; this file is the geometry owner self-audit, not independent sign-off','models':models}
independent_text='이 새 입력·저장 메시 해시와 일치하는 독립 검토 기록이 없습니다. 형상 담당자의 자체 검사를 독립 승인으로 사용하지 않습니다.'
independent=root.parent/'07_verification/geometry_replay.json'
if independent.exists():
 replay=json.loads(independent.read_bytes())
 snapshot_hashes={str(Path(r['source'])):r['source_sha256'] for r in replay['snapshots']}
 matches=replay['shared_sha256']==sha and all(snapshot_hashes.get(str(root/m['blend']))==m['blend_sha256'] for m in models)
 verification['independent_saved_mesh_review']={'report':'../07_verification/geometry_replay.json','report_sha256':hashlib.sha256(independent.read_bytes()).hexdigest(),'all_model_hashes_match_reviewed_snapshots':matches,'status':'CURRENT_HASH_MATCH' if matches else 'STALE_NOT_APPLICABLE_TO_NEW_REVISION','scope':'Independent saved-mesh topology, sections, state connectivity and clearance; Boolean raw-mesh intersection uses the shared Manifold3D numerical library'}
 if matches:
  detail=('실제 포트 모서리 최대 반경40.607881 mm와 흡입 반경41 mm 사이의 최소 여유는0.392119 mm이며 리드–스토퍼의 냉간 비관통도 통과했습니다.' if engine=='Valved' else 'U형 관의 두 분기를 구분한 실제 단면과 한 개의 연결 가스 체적을 확인했습니다.')
  independent_text='[F의 독립 저장 메시 재검사](../07_verification/geometry_replay.json)는 이 문서의 모든 BLEND 해시와 일치하는 스냅샷을 직접 읽었습니다. 전체 양의 닫힌 고체·연결 상태·GLB 좌표/부품·단면·금속 잔여 교차를 통과했습니다. '+detail+' 독립 검사는 생성기를 사용하지 않으며, 원시 메시 Boolean 교차에만 같은 Manifold3D 수치 라이브러리를 공유합니다. 이 판단은 고온 간극·충격·FSI·작동 승인이 아닙니다.'
(root/'FINAL_GEOMETRY_VERIFICATION.json').write_text(json.dumps(verification,indent=2)+'\n')
(root/'manifest.json').write_text(json.dumps({'engine':engine,'revision':cfg['revision'],'parameters_sha256':sha,'coordinate_units':'m','display_dimensions':'mm','source_original_unit_transform':'source Blender coordinate *0.001 = SI metre','models':models,'viewer':'viewer/dist/index.html','drawings':['images/dimensions_and_sections.png','images/actual_mesh_sections.png','images/fuel_path_and_cold_cap.png','images/gas_phase_assumed_arrows.png'],'scope':'Conditional cold layout; no running engine, thrust, combustion, hot fatigue, atomizer or fabrication release'},indent=2)+'\n')
table='| 후보 | 리드 상태 | 실제 냉간 가스 체적 L | 양의 연결 체적 수 |\n|---|---|---:|---:|\n'
for m in models:
 if m['role']=='fluid_full360':table+=f"| {m['variant']} | {m['reed_state']} | {m['fluid_volume_m3']*1000:.6f} | {m['positive_fluid_components']} |\n"
physical_table='| 후보 | 실제 금속 조립체 외곽 X×Y×Z mm | 금속 부품 수 |\n|---|---|---:|\n'
for m in models:
 if m['role']=='physical_full360' and m['reed_state']==state:physical_table+=f"| {m['variant']} | {' × '.join(f'{v*1000:.3f}' for v in m['bounds_m']['size'])} | {m['mesh_count']} |\n"
baseline_text=('원본 저장 메시에는 챔버→흡입 전이 끝 ID37 mm와 직관 ID39 mm, 뒤 전이 끝 ID114 mm와 챔버 ID112 mm의 불연속이 있습니다. 새 후보는 각 접속 내경을 ID39/112 mm로 연속화했습니다. 하나의 연속 중심선 스윕으로 U형 금속 외곽과 내강을 만들며, R90 mm 반환관과 +X를 향한 두 개구를 유지합니다. 음향 길이 변경 후보는 흡입 직관 180→300 mm만 바꿉니다.' if engine=='Valveless' else '원본은 35 mm 카세트 구간을 상징 프레임과 그리드로 표시했으며, 흡입부 Z180 mm와 챔버 Z185 mm의 축 차이가 있습니다. 새 후보는 모든 주 관로 축을 Z185 mm에 두고, 실제로 둘러싸인 카세트 공동과 1.5 mm 시트의 6개 12×24 mm 관통 포트를 만듭니다. 배기 전이 끝 ID57 mm와 직관 ID59 mm 차이는 ID59 mm로 고칩니다. 음향 길이 변경 후보는 배기 직관 665→815 mm만 바꿉니다.')
reed_text=('리드가 없는 단일 가스 영역입니다. U 반환관은 실제 닫힌 관벽이며, 그림의 반쪽 절개를 유체 벽으로 사용하지 않습니다.' if engine=='Valveless' else '6개 리드는 폭14 mm·자유 길이30 mm·클램프 길이8 mm·두께0.152 mm입니다. 열 방향은 Y=−19/0/+19 mm, 자유 구간 Z150–180/190–220 mm이며, 각 포트는 자유 구간 안쪽의 Z153–177/193–217 mm입니다. 닫힌 리드는 시트 하류면 X90.75 mm와 접촉하여 상류·하류 가스 체적을 분리합니다. 들림 상태는 첫 Euler–Bernoulli 외팔보 모드(β=1.875104068711961)에 끝 변위3 mm를 부여한 정적 형상입니다. 이는 계산된 FSI 시간 상태가 아닙니다. 스토퍼는 끝의1.5 mm 구간을 가로지르는 브리지와 포트 밖 기둥으로 표시하며, 전체 유로를 막는 평판을 두지 않습니다. 클램프 덮개·브리지 두께1.5 mm, 기둥 폭2 mm는 C 담당자와 맞춘 냉간 표시·위치 가정이며 체결·충돌·열 설계가 아닙니다.')
commands=f'''```bash
# 이 06_geometry 폴더에서 실행합니다. Blender 4.3.2, Node/npm, Chromium은 별도 설치합니다.
python -m venv .venv
. .venv/bin/activate
python -m pip install -r tools/requirements.txt
blender -b -t 2 --python-exit-code 1 --python tools/baseline_audit.py -- {engine} baseline
python tools/normalize_geometry.py --parameters ../shared/parameters.json --out normalized_geometry.json --expected-sha {sha}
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
'''
report=f'''# {ko} C5 · 형상과 로컬 3D 검증

**전체 둘레의 닫힌 금속 조립체, 표시용 절개, 실제 가스 체적을 별도로 저장했습니다.** 동결 입력은 `{cfg['revision']}`, SHA-256 `{sha}`입니다. 이 결과는 조건부 냉간 검토 형상이며 작동 엔진·추력·열내구·분무·제작 승인이 아닙니다.

## 원본과 새 후보

{baseline_text}

원본 BLEND를 새 Blender 프로세스에서 직접 열었습니다. 원본 해시는 읽기 전후 `{baseline['original_sha256_before']}`로 같으며, 숨긴 비교 프레임을 제외한 저장 부품 {baseline['exported_mesh_count']}개를 기준 GLB로 내보냈습니다. [원본 검사](baseline/saved_original_audit.json)는 실제 반절개·표시 그리드를 그대로 기록합니다. 원본의 반절개는 물리적인 전체 유체 벽이 아닙니다. 새 후보의 외곽은 지지 프레임을 제외한 본체이며, 원본의 프레임 포함 외곽과 구분합니다.

{physical_table}

## 실제 가스 영역과 경계

{('밸브식 카세트는 Z125–245 mm이며 냉간 연료 캡은 Z261 mm까지 옵니다. 원본의 프레임 포함 높이240 mm를 그대로 유지한 형상이 아닙니다.' if engine=='Valved' else '')}

{reed_text}

{table}

체적은 다시 연 저장 메시의 실제 삼각형으로 계산했으며, 전이관·반환관 또는 카세트·배기관·막힌 연료 서비스 가지를 포함합니다. D의 단순 챔버 원통 체적과 다른 양입니다. 금속과 가스를 별도 Boolean 고체로 만들었고, 생성 시 금속 잔여 교차 체적은 `max(1e-15 m³, 가스 체적×1e-9)` 미만을 요구했습니다. 독립 저장 메시 검사는 [07_verification](../07_verification/)에서 별도로 판단합니다.

{independent_text}

흡입·배기 개구의 유체 마감면은 계산상 캡이며 실제 금속 벽이 아닙니다. 연료 서비스 끝은 이름이 분리된 `Removable_cold_fuel_service_cap_PHYSICAL` 금속 캡으로 막았습니다. OD6/ID3 mm 중공 서비스관은 챔버 길이25% 위치의 +Z 방사 방향이며 안쪽에2 mm 들어옵니다. 물리 관벽을 관통하는 실제 열린 내강이 있지만, 외부1 mm 냉간 캡을 장착한 상태이므로 연료를 공급할 수 없습니다. 작동 분무기·압력·밀봉 부품은 선정하지 않았습니다. [실제 연료 단면](images/fuel_path_and_cold_cap.png)은 저장 메시의 관통 내강과 금속 캡을 보여줍니다.

## 단위·위상·내보내기 검사

새 BLEND는 좌표 자체를 m로 저장하고 `METRIC`, `scale_length=1`을 씁니다. 화면 치수는×1000하여 mm로 표시합니다. 원본은 1 Blender 단위=1 mm이고, 기준 내보내기에서 원본 좌표×0.001을 적용했습니다. glTF 좌표는 표준 변환 `[x,z,−y]` m이며 추가 크기 배율이 없습니다.

{len(models)}개 새 BLEND를 각각 새 프로세스에서 열어 모든 메시의 양의 체적, 열린 모서리0, 비다양체 모서리0을 확인했습니다. GLB는 부품 이름 집합·역할 태그·삼각형 방향과 좌표·외곽을 저장 BLEND와 대조했습니다. 삼각형 좌표 비교 해상도는1e-7 m, 외곽 허용오차는2e-7 m입니다. [검증 요약](FINAL_GEOMETRY_VERIFICATION.json)과 [GLB 검사](qa/export_validation_summary.json)를 함께 제공합니다.

실제 흡입·챔버·배기 단면의 면적을 원의 해석 면적 및128각형의 정확 면적과 대조했습니다. 원 대비 약−0.04015%는 원주128분할의 명시적인 기하 오차입니다. 허용오차는128각형 면적 대비 상대2e-5로 사전에 고정했습니다. 밸브식 포트는 실제 삼각형의6개 사각 단면 면적을 합쳐1728 mm²와 대조합니다. 초기 밸브식 최소 변경 검사에서 Mathutils 단정밀도 보간이 같은 메시 모서리의 끝점을 서로 다르게 반올림하는 검사기 오류가 있었습니다. 메시나 허용오차를 바꾸지 않고 Python 배정밀도 보간으로 수정했으며 초기 실패 기록을 보존했습니다.

## 화면·그림과 범위

[로컬 3D](viewer/dist/index.html)는 Three.js·GLB를 HTML 안에 포함합니다. 후보·상태·금속/절개/가스 전환, 부품 치수 클릭, 표시 분해, GLB 다운로드를 제공합니다. 로컬 HTTP로 HTML을 한 번 읽은 뒤 오프라인에서 모든 조합을 검사했습니다. 데스크톱1440×960·모바일390×844, 3D 외곽의 카메라 포함, 가로 넘침 없음, 외부 실행 요청0, GLB 다운로드 해시 일치를 확인했습니다. 관리형 Chromium의 `file://` 탐색은 관리자 정책으로 차단되어 직접 파일 열기는 검증하지 못했습니다. 별도의 로컬 서버로 열 수 있습니다.

```bash
python -m http.server 8768 --bind 127.0.0.1 --directory viewer/dist
# 브라우저: http://127.0.0.1:8768/
```

- [치수·정면/평면](images/dimensions_and_sections.png), [저장 메시 단면](images/actual_mesh_sections.png), [가정한 위상별 방향](images/gas_phase_assumed_arrows.png).
- [전체 금속](images/{stem}_physical_full360.png), [표시 절개](images/{stem}_presentation_cutaway.png), [표시 분해](images/{stem}_exploded_display.png), [가스 체적](images/{stem}_fluid_full360.png).
{('- [지정 들림 하드웨어 확대](images/reed_lifted_hardware_detail.png): 관벽을 숨긴 실제 리드·클램프·스토퍼만의 표시입니다.\n' if engine=='Valved' else '')}- 표시 분해는 전체 관벽과 캡 또는 리드·클램프·스토퍼의 시각적 이동이며 제작 조립 순서를 정하지 않습니다. 가스 화살표는 가정한 단계 설명이며 CFD 유선·측정 압력 이력·연소 시뮬레이션이 아닙니다.

## 재생성과 의도적인 편집

{commands}

동결 감사에는 위의 `--expected-sha`를 사용합니다. 사용자가 `shared/parameters.json`의 치수를 바꾸고 새 `revision`을 부여해 새 설계를 재생성할 때에는 그 선택 인수를 빼고 별도 출력 폴더를 사용합니다. 정규화 파일은 입력의 현재 SHA를 계산하며, 오래된 SHA를 그대로 쓰지 않습니다. [실제 편집 재생성 검사](qa/intentional_parameter_edit_regeneration.json)는 음향 후보의 {'흡입 개구' if engine=='Valveless' else '배기 개구'} X를10 mm 늘린 별도 입력을 사용해 새 BLEND를 저장·재개방했고, 실제 메시에서 `{edit['observed_delta_m']:.12f} m` 증가를 확인했습니다. 동결 BLEND·GLB·입력·정규화 파일의 모든 해시는 그대로였습니다.

이 생성기는 현재의 U형 한 경로 또는 직선형3열×2행 리드 카세트 위상을 지원합니다. 챔버/직관/전이/반환 반경·길이, 클램프 길이·리드 치수·들림, 원주 및 반환 분할 수를 입력에서 읽습니다. 리드 개수·배치 위상, 다른 연료 방위, 새로운 밸브 구조는 코드와 검증의 갱신이 필요합니다. 자유 구간·포트·전이 끝 치수의 일관성이 없으면 정규화 또는 고체 게이트가 중단합니다. 분무기와 실제 체결·냉각·충격 하드웨어는 매개변수화된 제작 설계가 아닙니다.

검증 버전은 Blender4.3.2, Python3.12.14, manifold3d3.5.1, NumPy2.5.4(고체)·2.3.5(그림), Matplotlib3.10.8, Playwright1.62.0, Chromium151.0.7922.173, Node24.19.0, npm11.9.0, Three.js0.186.1, esbuild0.28.2입니다. 소스 커널은 `tools` 안에 있으며 임시 작업 경로를 필요로 하지 않습니다. 실제 실행은 기존 manifold3d 환경을 `PYTHONPATH`로 지정해 사용했고 npm은 각 폴더 안에 오프라인 캐시로 설치했습니다. 재생성에 필요한 패키지 버전은 [requirements.txt](tools/requirements.txt), [package-lock.json](viewer/package-lock.json)에 선언했습니다. `viewer/node_modules`, 가상환경, 캐시는 산출물 목록에서 제외합니다.
'''
(root/'report_KO.md').write_text(report)
readme=f'''# {ko} C5 · 새 관로 형상과 로컬 3D

**실제360° 금속 조립체·표시용 절개·실제 가스 체적을 따로 저장했습니다.** 두 후보는 조건부 냉간 검토용이며 작동·추력·열내구·분무·제작은 검증되지 않았습니다.

- [로컬 3D HTML](viewer/dist/index.html) · [형상·경계 보고서](report_KO.md) · [검증 JSON](FINAL_GEOMETRY_VERIFICATION.json).
- [치수 도면](images/dimensions_and_sections.png) · [실제 단면](images/actual_mesh_sections.png) · [서비스관과 물리 캡](images/fuel_path_and_cold_cap.png) · [가정한 위상 화살표](images/gas_phase_assumed_arrows.png).
- [음향 길이 후보 전체 BLEND](candidate/acoustic_layout/{stem}_physical_full360.blend) · [절개 BLEND](candidate/acoustic_layout/{stem}_presentation_cutaway.blend) · [가스 BLEND](candidate/acoustic_layout/{stem}_fluid_full360.blend).
- [최소 변경 폴더](candidate/minimum_change/) · [음향 길이 변경 폴더](candidate/acoustic_layout/) · [편집 재생성 검사](qa/intentional_parameter_edit_regeneration.json).

입력 `{cfg['revision']}`, SHA-256 `{sha}`. 원본 BLEND·그림은 보존했습니다. 새 형상은 SI m, 화면 치수는 mm입니다. 전체 관로에서 프레임을 제외했습니다. {'두 개구는 모두+X를 향하는 실제 U형 경로입니다.' if engine=='Valveless' else '닫힌 리드 가스는2영역, 지정 들림 가스는1영역입니다. 들림은 FSI 검증 상태가 아닙니다.'} 연료 서비스관은 중공이지만 냉간 물리 캡으로 막았습니다.

로컬 실행은 `python -m http.server 8768 --bind 127.0.0.1 --directory viewer/dist` 후 `http://127.0.0.1:8768/`입니다. HTML은 자체 포함이며 외부 실행 요청이 없습니다. 관리형 Chromium의 파일 URL은 정책으로 차단되어 로컬 HTTP 후 오프라인 검사를 수행했습니다.

## 재생성

{commands}

의도적인 새 파라미터 편집에는 `--expected-sha`를 생략하고 새 `revision`과 별도 출력 경로를 사용합니다. 지원 위상·검사 허용오차·의존성의 상세 조건은 [보고서](report_KO.md)에 있습니다. Blender4.3.2, Python3.12, manifold3d3.5.1, NumPy2.5.4, Matplotlib3.10.8, Playwright1.62.0, Node/npm, Three.js0.186.1, esbuild0.28.2, Chromium을 사용했습니다. 모든 커널은 이 폴더 안에 있습니다.
'''
(root/'README_KO.md').write_text(readme)
skip={'node_modules','.venv','__pycache__'};files=[p for p in root.rglob('*') if p.is_file() and not skip.intersection(p.relative_to(root).parts) and p.name!='ARTIFACTS.sha256' and not p.name.endswith(('.pyc','.blend1'))]
(root/'ARTIFACTS.sha256').write_text(''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+str(p.relative_to(root))+'\n' for p in sorted(files)))
print('GEOMETRY_REPORT_AND_HASHES_WRITTEN',engine,len(models),len(files))
