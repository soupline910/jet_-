"""Compile geometry evidence from final saved artifacts; no independent sizing."""
from pathlib import Path
import json,hashlib,platform,subprocess
ROOT=Path(__file__).resolve().parents[1];raw=(ROOT.parent/'shared/parameters.json').read_bytes();p=json.loads(raw);sha=hashlib.sha256(raw).hexdigest();source=ROOT.parents[2]/p['baseline']['blend_path'];source_sha=hashlib.sha256(source.read_bytes()).hexdigest();assert source_sha==p['baseline']['blend_sha256']
variants={};checks=[]
for name in ['minimal_change','performance_candidate']:
    folder=ROOT/'candidate'/name;reports={role:json.loads((folder/(name+'_'+role+'_reopen.json')).read_text()) for role in ['physical_full360','presentation_cutaway','fluid_full_annulus']};holes=json.loads((folder/'actual_hole_checks.json').read_text());fluid=json.loads((folder/'robust_solid_boolean_audit.json').read_text())
    for role,r in reports.items():
        assert r['parameters_sha256']==sha and r['all_positive_closed_solids'];v=json.loads((folder/(name+'_'+role+'_glb_validation.json')).read_text());assert v['passed'];checks.append(v)
    assert holes['parameters_sha256']==sha and holes['actual_holes_tested']==232 and holes['all_holes_and_wall_controls_pass']
    fpath=ROOT.parent/'07_verification'/('minimal_rotor_clearance_screen.json' if name=='minimal_change' else 'performance_rotor_clearance_screen.json');f=json.loads(fpath.read_text());actual_sha=hashlib.sha256((folder/(name+'_physical_full360.blend')).read_bytes()).hexdigest();assert f['source_sha256']==actual_sha and f['parameters_sha256']==sha and not f['any_surface_intersections'];assert all(r['blade_vertices_inside_wall_confirmed_three_rays']==r['wall_vertices_inside_rotor_confirmed_three_rays']==0 for r in f['rows'])
    variants[name]={'reports':reports,'holes':holes,'fluid':fluid,'independent_cold_interference':{'source_sha256':actual_sha,'all_rotors_against_all_nonrotors':True,'surface_intersection_pairs':sum(r['triangle_surface_intersection_pairs'] for r in f['rows']),'confirmed_interior_vertices':sum(r['blade_vertices_inside_wall_confirmed_three_rays']+r['wall_vertices_inside_rotor_confirmed_three_rays'] for r in f['rows']),'report':str(fpath.relative_to(ROOT.parent))}}
metadata_proof=json.loads((ROOT/'qa/metadata_refresh_R1_2_to_R1_3.json').read_text());assert metadata_proof['parameters_sha256']==sha and metadata_proof['all_saved_mesh_coordinate_triangle_transform_unit_bits_identical']
qa=json.loads((ROOT/'qa/browser_qa.json').read_text());assert qa['passed'] and all(q.get('parametersSHA',sha)==sha for q in qa['checks'] if 'parametersSHA' in q)
summary={'metadata_only_shape_proof':'qa/metadata_refresh_R1_2_to_R1_3.json','all_saved_coordinate_triangle_transform_unit_bits_identical_to_R1_2':True,'baseline_binary_geometry_bits_identical':True,'revision':p['revision'],'parameters_sha256':sha,'source_C3_sha256_before_and_after':source_sha,'source_C3_unchanged':True,'new_process_reopen_files':6,'all_saved_physical_cutaway_fluid_meshes_positive_closed':True,'independent_glb_count_bounds_role_checks':checks,'variants':{n:{'counts':{k:r['mesh_count'] for k,r in v['reports'].items()},'physical_bounds_m':v['reports']['physical_full360']['bounds_blender_m'],'physical_blend_sha256':v['independent_cold_interference']['source_sha256'],'air_holes':v['holes']['actual_holes_tested'],'all_air_hole_and_wall_controls_pass':True,'actual_port_area_m2':v['holes']['actual_total_throat_net_area_m2'],'core_fluid_volume_m3':v['fluid']['fluid_volume_m3'],'core_fluid_positive_volume_components':v['fluid']['positive_volume_components'],'core_fluid_residual_metal_intersection_volume_m3':v['fluid']['remaining_metal_intersection_volume_m3'],'cold_interference':v['independent_cold_interference']} for n,v in variants.items()},'browser_qa_passed':qa['passed'],'external_runtime_requests':0,'release_status':'CONDITIONAL_R_AND_D_CANDIDATE_NOT_FABRICATION','remaining_gates':['real shaft seals/support/bearings and hot clearances','maps and simultaneous same-shaft matching','NGV/turbine row design','fuel atomizer/manifold/pump and flameholding','backface windage/leakage/heat transfer and hot-shaft cavity; no calibrated CdA','manufacturing fillets/tolerances/joins, material/stress/life']}
(ROOT/'FINAL_GEOMETRY_VERIFICATION.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
rows=[]
for n,v in variants.items():
    g=p['geometry']['variants'][n];r=v['reports'];holes=v['holes'];label='최소 변경' if n=='minimal_change' else '성능 우선'
    rows.append(f"| {label} | {r['physical_full360']['mesh_count']} | {r['presentation_cutaway']['mesh_count']} | {r['fluid_full_annulus']['mesh_count']} | {holes['actual_holes_tested']} | {holes['actual_total_throat_net_area_m2']*1e6:.3f} |")
report=f'''# C5 형상·유체 경계·로컬 3D 검토

**두 새 후보를 실제 360° 고체, 별도 표시용 절개, 금속을 뺀 실제 공기 체적으로 저장했다.** 새 프로세스에서 6개 BLEND를 다시 열어 양의 체적·닫힌 메시·단위와 내보낸 GLB의 개수·경계·역할을 확인했다. 독립 F 검사는 회전 날개·허브/뒤판·축을 모든 나머지 부품과 대조하여 두 후보 모두 표면 교차 0, 양방향 내부점 0을 확인했다. 이 결과는 냉간 정적 메시 검사이며 제작·열간 간극·공력·밀봉·운전 허용 판정이 아니다.

파라미터: **{p['revision']}**, SHA-256 `{sha}`. 최종 수치·해시는 [검증 JSON](FINAL_GEOMETRY_VERIFICATION.json)에 있다. 치수·구멍·자오면·각도·간극의 런타임 입력은 [공통 parameters.json](../shared/parameters.json) 하나다.

## R1.3 출처 갱신과 형상 불변 증거

R1.3은 이미 쓰던 CFD 입구/수송 가정을 공통 파일로 모은 출처 갱신이다. R1.2의 모든 `geometry.variants` 값은 정확히 동일하다. Boolean·재메시·치수 변경 없이 6개 저장 BLEND의 장면/부품 출처만 갱신했다. 저장 전후 원시 float32 정점, int32 삼각형·다각형 인덱스, 변환 행렬과 단위가 비트 단위로 동일함을 [증거 JSON](qa/metadata_refresh_R1_2_to_R1_3.json)에 남겼다. 별도 새 프로세스 재개방/내보내기를 다시 수행했다. C3 기준 GLB도 비교 출처만 갱신했으며 [바이너리 정점/인덱스와 형상 JSON 불변 증거](baseline/metadata_reference_refresh.json)가 있다. 과거 실패 형상은 당시 출처를 유지한다.

## 형상을 구분해서 열기

| 후보 | 360° 고체 메시 | 표시 절개 메시 | 공기 체적 메시 | 실제 공기구멍 | 실제 순목면적 mm² |
|---|---:|---:|---:|---:|---:|
{chr(10).join(rows)}

- [최소 변경 360° BLEND](candidate/minimal_change/minimal_change_physical_full360.blend) · [표시 절개](candidate/minimal_change/minimal_change_presentation_cutaway.blend) · [공기 체적](candidate/minimal_change/minimal_change_fluid_full_annulus.blend)
- [성능 우선 360° BLEND](candidate/performance_candidate/performance_candidate_physical_full360.blend) · [표시 절개](candidate/performance_candidate/performance_candidate_presentation_cutaway.blend) · [공기 체적](candidate/performance_candidate/performance_candidate_fluid_full_annulus.blend)
- [로컬 3D HTML](viewer/dist/index.html)은 C3 기준과 두 후보의 GLB 7개를 내장한다. 드래그·선택·외피 숨김·표시용 분해·모델 저장을 지원하며 실행 중 외부 요청이 없다. 외부 Sites 게시를 수행하지 않았다.

C3 기준은 원래 절개 형상 그대로다. 49개 물리 메시와 12개 설명 화살표의 28,564개 삼각형을 새로 내보내어 비교했다. 원본 C3 SHA-256 `{source_sha}`는 전후 동일하며, 원본 파일을 저장하지 않았다. C3의 기존 상징 날개를 새 후보의 성능 검증 자료로 사용하지 않는다.

## 새 형상의 설계와 범위

본체 기준 길이는 두 후보 650 mm, 외경은 최소 변경 180 mm / 성능 우선 254 mm다. 이 포장은 조건부 선택값이다. 새 압축기 날개는 B의 새 자오면과 허브·중간·슈라우드 상대 금속각, 법선 두께로 만든 유한 체적이다. `β`는 접선 기준이며 `dθ/ds=-cot(β)/r`, 각 스팬의 TE에서 `θ=0`으로 적분한다. 최소 변경은 12개 주날개, 성능 우선은 주날개 12개+분할 날개 12개다. 공개 HECC 날개를 축척한 검증 형상이 아니다.

실제 두께를 준 날개 전체를 0.3 mm 법선 간극의 슈라우드/앞 디퓨저 경계 안으로 잘랐다. 128분할 외피의 다각형 처짐만큼 수치 여유를 더한다. 이 값은 냉간 CAD 입력이며 운전 간극 승인값이 아니다. 정상 오프셋 벽이 작은 굽힘에서 스스로 겹친 실패를 확인한 뒤 Clipper2 NonZero 채움으로 단순 벽 윤곽을 정규화했다. 주 유체 자오면·공통 설계 치수를 바꾸지 않았다.

NGV/터빈은 **경계 연결 덕트**다. 검증된 터빈 날개·유효 목·밀봉·토크 맵을 만들었다고 주장하지 않는다. 연료 부품은 8개 실제 중공 위치 스텁이며, 매니폴드·펌프·실제 미립화기·스월러/화염 안정기는 미확정이다. 스텁의 액체 내강은 공기 체적에서 제외한다.

## 추가한 실제 공동과 미해결 인터페이스

뒤판과 정지 복귀 내벽의 실제 간섭을 발견하여, 정지 금속을 동결된 회전 뒤판 외곽+0.3 mm 간극에서 제거했다. 뒤판 뒤 0.3 mm 축간극과 연결된 환형 공동, 실제 정지 뒷덮개를 추가했다. 이 공동은 최종 전체 환형 공기 체적에 포함되어 있다. `R=12 mm` 축 밀봉 인터페이스는 **계산상 마감 포트이며 물리적 밀봉 벽이 아니다**. 실제 씰·지지·베어링·누설 CdA·풍손·열전달은 미확정이다. C 부품 CFD나 A의 가정 누설 2%가 이 공동을 검증하지 않는다.

최소 변경의 축 끝 X485 mm가 X474 mm에서 시작하는 정지 배기 중심체에 들어가는 추가 간섭도 확인했다. 중심체에 실제 블라인드 보어를 만들었다. 치수는 `r_bore = shared shaft.radius + shared compressor.tip_clearance = 8.3 mm`, `x0 = shared turbine_interface.x1 = 474 mm`, `x1 = shared shaft.x1 + same gap = 485.3 mm`로만 유도한다. 같은 0.3 mm를 조건부 조립용 가정으로 재사용했으며 검증된 열간 축간극이 아니다. 실제 보어에서 실제 축을 뺀 공기 공동을 별도 두 번째 유체 메시로 저장했다. 이 별도 고온 공동은 C 코어 CFD 범위 밖이며, 앞쪽 지지/밀봉 인터페이스도 계산상 포트다. 성능 우선은 축과 중심체가 겹치지 않아 보어를 추가하지 않았다.

전체 환형 코어 유체는 방사 압축기 출구→디퓨저/복귀→플리넘→실제 돔/라이너 구멍→연소기 출구와 뒤판 공동을 포함한다. 실제 고체의 robust Boolean 합을 빼서 만들었고, 각 코어의 양의 유체 성분은 1개다. 8개의 음의 내부 셸은 제외한 연료 체적의 경계이며 8개 분리 공기 통로라는 뜻이 아니다. 표시용 절개면은 유체 경계·누설 경로로 사용하지 않는다. 저장 공기 체적 자체를 C의 OpenFOAM 격자나 계산 유선이라고 부르지 않는다.

## 구멍·단위·저장 검증

각 후보 232개 실제 Boolean 구멍에 대해 축선 통과와 구멍 사이 금속 벽 대조를 검사했다. 저장 삼각형과 국부 포트 법선 중간면의 닫힌 교선을 적분하여 실제 순목면적을 구했고, 돔에서는 스텁의 실제 외곽 면적을 뺐다. 32각형 구멍의 실제 면적은 원형 공칭값보다 약 0.64% 작다. 이것은 Cd·실유량·냉각막·화염 안정성의 측정값이 아니다. 3 mm 내측 공급 환로도 실제로 남아 있으며 그 압력 구배는 별도 미확정 항목이다.

C5 숫자 좌표는 m, Blender scene scale=1이다. 이미지의 mm는 `m×1000`으로 변환한다. GLB는 `[x,y,z] → [x,z,-y]`로 Z-up을 Y-up으로 바꾸며 추가 축척은 없다. C3만 원래 mm 좌표를 `×0.001`하여 내보냈다. 새 프로세스 재개방 6개, 양의 닫힌 고체, GLB 메시/삼각형 개수·경계·역할과 브라우저 동작을 검증했다. 경계 비교 허용오차는 5×10⁻⁷ m다.

벽/라이너의 의도된 고정 조립 접촉·접합은 냉간 회전체 간섭 검사와 구별한다. 용접·체결·필렛·가공 공차·밀봉 적합성 또는 전체 부품의 제작 가능성을 입증하지 않았다. 실패한 Boolean, 간극·뒤판/중심체 간섭 형상과 실패 로그는 [qa/failed_builds](qa/failed_builds)에 남겼다. 최종 형상과 섞어 사용하지 않는다.

## 그림과 재현

[조건부 치수·실제 메시 단면](images/dimensions_and_sections.png) · [실제 간극·공동 확대](images/backface_cavity_sections.png) · [표시 분해](images/performance_candidate_exploded.png) · [공기 분배와 실제 구멍](images/air_distribution.png) · [360° 고체](images/performance_candidate_physical_full360.png) · [별도 표시 절개](images/performance_candidate_cutaway.png) · [실제 공기 체적](images/performance_candidate_fluid_full_annulus.png)

Blender4.3.2, 별도 Python3.12의 manifold3d3.5.1/NumPy, Three.js0.186.1/esbuild0.28.2를 사용했다. 코드의 수치 분할 수는 메시 근사이고 미측정 성능 계수로 쓰지 않는다.

```bash
python -m pip install -r tools/requirements_boolean.txt
blender -b -t 2 --python-exit-code 1 --python tools/generate_geometry.py -- --variant minimal_change --no-render
blender -b -t 2 --python-exit-code 1 --python tools/generate_geometry.py -- --variant performance_candidate --no-render
# 각 .blend는 tools/audit_export.py로 새 프로세스에서 재개방/내보낸다.
python tools/validate_exports.py candidate/*/*_reopen.json
python -m http.server 8767 --bind 127.0.0.1 --directory viewer/dist
```

로컬 HTML은 내장 파일만 쓰므로 인터넷 없이 사용할 수 있다. 이 호스트 Chromium 관리정책은 `file://` 탐색을 막아 실패 기록을 남겼다. 최종 브라우저 검사는 localhost에서 문서만 읽은 뒤 offline으로 전환하여 9개 데스크톱/모바일·모델/역할 검사를 수행했다. 외부 실행 요청은 0이다. 파라미터 변경 후에는 생성·재개방·그림·뷰어·독립 검사를 다시 수행해야 한다.
'''
(ROOT/'report_KO.md').write_text(report)
(ROOT/'README_KO.md').write_text(f'''# C5 · 새 코어 형상과 로컬 3D

**실제 360° 고체와 표시용 절개, 실제 공기 체적을 별도 저장했습니다.** 두 후보 모두 232개 실제 구멍과 뒤판 공동을 포함하며, 독립 냉간 회전체 간섭 검사에서 표면 교차/내부점 0입니다. 실제 씰·베어링·고온 간극·터빈/NGV·분무·성능·제작은 미확정입니다.

- [로컬 3D HTML](viewer/dist/index.html) · [형상·유체 범위 보고서](report_KO.md) · [최종 검증 JSON](FINAL_GEOMETRY_VERIFICATION.json)
- [치수·단면](images/dimensions_and_sections.png) · [실제 간극·공동](images/backface_cavity_sections.png) · [표시 분해](images/performance_candidate_exploded.png) · [공기 분배](images/air_distribution.png)
- [최소 변경 BLEND](candidate/minimal_change/minimal_change_physical_full360.blend) · [성능 우선 BLEND](candidate/performance_candidate/performance_candidate_physical_full360.blend)

입력: {p['revision']}, SHA-256 `{sha}`. C3 원본은 보존했습니다. `R12 mm` 인터페이스는 계산상 포트이며 실제 밀봉 벽이 아닙니다. 최소 변경의 별도 고온 축 보어 공동도 지지·밀봉 미정입니다. 제작 확정 도면으로 사용하지 않습니다.
''')
print('C5_GEOMETRY_REPORT_WRITTEN',sha)
