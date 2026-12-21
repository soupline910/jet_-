# C7 R1 독립 검토

현재 기준은 **C7-VL-MC-S15-R1**, master SHA256
`8ca402aa73bad6076f3a043d9ae8d182d15407c93b94ac2c8b6397743f480146`다.
이 문서의 합격은 명시한 디지털 검사 범위에만 적용한다. 실측 제작본,
제작 공정 자격, 작동 엔진·추력·600초 수명·예산 충족은 승인하지 않았다.
STEP와 C7 BLEND/GLB 최종 독립 readback은 완료했다.
[최종 기계 판정](FINAL_VERDICT.json)은 같은 source와 실제 파일 SHA에 연결된다.

## 근거와 독립성

[사전 게이트](PREDECLARED_GATES.md)와 [수치 한계](predeclared_gates.json)는
새 C7 master/CAD/도면/전개를 보기 전에 정했다. R1 두께 변경 뒤에도 이
한계를 완화하지 않았다. 검사기는 producer의 설계 생성/검증 함수를
import하지 않는다. STEP reader는 동일한 설치 OCC 커널을 사용하므로
다른 커널의 독립 증명이라고 부르지 않는다.

숫자는 명목 설계·독립 계산·문헌·실측을 구분한다. 실측 자료는 없으며
공란을 0이나 승인값으로 채우지 않았다. 최신 사용자는 엔진 질량을 선택
목적에서 제외했다. 30kg은 이전 카트 기준조건이며 실제 완성 질량 또는
30kg 적재물에 엔진 질량을 더하라는 조건으로 바꾸지 않았다.

## 현재 디지털 검사 상태

| 범위 | 결과 | 원시 근거와 적용 한계 |
|---|---|---|
| 선언한 C5/C6 기준 파일 6개 SHA | PASS | [independent_reference_results.json](independent_reference_results.json). 원본 명목 수식 12개 산술 검사 포함; 전체 저장소 보존은 총괄의 별도 manifest 범위다. |
| 새 프로세스 C5 BLEND와 실제 GLB | PASS | 총괄 큐에서 이 폴더의 raw reader를 실행했다. 별도 파서의 [전체 2부품 oriented triangle 대조](c5_fresh_blend_glb_comparison.json)는 자유 정렬·스케일 맞춤 없이 1µm 한계를 만족한다. |
| 동결 R1 source와 명목 참조 | PASS | [65 source 검사](independent_master_results.json). 원통/원뿔대/Pappus 적분과 서비스 구멍 단면 quadrature를 별도 구현했다. |
| 계통 원시 산술과 source 연결 | PASS, 조건부 모델 | [129 검사](independent_systems_results.json). 열 상태를 양면 열유속·금속/단열 전도 식에 직접 재대입했다. 실제 310S 운전온도·수명 검증이 아니다. |
| 전체 계통 요구·분기·미정·발행 의미 | PASS, 공개 범위 | [317 일관성 검사](independent_system_contract_results.json). 8개 몸체 부품과 28개 기능 요구 항목을 확인했다. 미선정 구매품을 확보한 것으로 세지 않는다. |
| 실제 5개 제조 DXF/SVG | PASS | [76 경로/단위 검사](independent_patterns_results.json). 원형호·직선 윤곽 폐합과 독립 중립면 수식을 대조했다. Inkscape 실 글꼴 경계에서 잘린 문구 0개다. |
| 실제 23쪽 PDF·치수 원장 | PASS | [545 검사](independent_drawings_results.json). 75개 원장 치수를 재계산하고 PDF 점 좌표의 1:1 경로/100mm 바·용지·사용 글꼴·source SHA를 읽었다. 제조 공차나 프린터 교정을 보증하지 않는다. |
| STEP 21개·고체 접촉·기체/금속·개구 | PASS, 명목 BRep | 총괄 큐에서 이 검증기의 [380 검사](independent_step_package_results.json)를 실행했다. 8개 금속 고체, 28개 부품쌍/7개 의도 접합, 기체×금속 8쌍, 양 개구에 실제 금속 cap이 없는 상태를 대조했다. 동일 OCC 커널 범위다. |
| C7 BLEND/GLB 전체 삼각형·단위 | PASS | 4개 새 Blender 프로세스 raw를 [별도 GLB 파서](independent_mesh.py)로 비교했다. 20개 표현 부품/848,972개 oriented triangle, 최대 대응 corner 차0.03085µm다. [384 정합 검사](independent_geometry_summary_results.json)가 실제 파일/단위/source·STEP 대비 mesh 면적/체적을 연결한다. |
| mesh의 해석적 chord 상한 | PASS, 명시한 metric | producer의 supporting-surface 전체 barycentric/3D 서비스 경계 chord 증명과 구현을 검토하고 보고서 상한을 별도 재계산했다. export 예산 포함0.0089876966564mm로 사전0.025mm 이내다. finite trimmed-face Hausdorff 전체 증명은 **NOT_ASSESSED**다. |

PDF의 큰 1:1 시트는 P001 420×500mm, P004 1350×297mm,
P005 420×330mm다. A3로 축소한 뒤 실제 크기라고 표기하지 않았다.
원추의 정상 두께와 외면 단차, P007의 자체 OD6/ID3 벽1.5mm,
P008의 축방향 1mm, 실제 미선정 injector와 냉간 cap의 구분을 확인했다.
주요 조립/등각/단면·P007·BOM·수정된 P005 전개를 직접 시각 검토했다.
최종 PDF SHA256은
`4b63a77da641cfa0b009f615185baa9d74ff31238e9acb3d428d2c1d984c3d40`다.

## 독립 명목 수치

주유로 6구간만의 기체 체적은8,033,902.9195831mm³,
흡입 개구에서 배기 개구까지 중심선 길이는2,152.7433388230816mm다.
서비스 스텁이 밀어낸 주유로와 막힌 lumen을 반영한 냉간 기체 체적은
8,034,030.722300691mm³다. 서비스 구멍을 차감하고 P007/P008을 포함한
8개 금속 부품 합은689,645.479377814mm³, 밀도7800kg/m³의 명목 질량은
5.379234739kg다. 외접 범위는 mm 단위
`[[4, -147.7407693063, 142.2592306937], [1400, 121, 281]]`다.
이는 용접 비드·성형 감육·부착물·실측을 포함한 완성 중량이 아니다.

1.5mm 선택은 제작 여유를 위한 제안이다. **최적 추력·최장 수명·최고
성능으로 입증된 두께는 아니다.** [R1 선택/주장 검토](R1_CLAIMS_REVIEW.md)는
명목 내부유로 보존과 두께/열용량/제작성의 구분을 기록한다.

## 남은 발행 보류와 발견 사항

[findings.json](findings.json)에 ID·중요도·근거·수정·재검사를 기록했다.
R0의 잘린 SVG 문구, layer 불일치, 두께 일괄 표기 문제와 P005 1:1 PDF의
제목/하단선 간섭은 수정 후 재검사했다. 초기 실패 PDF/PNG와 raw 결과는
`history/`에 보존했다. 원추 두께의 source/전개/도면은 일치하며 STEP
검사에서도 두 실제 cone surface의 반경 차와 각도로 정상두께1.5mm를
재계산했다. 조치 가능한 디지털 발견 사항은 남지 않았다.

- **C7-IV-001 / HOT 기능 BLOCKER:** 연료 미정, 실제 분사기·공급 특성,
  연소 자기유지·추력·소비량·온도·600초 성능의 증거가 없다.
- **C7-IV-002 / 제작 공정 MAJOR:** 실제 로트/성형 최소벽·용접/WPS·검사,
  cap 고정/밀봉, 압력·금속온도·구속/피로/creep 입력이 미확정이다.

두 보류는 명목 몸체 자료의 작성 자체를 막지 않으며 실제 절단/성형/용접
공정 또는 운전 발행을 대신 승인하지 않는다. 전체 시스템 가격도 미정이다.
R1 부분 계획비380,996–1,007,490원은 실견적이 아니며, 최저값을 써도
50만원에서119,004원이 남는다. 연료/분사/점화/제어·계측·카트 등 제외
항목의 실제 비용 없이 예산 충족을 주장하지 않는다.

## 재현

경량 검사는 저장소 루트에서 다음을 실행한다.

```bash
python Valveless/C7_Fabrication/06_verification/independent_reference.py
python Valveless/C7_Fabrication/06_verification/independent_master.py
python Valveless/C7_Fabrication/06_verification/independent_systems.py
python Valveless/C7_Fabrication/06_verification/independent_system_contract.py
python Valveless/C7_Fabrication/06_verification/independent_patterns.py
python Valveless/C7_Fabrication/06_verification/independent_drawings.py
python Valveless/C7_Fabrication/06_verification/independent_geometry_summary.py
python Valveless/C7_Fabrication/06_verification/independent_links.py
```

STEP/Blender readback과 CAD chord 작업은 총괄 자원 큐에서 수행한다.
완료 주장에는 해당 새 결과와 입력/코드 SHA를 함께 확인해야 한다.
