# C9 공급 한계 계산 재현

[모형·실행 전 계획](MODEL_AND_PRE_RUN_KO.md), [입력](inputs.json), [수치 기준](gates.json), [원자료 스키마](output_schema.json)를 먼저 읽는다. [식별성과 측정 계획](IDENTIFIABILITY_AND_MEASUREMENT_KO.md)은 왜 공급 가능량이 엔진 요구량과 같지 않은지 설명한다.

총괄 직렬 실행기를 통해 실행한다. 다른 모듈의 주 계산과 동시에 실행하지 않는다. 별도 설치는 필요 없으며 기존 `/workspace/.venvs/rocket-c8/bin/python`의 CoolProp/NumPy/SciPy를 사용한다.

```
/workspace/.venvs/rocket-c8/bin/python Valveless/C9_Component_Selection/03_supply_limits/run_supply_limits.py --mode pilot --out Valveless/C9_Component_Selection/03_supply_limits/results/pilot_r0
/workspace/.venvs/rocket-c8/bin/python Valveless/C9_Component_Selection/03_supply_limits/run_supply_limits.py --mode campaign --out Valveless/C9_Component_Selection/03_supply_limits/results/campaign_r0
```

위 상대 경로 명령의 작업 폴더는 `/workspace/rocket-planer`다. 출력 폴더는 미리 존재하면 실패한다. 기존 결과를 덮어쓰지 않고 새 실행 ID를 사용한다. 파일럿은6조건·4초 간격·최대150스텝이다. 캠페인은864조건·4/2/1초 적분, 물성 간격0.1/0.05 K 비교,720개600초 공급 경계의 유량 이분법과 강화 재계산을 포함한다. 압력 경계 아래 첫 샘플을 보존한 뒤 해당 조건의 요구량 이력을 중단한다. 이미 공급 불가능한 요구를600초에 도달한 실제 공급으로 부르지 않는다.

`checks.json`의 작성자 수치 판정과 실제 기기의 공급 성적, 독립 담당의 판정은 서로 구별한다. 숫자 PASS는 가정 모형 수지/수렴 검사다. 실제 용기 UA·성분·조압기 곡선·팁 후압·엔진 연료 요구량은 여전히 실측/공급자 자료가 필요하다. 실행 시간·메모리와 프로세스 종료는 총괄의07 실행 영수증을 따른다.

출처는02 공급기기 자료의 H13(소매상 체적/빈 중량), H03/H04(GOK 정확 제품/매뉴얼)과 C8의 HEOS 원문/RegO 공급 설명 및300 K 프로판 LHV다. 입력 파일에 실제 읽은 자료 경로와 SHA256을 남긴다. 새 외부 자료를 조회한 것으로 표시하지 않는다.
