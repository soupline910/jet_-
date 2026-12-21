# 02_cycle 원문 출처·접근 기록

확인 기준일: 2026-10-21 Asia/Seoul (실행 환경 날짜 2026-10-20 UTC). 인터넷 자료는 원문/제조사 기재값과 본 계산의 가정을 구분해 사용했다. 원문 전체나 유료 도면을 산출물에 재배포하지 않는다.

| ID | 제목·URL | 실제 확인 위치와 사용한 내용 | 접근·한계 |
|---|---|---|---|
| N1 | NASA Glenn, [Compressor-Turbine Matching](https://www.grc.nasa.gov/www/k-12/airplane/ctmatch.html) | CW/TW 방정식, 같은 축의 압축기일–터빈일 균형, 설계점과 off-design 구분 | Firecrawl 원문 markdown 성공. 이 자료는 기본식이며 C1의 효율/맵/직경을 주지 않는다. |
| N2 | NASA Glenn, [Mass Flow Choking](https://www.grc.nasa.gov/www/k-12/airplane/mflchk.html) | Eq.10의 압축성 질량유량, Eq.19 및 뒤 식의 M=1 최대유량/목 면적 | web_run 원문 전체 텍스트 확인. 임계압력비는 이 완전기체 등엔트로피 식에서 계산했다. |
| N3 | NASA Glenn, [Thrust Equation](https://www1.grc.nasa.gov/beginners-guide-to-aeronautics/thrust-force/) | General Thrust Equation의 운동량+압력면적항; gas-turbine 항의 gross thrust/ram drag | web_run 원문 38–78행 확인. 압력추력이 0인 것은 계산상 비초크 분기의 pe=pa 조건이다. |
| M1 | JetCat, [P60-SE 공식 제품 페이지](https://www.jetcat.de/en/productdetails/produkte/jetcat/produkte/Eingestellte%20Produkte%20Zubehoer/p60_se) | Product information 및 Specifications: PR2, 공기유량0.16kg/s, 최대추력63N, max165000rpm, 연료240ml/min, 845g, Ø83×243mm, SFC0.183kg/(N·h); 5축가공 압축기, ECU V6, 가스시동/등유시동 옵션, 별도 2sLiPo | web_run 원문 94–130행 확인. 현재 단종 제품 경로. 엔진 표기 질량이 연료·탱크·배터리·카트 포함 총질량은 아니다. 성능의 시험 환경·오차·600초 고정점 내구성은 표에 없다. |
| M2 | JetCat, [SE Connection Chart](https://www.jetcat.de/jetcat/Connection%20Chart/Connection%20Chart%20SE/SE%20Connection%20Chart.PDF) | 1쪽 텍스트의 engine, fuel pump, battery, ECU, fuel tank, gas tank, filter, valve | web_run PDF 텍스트 성공. screenshot 호출은 이미지 표시 참조만 반환해 세부 배선의 시각 검증은 주장하지 않는다. 본 보고서는 배선 제작 도면을 발행하지 않는다. |
| M3 | JetCat, [JetCat P60 SE PDF](https://www.jetcat.de/jetcat/produkte/hobby/P60-SE/JetCat%20P60%20SE.PDF) | 공식 제품 페이지 download로 3쪽 PDF 존재 확인 | 텍스트 추출 0행. 이 PDF에서 추가 수치를 읽었다고 주장하지 않는다. M1에 읽힌 수치를 사용했다. |
| P1 | Hobbyexclusiv, [JetCat Strahltrubine P60-SE](https://www.hobbyexclusiv.de/JetCat-Strahltrubine-P60-SE) | 가격 표시 €1,899, VAT 포함/배송 별도; 판매자 사양은62N,190ml/min | web_run 원문 47–87행 확인. 제조사 현재 견적이 아닌 판매 페이지 표시가. 5–10일 표기도 재고 확약이 아니다. 판매자 연료/추력은 M1과 달라 성능 계산에는 사용하지 않는다. 공통 **환산 가정** EUR1=₩1,650에서 ₩3,133,350. 실시간 환율 아님. 한국 배송·수입세/국내VAT·현지 수출면세는 미견적. |
| A1 | R. Capata, M. Saracchini (2018), [Experimental Campaign Tests on Ultra Micro Gas Turbines, Fuel Supply Comparison and Optimization](https://www.mdpi.com/1996-1073/11/4/799), Energies11(4),799, [DOI](https://doi.org/10.3390/en11040799) | §2 starter가 초기 회전을 만들고 설정속도 뒤 꺼져 터빈이 구동; §4 5L 액체탱크/전기펌프/시동가스; §5 5분/측정점, 10회반복, 누적7h23m36s; §5.1 165000rpm에서161ml/min 및0.21kg/s, 자립속도50000rpm; §6 역설계/냉간압손 확장 및 연소효율0.8 가정; Table1 최대56N | Firecrawl 부족 후 Exa로 **공식 MDPI 본문** 전체 읽기 성공. web_run 직접은429; 보관소 PDF는 텍스트 깨짐. 논문 수치와 현재 M1값을 합치지 않는다. 600초 최고속 고정점 또는 새 DIY 엔진의 성공으로 해석하지 않는다. 원문이 출력하는 순축동력은 §6 모델값으로, 실제 사용가능 발전출력의 실측값이 아니다. |
| A2 | A. S. Tikhonov, A. I. Borovkov, A. Yu. Tamm (2020), [Numerical and experimental investigation of the main parameters of a small gas turbine engine](https://iopscience.iop.org/article/10.1088/1757-899X/986/1/012052/pdf), IOP Conf.Ser.Mater.Sci.Eng.986,012052, [DOI](https://doi.org/10.1088/1757-899X/986/1/012052) | §2 실험장치/계측, §4 Figures10–16과Table3: P200-RX 실물·계측개조체 비교, 60000–105000rpm 범위 비교; 센서 삽입 시 추력10–12%감소; 최대112000rpm 값은 외삽 포함; 고온 열전대 측정 문제 논의 | Firecrawl 최초 검색의 PDF 원문 markdown 성공, 뒤 Exa 원문 텍스트로 저자/본문 재확인. web_run PDF는 제한 오류. Exa metadata의 Author 표시는 본문 저자와 달라 사용하지 않았다. CFD 수행자는 논문 저자이며 본 작업은 CFD를 수행하지 않았다. 제조사 최대230N 값과 외삽을 실제112000rpm 계측이라고 부르지 않는다. |
| H1 | GTBA, [Schreckling FD-3 64](https://www.gtba.co.uk/engine_designs/schreckling.php) | Specifications:4–24N,75000rpm,0.87kg,110×265mm; Compressor: 합판+탄소섬유 원형과 알루미늄 개정 구분 | web_run 원문 성공. 제작자협회 소개로서 새 실측 캠페인/공력 맵/전체원가/600초 자료는 아니다. 원서/뉴스레터 부품 도면을 읽은 것으로 간주하지 않는다. |
| H2 | GTBA, [Kamps microturbine](https://www.gtba.co.uk/engine_designs/kamps.php) | 50N,103000rpm,1.140kg; KKK2018 압축기·분리 윤활탱크; 개정 구분 | web_run 원문 전체 확인. 구매 압축기 사례로 원래의 압축기 DIY 요구와 다르다. 전체600초/50만원 자료 없음. |
| H3 | GTBA, [KJ66](https://www.gtba.co.uk/engine_designs/kj66.php) | 75N,117000rpm,0.93kg; KKK5326-2018/2019, Inconel713 주조 터빈; 도면 공급중단 문구 | web_run 원문 전체 확인. 구매 회전체 기반의 비교안이며 C1의 자작 블레이드에 성능을 이전할 수 없다. |
| L1 | 로컬 저장소 `/workspace/rocket-planer/Turbojet/README.md`, `Shared/Blender/generate_concepts.py`, `dimensions_audit.json`, `turbojet_flow_audit.json`, `docs/sources/turbojet_source.md`, `docs/제작검토_상세안.md` | C1 형상가정과 기존 감사의 범위, 출구내경 계산, 실측 맵 부재 | 파일 읽기만 수행. Git 수정/게시 없음. 메시 경로 검사를 CFD·유량 검증으로 보지 않는다. |

## 접근 실패 및 사용하지 않은 주장

- Firecrawl가 `402 Insufficient credits`를 반환한 뒤 해당 서비스의 추가 호출을 중단했다. 초기 한 검색은 PDF 여러 개가 포함되어 출력이 과다했으며, 이후 URL별/다른 읽기 도구로 필요한 원문만 확인했다.
- DSTO [An Investigation into Performance Modelling of a Small Gas Turbine Engine, DSTO-TR-2757](https://www.dst.defence.gov.au/sites/default/files/publications/documents/DSTO-TR-2757.pdf)와 공식 소개 페이지는 web_run에서403. 검색 결과만으로 구체 성능을 검증했다고 주장하지 않고 본 계산의 보정 자료로 사용하지 않았다.
- MDPI web_run HTML/DOI/htm429, PDF 접근 오류. Exa 공식 원문 읽기로 A1만 보완했다.
- [LAPSE 재보관본 PDF](https://psecommunity.org/wp-content/plugins/wpor/includes/file/2006/LAPSE-2020.0753-1v1.pdf)는18쪽 문서임을 확인했지만 폰트 추출이 깨졌다. screenshot 반환에서 실제 화상이 전달되지 않아 이 문서의 시각검증을 주장하지 않는다.
- 논문에 제시된 압축기 역설계 치수표를 새 완전 블레이드 형상이나 C1 D140의 제작값으로 전용하지 않았다.
