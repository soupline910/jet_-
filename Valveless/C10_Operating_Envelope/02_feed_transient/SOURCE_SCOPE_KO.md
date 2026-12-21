# C10 공급 동특성 · 출처와 적용 범위

2026-10-31 UTC. 이 문서는 `C10-FEED-R2-JSON-SERIALIZATION-ONLY` 계산의 입력 근거와 해석 한계를 기록한다. 실제 엔진 유량·압력·온도 측정은 없다. 새 공개 자료를 조회하거나 공급자에게 연락하지 않았으며, C9에 보존한 제조사 추출문과 원시 도구 응답을 재사용했다. 구조화 출처와 현재 파일 해시는 [source_scope.json](source_scope.json)에 기록한다.

## 제조사 자료에서 가져온 것

O’Keefe 정확 품목 [B-28-SS](https://catalog.okeefecontrols.com/item/precision-metal-orifices-npt-connections/precision-metal-orifices-npt-hex-nipple/b-28-ss), [B-39-SS](https://catalog.okeefecontrols.com/item/precision-metal-orifices-npt-connections/precision-metal-orifices-npt-hex-nipple/b-39-ss), [B-55-SS](https://catalog.okeefecontrols.com/item/precision-metal-orifices-npt-connections/precision-metal-orifices-npt-hex-nipple/b-55-ss)의 각 14개 공기 유량점이 입력이다. 각 구경 자체의 곡선을 사용하며, 다른 구경의 면적비로 계수를 복사하지 않는다. C9 출처 ID는 B02/B03/B05이며 조회시각은 2026-10-30T10:09:17.361Z다.

확인 절은 각 품목의 `Air Flow Notes`, `Air Flow at Pressure — SCFH/SLPM`, `Flow Data Status`, `Flow Direction`, 재료·구경·접속·게시 압력 정격이다. 표준 체적 기준 70°F/14.7 psia와 상류 공급 게이지압 1–100 psig를 구별한다. 실제 시험 상류 기체온도는 기록되지 않아 C9의 294.261 K 교정 가정을 계승한다. `Generic` 표는 제공될 개별 시편의 교정 성적이 아니다.

[제조사 가스 기술자료](https://www.okeefecontrols.com/wp-content/uploads/TechBrief-GAS-FLOW-5.18.19.pdf)의 `Gas Flow Technical Data`와 `Extension of Orifice Flow Data`가 대기 방출 해석과 공기/다른 기체 환산의 범위를 보완한다(C9 G01, 2026-10-30T10:12:18.155Z). 문서의 숫자 프로판 표준체적 배율 0.80은 근사이며, C10에서 이를 프로판 실험 교정이나 시간 응답 검증으로 사용하지 않는다. 추출 과정에서 수식 근호가 소실됐고 rotameter 문장에 14.7 psig라는 상충 표기가 있어 해당 문장은 사용하지 않았다.

보존된 페이지는 추출 텍스트이며 원 HTML/PDF 바이트를 내려받은 자료가 아니다. SHA256은 로컬 추출문과 전체 저장 도구 응답의 동일성을 확인한다. 제조사 서버 원바이트의 진위·현재 게시 상태를 증명하지 않는다. 원 출처 장부는 [C9 SOURCE_LEDGER.json](../../C9_Component_Selection/01_injector_catalog/SOURCE_LEDGER.json)이다.

## C9에서 이전한 계산과 C10의 새 가정

| 항목 | 이번 사용 | 남는 한계 |
|---|---|---|
| 제한기 CdA | C9의 SKU별 14-knot 보간, donor 절대압 함수 | 공기→293.15 K 프로판 이전이며 실제 연료·역방향 교정 없음 |
| 표 범위 | C9 정체압 knot 약 108247.69–790828.66 Pa_abs | C10의 정압 노드를 정지 저장소 donor압으로 근사하므로 static/total 기준 오차를 별도 출력 |
| 프로판 물성 | C9 `properties.json`; R=188.5553 J/(kg·K), γ=1.129816, c=249.9012 m/s | 고정 온도·이상기체 선형 음향이며 실제 조성·열유입·실가스 노즐 해가 아님 |
| 호스 | L=1.5 m, ID=6.3 mm, K=5, 조도 1.5 µm | 해석용 손실 가정; 정확 공급품의 압력/유량/주파수별 곡선 없음 |
| 랜스 | ID=4 mm, L=0.15/0.35/0.55 m; 별도 ID=3 mm 민감도 | 설계 민감도이며 C7 서비스 스텁이나 제작 확정치가 아님 |
| 평균 손실 | 등온 p² Darcy 손실과 정상 제한기 유량의 한 개 해 | 가속항·평균 대류·실제 부속 손실을 완결하지 않음 |
| 강제 소스 | 0.5/2 bar_g의 이상적 일정압 | 실제 GOK 01 542 16의 droop·lockup·동적 임피던스 미확보 |
| 강제 챔버 | 평균 101325 Pa_abs, 정현 진폭 1/5%, 50/100/180 Hz | 실제 엔진 파형·연소 피드백·자기여진을 식별하지 않음 |
| 냉간 계량 출구 | 랜스 전구경 압력해방 경계 | 실제 분출구·제트·혼합·추가 출구 손실 없음 |

고정 c의 분산 선형 질량/관성 방정식과 선형화 Darcy 저항은 작성자가 선언한 모델이다. 모델 수치 검사는 식의 해석해·전달행렬·원시 수지와 비교한다. 이 과정은 실제 호스/제한기/조압기의 동특성 측정을 대신하지 않는다. 실제 물성·유량 불확실성은 수치 잔차로 줄어들지 않는다.

## 수지·역류·열의 의미

양의 q는 소스에서 챔버로 향한다. 소스·계량부·팁의 부호 있는 유량을 그대로 보존한다. 냉간 계량 구성의 팁 유량은 마지막 관 유량에서 출구 반 셀 저장률을 뺀 값이다. 음의 팁 유량은 지정 압력에 따른 역방향 변위/침입 가능성이다. 실제 고온 연소가스의 조성·온도·혼합·반응·화염 전파는 계산하지 않는다. 양방향 사용 가능 문구도 동일 역방향 Cd나 화염 차단을 뜻하지 않는다.

질량 수지는 원시 q_source−q_tip 적분과 저장 질량 변화를 비교한다. 선형 엔탈피 장부 `δU=h0δm`, `h0=cpT`는 같은 질량식에 대수적으로 연결된 검사다. 실제 유입/유출 가스의 비선형 엔탈피·운동에너지·열전달 수지 검증으로 승격하지 않는다. 별도의 음향 에너지 장부는 압력·관성 저장, 경계 p′q′/ρ 일, 계량부 교환, 선형 관 마찰 소산을 포함한다. 화학에너지·연소 열발생·열간 내구성은 포함하지 않는다.

`03_thermal_interface`의 ID=4 mm, 총길이 0.15/0.35/0.55 m와 치수만 맞춘다. 이번 공급 계산은 293.15 K이며 열 모듈의 위치별 온도를 다시 받아 c·밀도·CdA·열팽창을 갱신하지 않는다. 따라서 열–음향 연성 해가 아니다. 실물 온도 정격·좌면·씰·접속은 다른 담당의 정확 부품 장부와 별도로 닫아야 한다.

## 판정 경계

게이트는 [gates.json](gates.json)에 사전 고정했다. 수치 검증, `WITHIN_STATED_LINEAR_DOMAIN`/`OUTSIDE_LINEAR_MODEL_DOMAIN`, 실제 엔진 `MISSING_INPUT`을 분리한다. 모든 accepted step의 램프/이전 주기를 포함한 극값으로 압력 5%, Mach 0.10, 평균 관 압력 편차 2%, donor 범위와 기상 한계를 검사한다. 범위를 벗어나면 결과를 지우거나 한도를 완화하지 않는다. 큰 선형 전달 이득도 적용 진폭 상한과 함께 읽어야 한다.

정확 요구 연료량·동기 압력 이력·연료 조성·조압기 전달 특성·실제 가스/금속/씰 온도·연료별/역방향 교정·실물 접속/정격이 미확보다. 50만원 전체 국내 도착 가격과 600초 열간 내구성도 이 모듈에서 입증하지 않는다. 엔진 질량은 최적화 기준에서 제외한다. C9 B20 두 모델 FAIL, 원 0.15–1.5 g/s 피복 FAIL과 열간 조립체 미승인을 유지한다.
