# 터보제트 C2 공학 검토

총질량30kg 카트를15m/s로600초 움직이는 터보제트에 필요한 요소를 GPT-6.1-sol / max 에이전트6명이 검토한 자료다. **기존 C1 Blender는 개념 모델이며, 이 자료를 추가해도 작동 검증된 제작 도면이 되지 않는다.** 압축기/터빈 맵·회전수·고온 허용조건·실견적·실물 시험이 없어 원래의50만원/DIY/성능 동시 달성은 미입증이다.

먼저 [통합 보고서 PDF](터보제트_C2_통합검토.pdf) 또는 [Markdown](integration/통합검토_KO.md)을 읽는다. 필요한 구성과 연결은 [시스템 구성 이미지](integration/system_interfaces.png), 판정 상태는 [요구사항 행렬](integration/requirements_matrix.csv)에 있다.

| 폴더 | 담당 | 시작 파일 |
|---|---|---|
| 01_load | 저항·질량·바퀴·가속·주행 입증 | [보고서](01_load/report_KO.md) |
| 02_cycle | 열역학·압축기/터빈 매칭·노즐 | [보고서](02_cycle/report_KO.md), [필요 인터페이스](02_cycle/interfaces.json) |
| 03_rotor | DIY 회전체·축·베어링·윤활·열간 간극 | [보고서](03_rotor/report_KO.md), [가공 RFQ](03_rotor/manufacturing_RFQ_KO.md) |
| 04_combustion_fuel | 연소·연료압력/분사·탱크/전원 | [보고서](04_combustion_fuel/report_KO.md) |
| 05_cost_sourcing | 필수 부품·가격·조달·외주 | [보고서](05_cost_sourcing/report_KO.md), [BOM](05_cost_sourcing/BOM.csv), [미발송 RFQ](05_cost_sourcing/RFQ_DRAFT_KO.md) |
| 06_controls_tests | ECU·계측·오프라인 논리·시험 | [보고서](06_controls_tests/report_KO.md) |
| integration | 독립 검산·치수 감사·통합 상태 | [검증 기록](integration/검증기록_KO.md) |

팀 설정은 [TEAM_ROSTER.json](TEAM_ROSTER.json), 공통 요구는 [TEAM_BRIEF_KO.md](TEAM_BRIEF_KO.md), 지시 범위는 [TASK_ASSIGNMENTS_KO.md](TASK_ASSIGNMENTS_KO.md)에 있다. 각 전문 폴더의 `sources.md`에는 원문 열람 범위와 가정/미확인 사항이 있다.

## 재현

Python3.10+ 표준 라이브러리로 공학 계산·오프라인 검사 전체를 재실행할 수 있다. C2 폴더에서 다음을 실행한다. 계산 결과 파일을 다시 쓰므로 편집한 데이터는 먼저 별도 보관한다. `05_cost_sourcing/build_inputs.py`는 최초 입력 생성기이며 수정한 BOM을 덮어쓰므로 재현에 사용하지 않는다.

```bash
python reproduce_all.py
```

이 명령은 실제 엔진/펌프/ECU를 구동하지 않는다. C1 생성 코드의 치수 감사는 상위 저장소 구조의 `Shared/Blender/generate_concepts.py`가 있을 때 함께 실행하고, 독립 C2 폴더라면 해당 검사만 제외했다고 출력한다. 구성 이미지 재생성만 NumPy·Matplotlib·Noto Sans CJK 폰트가 추가로 필요하다. PDF 재생성에는 Markdown·WeasyPrint가 필요하다.

보고서의 상대경로 명령은 C2 폴더 기준이다. JSON의 원래 작업경로와 해시는 계산 당시의 출처 추적용이며 현재 실행에 그 절대경로를 요구하지 않는다. 단순한 질량/응력/압력/Wh 예시는 부품 선정이나 운전 설정값이 아니다.

ZIP에는 기존 C1 `.blend`와 이미지/PDF, 그리고 치수 감사에 필요한 생성 소스를 같은 저장소 구조로 넣었다. C1 원본과 새 C2 검토를 구별한다. ZIP 최상위 `SHA256SUMS`는 ZIP 안의 파일에 대한 목록이며, 저장소 최상위 목록은 저장소 전체 게시 파일의 목록이다.
