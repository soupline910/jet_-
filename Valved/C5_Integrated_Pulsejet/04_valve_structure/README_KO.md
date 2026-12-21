# 리드 밸브·카세트 구조 검토

원본 `Valved/02_valved_concept.blend`의 120×120 mm 카세트는 상징 형상이었다. 이 검토는 **실제 포트가 있는 6개 리드 카세트의 조건부 후보**를 정의하고, 캔틸레버 이론·단일 모드 운동방정식·일방향 압력 응답을 검증한다. 제작 승인, 열간 피로수명, 자려 작동·추력 결과가 아니다.

- [상세 보고서](report_KO.md): 개구·커튼 면적, 대안, 운동·접촉·부호 보존식, 제조 가능성과 판정.
- [사전 선언 입력과 게이트](inputs/valve_model.json), [실행 코드](code/reed_model.py).
- [일방향 입력·양방향 미해결 항의 API 계약](COUPLING_API_KO.md), [관·접합 구조 결과](results/structure/summary.json).
- [실행 결과](results/summary.json), [입력·코드·자료 해시](results/input_manifest.json), [대안 비교](results/case_comparison.csv).
- [원문 자료 장부](sources/source_ledger.json). 공급사 자료는 해당 재료의 참고 자료이며 구매 로트 인증서가 아니다.

실제 실행 명령은 상세 보고서에 기록한다. `results/*cycles.csv`는 별도로 강제한 수치 벤치마크의 주기별 장부이다. A의 수동 음향망 압력을 사용한 경우 `network_oneway_*`는 피드백 없는 진단이며, A의 유동 결과를 C의 리드 유동으로 대체하지 않는다. 압력·유량·엔탈피의 부호는 모두 파일 헤더에 명시한다.
