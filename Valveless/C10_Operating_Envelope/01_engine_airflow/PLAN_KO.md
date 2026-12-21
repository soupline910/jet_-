# C10 A01 분포 음향·공기량 식별성 계획

적용 skill: writing-plans, verification-before-completion, Exa Search. 총괄의 명시한 실행 방법(담당별 준비·총괄 직렬 실행)을 따른다. 본 담당은 01_engine_airflow만 변경한다.

목표는 C7 명목6부재에서 길이/체적/방향을 다시 유도하고, 기존 C6 graph 모형과 다른 분포 Webster 원뿔 transfer 모형으로 온도·열린 끝 조건 민감도를 계산하는 것이다. 이는 곡선3D/열간 자율 작동 검증이나 실제 공기/연료 수요 선정이 아니다.

- [x] 입력 동결: 원본 master/common 사본, 출처 응답, 모형 입력, 사전 게이트.
- [x] 코드: 정확 원뿔/원통 transfer, PP/CP 해석 관, 원뿔 셀과 같은 체적의 원통분할 수렴, 물성/끝조건 시나리오, 명목3D경로/체적, 정규화 모드.
- [x] 총괄에게 코드·입력·게이트 해시/실행 명령/비용 제출. 총괄이 pilot_r0/campaign_r0 직렬 실행 완료. 동결 파일 보존.
- [x] 원시 출력과 사전 기준 대조. 저장 출력 산술/해시 감사는 NUMERICAL_AUDIT_R0.json에 보존. 독립 F 담당의 별도 구현/검산은 06_independent에서 관리하며 이 감사와 구분.
- [x] 한국어 보고서: 실측/계산/가정 구분, 정상 평균압과 변동 진폭 구분, 비식별성 방정식과 이를 닫는 계측. REPORT_KO.md/REPRODUCE_KO.md 작성.

주 인터페이스: results/{pilot_r0,campaign_r0}/modes.csv, geometry_segments.csv, convergence.csv, analytic_checks.csv, mode_shapes.csv, gates.json, summary.json, run_manifest.json. 독립 검산자는 주 계산 함수를 import하지 않는다.

검토 초점: 원뿔 진행방향을 뒤집는 오류, 원호 길이를 현 길이로 바꾸는 오류, end correction을 내부 CAD 체적으로 합치는 오류, 실제 U자 양쪽+X 입구와 직선화 모형의 차이 누락, eigenmode 정규화를 실측 진폭/평균 공기량으로 승격하는 오류.

재개 문서 감사: SOURCE_LEDGER.json은 동결 상태로 보존한다. sources/SOURCE_AUDIT_R0.json은 Webster 보존 본문이4.2절 도중에서 끝나6/7절 유도는 미확인이라는 범위 보정과, DOI초록/OCR/Exa응답해시의 한계를 기록한다. 신규 수치 해석/출처 회수/동결 코드 변경은 수행하지 않았다.
