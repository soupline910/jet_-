# 밸브 없는 경로의 관·용접·지지 구조 검토

이 위상에는 리드 밸브가 없다. 폴더 이름을 채우기 위한 밸브를 추가하지 않는다. 원본 U형 경로와 같은 관 치수를 기준으로 **압력 응력·자유 열팽창·지지 구속의 조건부 구조 스크리닝**을 수행한다.

- [상세 보고서](report_KO.md), [사전 선언 입력과 게이트](inputs/structure_model.json), [실행 코드](code/structure_screen.py).
- [실행 결과](results/summary.json), [압력 응력](results/pressure_screen.csv), [열팽창](results/free_expansion.csv), [지지 강성 민감도](results/support_stiffness_sensitivity.csv).
- [입력·코드·자료 해시](results/input_manifest.json), [1차 자료 장부](sources/source_ledger.json).

계산은 완전한 관 단면의 Lamé 해와 1차원 열팽창·지지 스프링 모델이다. U굽힘의 타원화, 용접 노치·잔류응력, 열구배, 좌굴 및 피로수명은 미해결이다. 수치식의 PASS는 열간 제작·운전 승인이 아니다.
