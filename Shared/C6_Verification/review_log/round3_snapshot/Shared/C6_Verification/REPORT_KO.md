# 기존 Turbojet · Valveless · Valved의 C6 평가

기존 설계의 형상과 계산을 재검사하고, 실패 재현·수치 설정 민감도·수학적 도구 시험·독립 원시 검산을 실행했다. 현재 자료는 **실제 세 엔진의 작동 또는 제작 승인 근거로 부족하다.** 원본 실패를 유지하며 실패를 구분해 설명할 증거와 다음 검증 경로를 추가했다.

대상 commit은 `4074f119b0a5ab248ac49bd7eab3a0234c9f9a41`이고 실제 HEAD 및 세 공통 parameter SHA가 요청값과 일치했다. 현재 유효한 주행 하중 요구는 없다. 과거30kg·15m/s·600초·50만원은 역사적 값으로 남겼고, 가속시간·주행저항이나 요구 추력을 임의로 만들지 않았다. 실제 점화·운전·제작 변경·원격 게시를 수행하지 않았다.

## 실제 수행 범위와 핵심 결과

| 범위 | 실행한 일과 얻은 결과 | 제한 |
|---|---|---|
| Turbojet 저차 매칭 | 원래 모델 재실행과27개 상태 검산. 두 명목 후보의 축동력 부족 약4.486/9.715kW 유지 | 가정한 맵/검색 범위 결과. 모든 가능한 설계의 불가능성이나 실측 성능이 아님 |
| Turbojet 음의 온도 | 원본 설정과 시간 간격 감소, 외부 반복 증가의 세 실제 native 실행 모두 fatal failure | 원본·변형 모두 실패. 정상 디퓨저 압력 회복·전체 엔진 CFD 아님 |
| Pulsejet 기존 냉간 필드 | 기존8개 case를 별도 파서로 적분. 두 coarse20ms 재실행은 각각 원시2,003파일 바이트 동일 | 직선화 wedge·고정 경계 진단. U곡관·6개 실제 밸브·외부 방사/FSI가 아님 |
| Pulsejet 음향 수지 | coarse 원본 Valveless 약4.97%, Valved 약12.36%로1% gate FAIL. 수치 변경 결과는 각 보고서/원시 JSON에 분리 | 큰 total enthalpy 분모의 통과로 음향 규모 실패를 가리지 않음 |
| 단순 관 native 시험 | 균일 상태,50/100/200셀 압력파와 별도 half-dt 실행. 해당 사전 waveform/h-source 수지 gate PASS |0.4ms 고정 격자 수학적 검증. 실제 엔진·GCL·장기 모드/감쇠 증거가 아님 |
| 재시작 |100+100step과 연속200step의 p/T/U/rho/phi 차이가 사전 엄격 기준을 넘음 | 재시작 FAIL. 보관된 checkpoint로 동등한 장기 continuation을 주장하지 않음 |
| 열 도구 시험 | CalculiX2.20의4/8/16분할 전도·자유 열팽창6개 coupon 및 독립 해석해 검산 PASS | 합성 재료/하중. 실제 회전부·곡관·리드·용접·수명 해석이 아님 |
| 형상 | 원본 Blender 새 프로세스 재열기, 단위/삼각형 대응·퇴화/교차·단면·간극·표본 포함 관계 조사 | 전체 gas–solid complement와 실제3D 체적 격자는 확정하지 못함 |

모든 분기의 실행·수치·모델 적용·실험 상태와 근거는 [STATUS_TABLE_KO.md](STATUS_TABLE_KO.md)에 있다. `COMPLETED/FAIL`은 정상적인 결과 조합이다. 세 엔진 모두 동일 제작본의 실험 검증 자료는 없다.

## Turbojet

원래 저차 계산의 수치 출력이 재현되었다. 별도 독립 검산은 strict root coordinate13/27 FAIL도 재현했다. 국소 잔차, Jacobian으로 예측한 좌표 보정, 여러 초기값의 국소 근 군집, JSON 직렬화를 따로 확인했다. 작은 잔차로 원래 좌표 기준을 낮추지 않았다. 여러 초기값에서 국소 한 군집을 찾은 결과를 전역 유일성 증명으로 바꾸지 않았다.

S3→S4 공급에서 약17.59/13.05kPa의 추가 정압 회복이 암묵적으로 필요했다. 실제 저장 S3의 정압·선회와 그 회복의 운동량/손실 근거가 연결되지 않아 공급량을 확정할 수 없다. 전압을 연소기 홀의 가용 정압으로 바로 쓰지 않았으며, 역류를 표현하지 못하는 순방향 홀 식의0을 실제 유량0의 증거로 삼지 않았다.

native 원본 실패의 fatal 시각은 약11.763µs이고, dt 절반은14.188µs, 외부 반복 증가안은10.565µs에서 실패했다. 원본에서 저장된45개 field는 과거 파일과 바이트 동일했다. fatal 로그의 음의 `T0`는 열역학 반복의 이전 온도 추정값이므로 첫 음의 온도 cell과 발생 시각을 완전히 특정한 것은 아니다. 초기장의 잘못된 음수 온도와 소스의 EOS 상수 차이를 원인으로 단정하지 않았다. 출구 역류와 마지막 저장장의 국부 악화를 기록했지만 단일 원인 해소를 주장하지 않는다.

실제 C5 유체 표면에는 최소 변경/성능 후보 각각2,145/2,293개 면적 퇴화 삼각형,1,288/1,514개 동일 좌표 기준 비다양체 edge가 있었다. source Blender에서도 확인되어 export만의 문제로 볼 수 없다. 전체 BVH 후보 교차를 분류했고, minimal 후보의 약1.963mm 실제 교차 선분과 성능 후보의 매우 작은 교차를 구별했다. 이는 별도 형상 복원·동등성 확인을 요구한다. 이번에 원본 healing/union을 시행하지 않았다.

[Turbojet 상세 보고](../../Turbojet/C6_Verification/REPORT_KO.md) · [형상 감사](../../Turbojet/C6_Verification/geometry/REPORT_KO.md) · [독립 검산](../../Turbojet/C6_Verification/independent_checks/REPORT_KO.md)

## Valveless와 Valved

원시8개 사례의 conventional 질량/total-enthalpy 장부와 음향 규모 장부를 각각 계산했다. 역사적 `E−h0M` 장부와 양의 이차 음향 에너지는 일반적으로 같은 양이 아니다. 설치 rhoPimpleFoam의 sensible-h 식에 맞춘 별도 장부는

`G_h = ∫[Cp·rho·(T−T0) − (p−p0) + rho·|u|²/2] dV`

를 저장항으로 쓴다. 이 식은 native `rho*h + rho*K − p`와 일치하는 상수 기준 변환이며, 저장된 h 기준과 같은 literal Cp를 쓴다. h 방정식에 없는 점성 traction work를 임의로 추가하지 않았다. 기존1D 점성 일 진단을 실제3D traction work 전체 재구성으로 부르지 않았다. nominal-R형 기존 산술과 source-h addendum 결과를 모두 보관했으며1% 기준은 바꾸지 않았다.

두 coarse의 exact 재실행은 각각20ms,10,000step,401개 저장 시점까지 완료했다. 시간 간격/외부 반복 변경은 원본 물리·격자·경계·외란·기록창을 유지한 개별 수치 변형이다. 성공적인 solver 종료와 음향 수지 합격은 별개다. 새 수치 비교는 [6개 재실행 비교표](PULSE_RETRY_COMPARISON_KO.md)에, 기존3격자/별도 dt 결과는 각 엔진 보고서에 있다. 외부 반복 증가로 얻은 개별 사례의 수지 PASS는 원래 FAIL이나 실제 엔진 적용성을 바꾸지 않는다. Endpoint50µs 표본 장부를 모든 PIMPLE substep와 실제 face interpolation의 보존 증명으로 승격하지 않았다.

Valveless의 U자 실제 유로 및 두 개구 공유 외부영역은 이번 native wedge에 포함되지 않는다. 따라서 곡관 운동량·실제 방사·지속 추력·자기여진을 확정하지 않는다. 리드/접촉/FSI gate는 NOT_APPLICABLE이다.

Valved에서는 실제6port의 면적과 리드0.152mm·스토퍼 간극의 표현을 조사했다. 고정 개방과 닫힘 자료는 움직이는 밸브 해석이 아니다. 기존 선형 리드 모델의 끝 변형비0.10은 그 모델의0.05 적용 한계를 넘는다. 단방향 압력 입력과 제한된 bank 저장항 검산은 실제 finite-storage thermodynamic valve 또는 양방향 FSI로 부르지 않았다. 인접 스토퍼 지지부의 고체 겹침은 형상 보고에 별도 증거로 남겼으며, 이것을 기체–금속 겹침과 혼동하지 않았다.

[Valveless 상세 보고](../../Valveless/C6_Verification/REPORT_KO.md) · [Valved 상세 보고](../../Valved/C6_Verification/REPORT_KO.md) · [에너지/결합 정의](../../Valved/C6_Verification/ENERGY_AND_COUPLING_AUDIT_KO.md)

## 오차와 판정의 범위

| 구분 | 확인한 것 | 남은 것 |
|---|---|---|
| 산술·직렬화 | literal 상수/`.14g` 재구성, residual/좌표 차이, 원시 hash | 전체 물리 모델의 타당성 |
| 공간 | native 관의50/100/200 axial refinement, 기존 pulse3격자 원시 검산 | 실제3D target 격자와 적격 점근 영역 |
| 시간·반복 | 관의 별도 half-dt, 원본 실패의 한 가지 변경 진단 | 충분한 time/iteration 분리와 장기 통계/주기 수렴 |
| 수지 | 정의별 저장항/flux·독립 원시 적분 | 원래 face/stage 전체 예산, 실제 회전/가변 체적/GCL |
| 경계·모델 | 원래 단순 경계와 실제 형상의 차이를 명시 | 실제 두 개구 방사·비선형 접촉·분무·열·축 매칭 |
| 실험 | 해당 제작본 측정 미확보를 명시 | 측정 불확실성과 별도 validation dataset |

관의 압력/속도 오차는 세분화에 따라 감소했으나 h-source 에너지 오차는 공간에 대해 비단조였다. 합성 전도/팽창은 정확 다항식과 출력 정밀도에 지배된다. 적격성 부족·roundoff 지배·미분리 시간오차에 GCI를 계산해 합격으로 만들지 않았다.20ms의 짧은 기록에서 정밀 고유주파수·감쇠·장기 평균을 확정하지 않았고 phase/amplitude를 맞춰 오차를 제거하지 않았다.

## 도구, 자원과 독립성

실측 환경은 Debian13.6/x86_64, visible CPU quota4, memory limit16GiB이고 총 admission 상한12GiB를 적용했다. 기존에 있던 Blender4.3.2, OpenFOAM1912 patch200626, CalculiX2.20을 실제 실행했다. v1912는 과거 실패와 수학적 진단용으로 격리했다. v2512 공식 catalogue는 접근했으나 시도한 배포 요청은 proxy403으로 실패했다. v2512 설치·컴파일이나 모든 대체 경로의 불가능성을 주장하지 않는다. 실제3D production은 도구 준비 외에도 형상/경계/모델 선행 검증이 완료되지 않았다.

원시 archive는 이미 복원되어 있어 중복 다운로드하지 않았다. 직렬 heavy queue, 매 job 메모리·디스크 admission, deadline과 live sample을 기록했다. [실측 비용](resource_pilot/REPORT_KO.md)은 실제 job 경과시간이며 작은 wedge의 비용을 전체3D/FSI 비용으로 외삽하지 않는다. loader·입력 문법·launcher 실패도 원인과 변경을 보존했다.

네 전문 담당은 실제 `gpt-6.1-sol / max`로 호출했고, 최종 검토는 별도 `gpt-6-astra / high`에 배정했다. 독립 담당은 producer 파서를 import하지 않고 원시 필드/FE 출력과 다른 수식·수치 방법으로 검산했다. 동일한 native solver와 공통 물리 가정은 공유하므로 서로 다른 구현의 일치가 실험 검증을 대체하지 않는다. 사용한 실제 설정은 [team_manifest.json](team_manifest.json), 최종 검토 범위·상태·수정 이력은 [review_log](review_log/README_KO.md)에 있다.

## 남은 우선순위

공급된 CAD의 전체 gas–solid complement·소스 면별 경계 분할과 Turbojet 퇴화/교차 진단을 먼저 완료해야 한다. 도구 준비 후 실제 형상의 작은 체적 격자·냉간 pilot을 수행하고, 재시작 old-time/history와 GCL을 별도 검증해야 한다. Valved는 실제 비선형 접촉·누설과 보존적인 양방향 단일 port 시험이 먼저다. 실제 연료·분사기·재료·열경계·압축기/터빈 맵·동일 제작본 계측이 확보되어야 열간/축자립/수명 주장을 평가할 수 있다.

이 미확보 정보와 미완료 분석을 구분한 [입력/측정 목록](NEXT_INPUTS_KO.md)과 [재개 방법](REPRODUCE_AND_RESUME_KO.md)을 남겼다. 원본과 새 파일은 SHA로 연결되며, 이번 결과는 제작 확정 도면이나 실물 운전 승인으로 표현하지 않는다.
