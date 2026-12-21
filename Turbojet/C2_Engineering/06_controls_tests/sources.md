# 계측·제어·시험 근거 기록

확인: 2026-10-20 UTC / 2026-10-21 Asia/Seoul. 원문에서 확인한 내용과 이 검토의 제안·가정을 구분한다. 아래 어느 출처도 C1의 실제 최대 RPM, 허용 TIT/EGT, 연료 시동 램프 또는 회전체 운전 가능성을 입증하지 않는다.

| ID | 원문·확인 위치 | 직접 확인한 내용 | 적용 범위와 제한 |
|---|---|---|---|
| S01 | [NIST TN1297 Appendix A — Law of Propagation of Uncertainty](https://www.nist.gov/pml/nist-technical-note-1297/nist-tn-1297-appendix-law-propagation-uncertainty), A.1–A.5, 특히 식 A-3·A-7 | 감도계수·공분산을 포함한 합성표준불확도, 균등분포 반폭의 표준불확도 `a/√3` | 본 검토의 불확도 계산 방법. 센서의 실제 불확도 값이나 엔진 한계를 제공하지 않는다. |
| S02 | [NIST TN1297 §6 — Expanded Uncertainty](https://www.nist.gov/pml/nist-technical-note-1297/nist-tn-1297-6-expanded-uncertainty), §6.1–6.5 | `U=k·uc`, 정규 근사 등의 조건에서 `k=2`가 약 95% 포괄에 해당 | 여기서는 예시 `k=2`를 명시한다. 시간열 전체의 동시 95% 보증이라고 해석하지 않는다. 해당 페이지는 갱신 중단 안내도 표시한다. |
| S03 | [NIST Policy on Metrological Traceability](https://www.nist.gov/calibrations/traceability), Introduction 및 Policy Statement 1·3·5 | 문서화된 교정사슬과 각 단계 불확도, 측정결과 제공자의 추적성 근거 책임, 추적성만으로 사용목적 적합성을 보장하지 않음 | 학교 장비를 빌렸다는 사실만으로 목표 정밀도를 충족했다고 계산하지 않는 이유. |
| S04 | [NASA Glenn — Thrust Equation](https://www1.grc.nasa.gov/beginners-guide-to-aeronautics/thrust-force/), General Thrust Equation | 출구·입구 운동량과 압력면적항을 포함한 일반 추력식 | 정지추력을 15m/s 순추력으로 대체하지 않는 근거. 구름저항·항력계수 값은 이 자료에서 가져오지 않았다. |
| S05 | [NI — Overview of Open Thermocouple Detection](https://www.ni.com/en/support/documentation/supplemental/10/overview-of-open-thermocouple-detection.html), How an OTD Circuit Functions, OTD Induced Offset Errors, Caveats | 단선 열전대도 그럴듯한 전압을 줄 수 있음, 단선 검출과 그 검출 전류의 오프셋, 배선저항·정착시간 영향 | 온도 숫자 하나와 유효성/단선 상태를 함께 기록하는 이유. 이 검토는 이 문서의 특정 NI 제품 오프셋 수치를 C1에 전용하지 않는다. |
| S06 | [NI — Anti-Aliasing Filters and Their Usage Explained](https://www.ni.com/en/shop/data-acquisition/measurement-fundamentals/analog-fundamentals/anti-aliasing-filters-and-their-usage-explained.html), Introduction | ADC 이전 대역 제한과 Nyquist 조건, 실제 필터의 천이대역 때문에 추가 표본율 여유 필요 | 보고서 표본율은 설계목표이며, 확정 신호대역·실제 필터로 다시 검토한다. 디지털 후처리만으로 아날로그 에일리어싱을 제거했다고 하지 않는다. |
| S07 | [JetCat ECU V10.0 제조사 제품 설명](https://www.jetcat.de/en/productdetails/produkte/jetcat/produkte/zubehoer/Elektronik/ECU/ECU%20-V10.0%20Fuer%20P300-RX), Features/functions 및 Dimensions | 펌프·밸브·센서 진단, 운전기록, 냉각 종료 후 전원 자동차단 기능. 제조사는 비행 종료를 위한 센서 고장 시 비상운전도 설명 | 상용 ECU도 종료/냉각/진단을 분리함을 보여 주는 비교 근거. 본 지상 시제품의 센서 손실 즉시 연료 차단은 별도의 설계 제안이며 제조사의 보편 규칙이 아니다. 해당 ECU는 DIY C1용으로 선정하지 않았고 가격·질량·적합성도 확인하지 않았다. |
| S08 | [JetCat P20-SX/SE 보충 설명서](https://www.jetcat.de/jetcat/Bedienungsanleitung/P20%20SX_Anleitung_%20deutsch_%20221111_%20.pdf), PDF 6쪽 중 물리 p5의 P20-SE Features | 수신기 전원과 ECU 냉각 종료의 분리, 냉각 감시, 펌프 검출 관련 설명 | 공식 사용자설명서 목록에서 링크를 따라 PDF 텍스트를 확인했다. 전체 엔진 기본 설명서가 아닌 보충 문서다. 공급 압력·호스 길이·펌프 정비 방식 등의 특정 엔진 지침은 C1 설계로 전용하지 않았다. |

## 로컬 입력

| ID | 파일·확인 위치 | 내용과 제한 |
|---|---|---|
| L01 | `./TEAM_BRIEF_KO.md` | 총 출발질량30kg, 목표15m/s 600초, 전체 제작비50만원, 학교 장비, 공통 부하 가정. 설계·가격·성능 실측값이 아니다. |
| L02 | `/workspace/rocket-planer/Turbojet/README.md` | C1은 형상 검토. 연료/윤활/압력/온도/시동 조건 미정. |
| L03 | `/workspace/rocket-planer/Shared/Blender/generate_concepts.py`의 `fuel_network()`·`turbojet()` | 8개 분사기 위치와 비공력 회전체·구멍은 설명용 배치. ECU 센서·실제 분사기 사양이 아니다. |
| L04 | `/workspace/rocket-planer/Shared/Blender/dimensions_audit.json`의 `03_turbojet_concept`, `turbojet_flow_audit.json` | 형상·단위·선분 교차 검사 17건. CFD·유량·미립화·회전·추력 증거가 아니다. |
| L05 | `/workspace/rocket-planer/docs/sources/turbojet_source.md`·`.json`, `/workspace/rocket-planer/docs/제작검토_상세안.md` | 이전 문헌과 예산/시험 결손 검토. 타 엔진의 RPM·온도·연료량을 C1의 운전한계로 복사하지 않았다. 외주가격과 600초 성능이 미검증이라는 제한을 유지한다. |

## 수치의 출처 분류

- **사용자 요구:** 30kg, 15m/s, 600초, 500,000원. 가속 시간·속도 허용오차는 미지정.
- **공통 가정:** `ρ=1.225kg/m³`, `g=9.81m/s²`, `Crr=.02`, `CdA=.30m²` 및 비교 `.01/.10`. 측정된 카트 특성이 아니다.
- **자체 계산:** 유지47.22975N, 30초 가속 예시 도달 직전62.22975N, 저저항 예시16.72425N, 유지구간 최소 경로9,000m.
- **본 담당의 제안:** 계측 정확도·표본율 목표, 가드밴드 판정, 독립 연료차단 기능. 실제 부품의 보증 사양이나 확정 엔진 한계가 아니다.
- **계산 교육용 가정:** 힘 불확도 각 성분0.10N, 연료3g/s·저울 끝점 표준불확도0.5g·간격10/60초, 시계20ppm·트리거1ms, 속도 표준례의 가속도 경계0.5m/s². 전부 가상 예이며 엔진 운전점으로 쓰지 않는다.
- **가격/질량:** 선정 부품·현재 실견적·실측 질량 없음. 대여료0원과 비탑재 질량0kg는 학교 대여 확인을 조건으로 한 계상 가정만 존재한다.

## 접근·검증 범위

원문 웹 페이지와 공식 PDF 텍스트를 도구로 열어 위 항목을 확인했다. 검색 요약만으로 원문 검증을 주장한 항목은 없다. S08은 PDF 전체를 시각 대조하지 않았으므로 그림 배선이나 치수 근거로 쓰지 않았다. 가격 조회·견적 요청·구매는 수행하지 않았다. 대형 논문/PDF나 유료 설계자료를 재배포하지 않는다. 위 S01–S08의 접근 실패는 없었다.
