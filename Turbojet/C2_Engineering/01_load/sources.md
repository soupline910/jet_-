# C2 부하·카트·질량 담당 근거 기록

검토 기준일: 2026-10-21(Asia/Seoul). 이 담당은 가격을 조사하거나 견적을 확정하지 않았다. 아래 외부 자료는 실제 반환된 본문을 읽었으며, 전체 논문·도면·웹페이지를 재배포하지 않고 필요한 수치와 확인 위치만 기록한다.

| ID | 원문·확인 위치 | 읽은 내용과 사용 범위 | 열람 상태 |
|---|---|---|---|
| S0 | [공통 지시](../TEAM_BRIEF_KO.md), `사용자 요구와 장비`·`공통 계산 기준` | 출발 총질량 30kg, 지상속도 15m/s, 그 속도에서 600초. 30초 가속은 예시. ρ=1.225, g=9.81, Crr=.02, CdA=.30은 기준 가정. 50만원은 전체 한 방식의 최초 제작비. | 로컬 원문 읽음 |
| S1 | [NASA Glenn, Drag Equation](https://www1.grc.nasa.gov/beginners-guide-to-aeronautics/drag-equation/), `Drag Coefficient`·`Reference Area`·`Lift Coefficient` | D=Cd·ρ·V²·A/2. Cd와 기준면적의 정의를 함께 명시해야 한다. 엔진으로 유입되는 공기의 ram drag는 통상 엔진 순추력에 포함된다. 실제 CdA의 값은 이 자료에서 얻지 않았다. | Firecrawl 본문·HTTP200 읽음, scrapeId `01a159da-3e9e-772e-bcdf-1c394e1a0a44` |
| S2 | [NASA Glenn, Thrust Equation](https://www1.grc.nasa.gov/beginners-guide-to-aeronautics/thrust-force/), `Momentum and Force`·`General Thrust Equation`·`Gas Turbine Engine` | F=ma, 일반 추력 F=(ṁV)e−(ṁV)0+Ae(pe−p0). 순추력에서 유입 운동량을 뺀다는 경계 정의. 정지 시험에서의 힘과 15m/s 설치 순추력의 구분에 사용. | Firecrawl 본문·HTTP200 읽음, scrapeId `01a159da-644b-732c-a295-234bbaa656e9` |
| S3 | [Blickle, Dynamic & static load capacity](https://www.blickle.us/en-us/guide/load-capacity), `Dynamic load capacity`·`Recommended safety factors for different applications` | 동적 하중은 DIN EN 12527–12533/ISO 22878–22884 시험과 관련. 제조사는 표준 적용조건에 4km/h, 평탄한 표면, 동일 하중 분포 등을 명시하고, 볼베어링 바퀴도 4km/h 초과 시 하중 감액이 필요하다고 설명한다. 바퀴별 하중이 다를 수 있다. 이 일반 안내만으로 54km/h 허용하중·수명·제동 정격을 얻을 수 없다. | Firecrawl 검색요약 후 원문 읽기는 실패. Exa `web_fetch_exa`, maxCharacters=20000에서 필요한 본문 전체 읽음 |
| S4 | [eCFR, 40 CFR §1066.305](https://www.ecfr.gov/current/title-40/chapter-I/subchapter-U/part-1066/subpart-D/section-1066.305), 문단(a) | SAE J1263/J2263 코스트다운으로 속도별 도로부하 계수를 구하는 자동차 절차. 본문은 115–15km/h, 건조·평지, 기준 20°C/98.21kPa, 무풍·무강우를 명시한다. 도로부하를 속도 함수로 측정한다는 원칙만 참고한다. 이 카트에 법적 적용·SAE 준수·해당 숫자의 합격기준을 주장하지 않는다. | Firecrawl 검색요약 후 원문 읽기는 실패. Exa `web_fetch_exa`, maxCharacters=20000에서 §1066.305 본문 읽음 |
| S5 | [NASA Glenn, Specific Fuel Consumption](https://www.grc.nasa.gov/www/k-12/airplane/sfc.html), 정의·단위·마지막 운용 예시 | TSFC=ṁfuel/F. 페이지의 미터계 단위는 kg/(h·N). SI 초 단위로 쓰려면 3600으로 나눠 kg/(N·s)로 변환. 엔진·속도·고도에 따라 변하므로 이 페이지의 대형 엔진 예시 효율을 소형 DIY 엔진에 대입하지 않음. | Exa `web_fetch_exa`, maxCharacters=14000 본문 읽음 |
| S6 | [NIST, SI Units](https://www.nist.gov/pml/owm/metric-si/si-units), `Base and Derived Units` | 질량 단위 kg, 길이 m, 시간 s, 속도 m/s, 가속도 m/s². 힘 N=kg·m/s²는 F=ma로 차원을 확인했다. | 요청 URL `https://physics.nist.gov/cuu/Units/units.html`의 NIST 새 페이지 본문을 Exa로 읽음 |
| L1 | `/workspace/rocket-planer/Turbojet/README.md` | C1은 형상 검토 모델. 650mm×OD180mm, 포트 포함 높이198mm. 카트 외형·완성 엔진 질량·항력·작동 성능은 주어지지 않음. | 로컬 원문 읽음 |
| L2 | `/workspace/rocket-planer/Shared/Blender/generate_concepts.py`, 머리말·`reset`·`finish`·`fuel_network`·`turbojet` | 형상 포장 가정, `CONCEPT ONLY / NOT FOR FABRICATION`. 메시 두께·형상 치수로 엔진 건조 질량 또는 작동 사양을 확정하지 않음. | 관련 원문 읽음 |
| L3 | `/workspace/rocket-planer/Shared/Blender/dimensions_audit.json`·`turbojet_flow_audit.json` | 치수와 선택 경로의 정적 메시 검사. 17개 통과는 유동·압력·추력·600초 검증을 포함하지 않음. | 로컬 원문 읽음 |
| L4 | `/workspace/rocket-planer/docs/sources/turbojet_source.md`·`docs/제작검토_상세안.md`, 부하 예시·독립 프레임 | 기존 47.23N/62.23N 예시의 맥락, 별도 1500×500×30mm 받침 프레임 명목질량7.596kg. 이 프레임은 카트 지정품·시험대 완성품이 아님. | 로컬 원문 읽음. 이 담당은 해당 문서가 인용한 엔진 원서를 추가 검증하지 않음 |
| I1 | root의 C2 내부 전달, 본 작업 중 수신 | 후보A의 조건부 주기 계산: 연료600초=1.48kg. P60-SE 비교: 제조사 보고라고 전달된240ml/min, 엔진845g, 정지63N. 이 담당은 전달값의 단위 변환과 질량 여유만 계산. 후보A와 P60-SE는 다른 안이며 혼합하지 않음. | 내부 입력. 엔진 원문 재검증은 엔진·통합 담당 범위; 15m/s 순추력·DIY 충족으로 취급하지 않음 |

## 접근 실패와 대체 경로

1. S3·S4의 Firecrawl 원문 추출 요청은 `Insufficient credits`로 실행되지 않았다. 같은 요청을 재시도하지 않았다. 검색 결과 요약만 읽은 상태에서는 원문 확인으로 기록하지 않았다.
2. 표준 라이브러리 `urllib`로 S3·S4에 직접 접속했으나 두 URL 모두 `Tunnel connection failed: 403 Forbidden`이었다.
3. Tavily 추출의 동일 URL 묶음은 `ip_rate_limit_exceeded`, keyless, retry-after60초를 반환했다. 계정 인증이나 유료 결제를 시작하지 않았다.
4. Exa의 URL 본문 읽기로 S3·S4를 확보한 뒤 해당 본문을 검토했다. SAE J1263/J2263 유료 원문 전체는 확보하지 않았고, SAE 절차대로 시험을 했다고 주장하지 않는다.

구름저항계수·CdA·허용 풍속·속도 허용오차·제동 한계·시험 합격 여유·구조 안전계수에 외부 원문이 제시하지 않는 숫자를 지정하지 않았다. 표에 있는 가정 범위는 수학적 민감도이며, 전형값 또는 운용 승인 범위가 아니다.
