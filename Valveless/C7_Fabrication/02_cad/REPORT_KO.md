# C7 형상·CAD 내보내기 검증

현재 기준은 **C7-VL-MC-S15-R1**, master SHA256
`8ca402aa73bad6076f3a043d9ae8d182d15407c93b94ac2c8b6397743f480146`이다.
P001–P006은 **면에 수직한 두께 1.5 mm**이며, 내부 유로와 서비스 스텁의 절대
위치는 C5 `minimum_change` 명목값을 유지한다. 재료는 master의 310S 후보이다.

## 실제 파일과 재생성

- [8부품 명명 STEP 조립체](STEP/C7_named_physical_assembly.step)는 부품을
  융합하지 않은 8개의 유효한 독립 솔리드이다.
- [part_catalog.json](part_catalog.json)에 부품별 로컬/조립 좌표 변환, 정확한
  B-rep 경계상자·면적·체적, 명목 질량 및 개별 STEP 경로가 있다.
- [drawing_features.json](drawing_features.json)에 기준면 A/B/C, 단면 치수,
  W01–W07 연결부, 입·출구 계산면, 부품 위치와 도면용 특징을 기록했다.
- [물리 full360 Blender](BLEND/C7_physical_full360.blend)와
  [GLB](GLB/C7_physical_full360.glb)는 동일 B-rep에서 만든 삼각망이다.
  [표현용 절개 Blender](BLEND/C7_presentation_cutaway.blend)와
  [GLB](GLB/C7_presentation_cutaway.glb)는 별도 파일·역할이다.
- 가스 영역은 [닫힌 체적](STEP/C7_F001_gas_volume_closed.step),
  [개방 벽 셸](STEP/C7_F001W_fluid_wall_open_shell.step),
  [흡입구 계산면](STEP/C7_F002_inlet_mouth_cap_face.step),
  [테일 계산면](STEP/C7_F003_tail_mouth_cap_face.step)으로 분리했다.
  이 두 계산면은 금속 마개가 아니다.

치수 수정은 master 변경 기록과 새 SHA 확인 후
`generate.py → STEP/삼각망 → blender_exports.py` 순서로 수행한다.
명령과 버전은 [README.md](README.md), [tool_versions.json](tool_versions.json),
[requirements.txt](requirements.txt)에 있다. Python은 정확한 원통·원뿔·토러스
B-rep를 재생성하며 Blender 파일 자체를 파라메트릭 B-rep라고 취급하지 않는다.

STEP 수치는 mm, Blender/GLB 수치는 m이다. 변환은 **mm × 0.001 = m**이다.
Blender `scale_length=1`에서 표시 단위만 mm로 설정했다. GLB Y-up 변환은
`[x,z,-y]`, 역변환은 `[x,-z,y]`이며 추가 축척 맞춤을 하지 않았다.

## 부품 치수의 핵심

아래 값은 CAD 명목값이다. 소수점 자릿수는 디지털 계산값을 나타내며 제작
공차를 뜻하지 않는다. 전체 도면·냉간 목표 공차는 master와 03_drawings를 따른다.

| ID | 부품 | 축 방향 길이/형상 mm | 내경 mm | 외경 mm |
|---|---|---:|---:|---:|
| P001 | 챔버 | 300 | 112 | 115 |
| P002 | 후방 원뿔 | 45 | 59 → 112 | 62.481539 → 115.481539 |
| P003 | 연속 U 리턴 | CLR90, 180° | 59 | 62 |
| P004 | 테일 직관 | 1275 | 59 | 62 |
| P005 | 흡입 원뿔 | 70 | 112 → 39 | 115.383340 → 42.383340 |
| P006 | 흡입 직관 | 180 | 39 | 42 |
| P007 | 냉간 서비스 스텁 | 26, +Z | 3 | 6 |
| P008 | 물리 냉간 캡 | 두께1 | 막힘 | 6 |

원뿔 두께를 반경 방향으로 1.5 mm 더하는 방식으로 모델링하지 않았다.
후방 원뿔의 반경 증가량은 1.7407693063 mm, 흡입 원뿔은 1.6916700178 mm이다.
직관과 비교한 바깥쪽 림 단차 0.2407693063/0.1916700178 mm를 유지하고,
안쪽 유로를 기준으로 맞춘다. 끝면은 master의 X-수직 평면에서 마감한다.

서비스 스텁은 (X245,Y−90), Z254–280이며 캡은 Z280–281이다. 챔버 외면
Z257.5에서 외부 돌출 길이는22.5 mm이다. P007 자체 벽 두께는1.5 mm,
P008은1 mm 원판이다. 챔버의 명목 Ø6 개구는 상부 벽만 관통하는 +Z 원통
절삭으로 만들었고, P007과 겹치는 금속이 남지 않게 했다. 곡면 교선이므로
전개 평판에 단순 Ø6 원을 넣지 않으며, 성형 후 가공 위치로 연결한다.
이 부품은 보존된 **막힌 냉간 서비스 형상**이며 작동 인젝터가 아니다.

## 저장본 검증 결과

- 현재 master 통합 테스트19개와 추가 분석 현높이 경계 테스트4개가 통과했다.
  이전1 mm 후보의 테스트·실패 기록은 history/failed_attempts에 별도 보존했다.
- [STEP 재열기](step_readback.json): 개별 로컬/조립 STEP, 명명 조립체,
  비융합 컴파운드, 가스 체적·벽 셸·계산면이 모두 통과했다. 명명 조립체는
  8개 솔리드이며 최대 경계 좌표 차이는 약1.90×10⁻¹¹ mm였다.
- [정확 형상 계산](analytic_validation.json): 조립 금속 체적은
  689645.479377929 mm³, 명목 질량은5.37923473914685 kg이다.
  질량은 CAD 체적×7800 kg/m³이며 용접 비드·산화물·공정 여유를 포함하지 않는다.
  질량 최소화는 현재 설계 선택의 목적이 아니다.
- 전체 금속 경계는 X4–1400, Y−147.7407693063–121,
  Z142.2592306937–281 mm이다. 부품 간 양의 체적 겹침과 가스/금속 겹침은
  선언된1×10⁻⁵ mm³ 진단 기준 이하이다.
- 주 유로 체적은8,033,902.919583098 mm³, 캡으로 닫힌 서비스 루멘을 포함한
  전체 가스 체적은8,034,030.722300603 mm³이다. 후자는 독립 해석값과
  약8.75×10⁻⁸ mm³ 차이이다.
- [Blender 새 프로세스 재열기](blender_reopen_report.json)와
  [GLB 이진 재해석](glb_readback.json): 물리8/절개8/가스1/경계3 메시 모두
  통과했다. 모든 방향성 삼각형이 원본과 일치했다. 최대 좌표 차이는
  Blender 약0.00002861 mm, GLB 약0.00002980 mm로0.001 mm 기준 이내이다.
- [분석적 현높이 경계](analytic_chord_bounds.json): 실제 삼각형 꼭짓점 각도에서
  구한 보수적 곡면 이격 경계는0.001 mm 내보내기 좌표 예산을 포함하여
  최대0.008987697 mm이다. 기준0.025 mm 이내이다. 서비스 개구 교선은 각448개
  실제 경계 선분의 닫힌360° 루프이며 별도 곡선 현높이 경계는 최대
  0.000113418 mm이다. 이는 지지 해석곡면과 개구 교선에 대한 경계이며,
  유한 트림면 전체의 Hausdorff 거리 증명을 수행했다고 주장하지 않는다.

## 저장 모델 미리보기

[물리 full360 PNG](renders/physical.png)와 [표현용 절개 PNG](renders/cutaway.png)를
실제 저장 Blender 파일에서 CPU Cycles24 samples,1400×800, AgX/exposure−1.0,
denoising=false로 렌더링했다. 두 실제 PNG를 열어 조립체의 프레임 내 배치,
U 리턴·챔버·양쪽 분기·입출구 림과 절개 내부의 가독성을 확인했다.
원본 `.blend`는 재저장하지 않았으며 전후 SHA가 같다.
[렌더 기록](renders/render_report.json)과 [시각 QA](renders/visual_qa.json)를 참조한다.

절개 보기에서는 서비스 스텁과 캡을 완전한 별도 표시 부품으로 유지하므로
주 절개면보다 위에 보인다. 이 보기는 가공 대상 부품 형상을 뜻하지 않는다.
치수 근거는 PNG가 아니라 master/B-rep/STEP와 저장본 재해석 기록이다.
초기 denoiser 미지원 실패와 과노출 시각 검토본도 failed_attempts에 보존했다.

## 원본 근사와 보존된 실패

기존 C5 주 유로 삼각망 체적은8,030,539.021526 mm³로 정확한 명목 유로보다
약0.0418713% 작다. [비교 기록](baseline_volume_comparison.json)에 이 차이를
보존했다. 정확한 원통·원뿔·토러스를 적용하면서 원본 삼각망과 체적까지
동일하다고 주장하지 않는다.

초기 strict 테스트는 CAD 커널 기본 비적응 체적 적분 때문에 전체 유체 체적이
0.616988449 mm³ 크게 보고되어 실패했다. 같은 B-rep에 적응 Gauss 적분
epsilon1×10⁻¹²를 적용하니 독립 계산과 일치했다. 형상이나 허용오차를 바꾸지
않았고, 기존1×10⁻⁵ mm³ 절대 테스트와 원래 FAIL 기록을 유지했다.
[원래 실패·진단](failed_attempts/geometry_R0/integration_diagnostic.json)을 참조한다.

본 결과는 명목 형상과 저장 파일 검증이다. master는 성형·용접 공정이나
작동 고온 엔진을 승인하지 않는다. 치수·하중이 완성되지 않은 스탠드/카트
고정장치, 미선정 인젝터·점화기는 CAD에 임의로 추가하지 않았다.
