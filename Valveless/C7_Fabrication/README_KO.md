# Valveless C7 — 제작 검토용 상세 도면

**선택안: 기존 최소 변경안의 내부 유로 + 주외피 정상두께1.5mm 310S 후보 + 연속180° U관.** 엔진 질량은 선택 기준에서 제외했다. 이 자료는 실제 크기의 명목 치수 정의이며, 실측 제작본이나 작동이 검증된 엔진의 확정 제작승인서는 아니다. 연료가 미정이므로 실제 분사기·연료계·점화계의 형식/운전값과 열간 성능은 아직 확정하지 못했다.

## 먼저 열기

1. [23장 도면 PDF](03_drawings/C7_Valveless_Fabrication_Review_KO.pdf): 총조립·단면·8부품·이음 지도·계통 인터페이스·검사표·1:1 전개5종.
2. [설계 선택과 검토 보고서](REPORT_KO.md): 왜 이 안을 선택했는지, 검증 범위와 남은 입력.
3. [제조 공정·재료·견적 보고서](04_manufacturing/REPORT_KO.md)와 [전체 기능계통 명세](05_systems/SYSTEMS_SPEC_KO.md).
4. [독립 검토](06_verification/REPORT_KO.md): 원시 출력과 별도 계산의 대조 결과.

## 모델과 절단 자료

| 용도 | 파일 | 단위/주의 |
|---|---|---|
| 실제 금속8부품 전체 모델 | [Blender full360](02_cad/BLEND/C7_physical_full360.blend) | 좌표m, 화면치수mm; 두 실제 입구는 열려 있음 |
| 내부를 보기 위한 절개 | [Blender cutaway](02_cad/BLEND/C7_presentation_cutaway.blend) | 표시용으로 잘라낸 공간을 실제 누설/유로로 사용하지 않음 |
| CAD 조립/부품 | [STEP 폴더](02_cad/STEP/) | mm; local부품과 assembled부품의 변환을 중복 적용하지 않음 |
| 가벼운3D 표시 | [GLB full360](02_cad/GLB/C7_physical_full360.glb) | m; glTF Y-up, Blender Z-up 변환 검증 별도 |
| 명목 유체체적 | [Blender fluid](02_cad/BLEND/C7_fluid_full360.blend) | 계산용 입구 cap은 금속 부품이 아님; CFD 실행 결과가 아님 |
| 구멍을 막지 않은 벽/입구 역할 | [Blender fluid boundary roles](02_cad/BLEND/C7_fluid_boundary_roles.blend) | 벽과 두 개구 수학면을 분리 |
| 판재 순전개/트림 | [DXF·SVG](04_manufacturing/patterns/) | mm, NET_GEOMETRY와TRIM_ALLOWANCE 구분; 쿠폰 전 기계 절단 승인 아님 |
| 개별 도면 이미지 | [PNG 폴더](03_drawings/previews/) | 실제 출력축척은PDF/DXF에서 확인 |
| 전체 검토 묶음 | [ZIP](07_release/C7_Valveless_R1_Review_Package.zip) | 다운로드용; 파일 해시와 재현 코드를 포함 |

전개 시트19~23은 실제1:1이며 일부는A3보다 큰 사용자 정의 용지다. **100% 출력·페이지 맞춤 해제·100mm 체크바 실측**을 함께 확인한다. 출력 장치가 용지를 축소했다면1:1 전개로 쓰지 않는다. U관은 정확한 평판 전개가 불가능하므로 벤딩 발주도/검사도를 사용한다.

## 파일의 읽기 순서

| 폴더 | 내용 |
|---|---|
| `00_basis` | 기존 파일/커밋/해시, 원본 치수 감사, 사용자 최신 지시, 실제 새 프로세스 기준Blender 읽기 |
| `01_parameters` | 유일한 치수 기준master, R0→R1 변경/해시 |
| `02_cad` | 파라메트릭 생성 코드, STEP/Blender/GLB, 유체영역, 재열기·변환 결과 |
| `03_drawings` | 한국어23장PDF, 개별SVG/PNG/PDF/DXF, 치수 원장·출처·문서검사 |
| `04_manufacturing` | 재료 근거·공정·전개·부품/이음·검사·조건부 원가·U관 견적 요청 초안 |
| `05_systems` | 연료/점화/제어/지지 등28기능군, 미정값과 계측 계획, 조건부 열/부하 산술 |
| `06_verification` | 주 작성자와 분리한 계산/파일 검증·오류 기록·해결/미해결 상태 |
| `07_release` | 자원 감시 실행 로그·재현 안내·해시/버전·다운로드ZIP |
| `review` | 실제 팀 배치와 별도 최종 검토 기록 |

현재 리비전은 `C7-VL-MC-S15-R1`, master SHA256은
`8ca402aa73bad6076f3a043d9ae8d182d15407c93b94ac2c8b6397743f480146`이다.
이전1mm R0 산출물은 이력이며 현재 제작 치수로 혼용하지 않는다.

기존 C1–C6와 ThreeJS는 수정하지 않았다. 기존 C6의 냉간 직선화 모델 수치 결과를 이 U형상 엔진의 연소·추력·600초 수명 검증으로 사용하지 않는다. [재현 안내](07_release/REPRODUCE_KO.md)와 [현재 상태](07_release/RELEASE_STATUS.json)를 함께 확인한다.
