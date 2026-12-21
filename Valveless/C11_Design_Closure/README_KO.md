# Valveless C11 — 설계 확정 가능성·조건부 공급능력 검토

**전체 제작 확정에는 도달하지 못했다.** 외부 실험 문헌 4개와 추가 계산을 검토했지만 C7의 실제 요구 유량·분사구 후압·접속 금속/씰 온도는 확보되지 않았다. C11은 이 값을 임의로 채우는 대신, 계산으로 확인한 공급능력과 실제값이 정해지지 않는 이유를 원시 자료와 함께 남긴다.

1. [총괄 보고서](REPORT_KO.md): 결론·추가 계산·형상 전이 한계·확정 조건.
2. [결정 대장](00_basis/decision_register.json): 설계 선택, 조건부 후보, 미정 실재값을 구별.
3. [외부 문헌](01_external_evidence/REPORT_KO.md): URL/절/페이지, 추출문·원응답, C7 치수 비교.
4. [계량부 계산](02_nozzle_envelope/REPORT_KO.md): Cantera 3.2.0의 온도 의존 NASA7 물성, 20 sonic 상태와 480 조건; 공기에서 이전한 CdA 한계.
5. [식별 가능성](03_identifiability/REPORT_KO.md): 같은 수동 음향 형상에 여러 진폭이 가능한 이유, 열경계에 따른 조건부 차이.
6. [독립 검토](06_independent/REPORT_KO.md): 별도 NASA7 구현, R0 오류와 R1 수정, 재현과 한계.
7. [재현 명령](07_release/REPRODUCE_KO.md)·[현재 상태](07_release/RELEASE_STATUS.json).

`C11`은 기존 엔진의 새 제작 승인 리비전이 아니다. C7 CAD/Blender·도면, C8/C9/C10 원본과 ThreeJS를 변경하지 않았다. 명목 기계 기준은 C7-VL-MC-S15-R1 그대로다. 모델의 수치 PASS, 다른 엔진의 실험, C7 실물 검증은 별도 상태다.
