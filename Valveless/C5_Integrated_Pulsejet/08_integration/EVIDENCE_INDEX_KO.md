# 핵심 주장·원문 근거 색인

아래 색인에서 URL/DOI·페이지/그림/구간·적용 조건·한계·원시 가져오기 기록으로 이동할 수 있다. 검색 결과나 초록만 확인한 자료는 원문 전체를 읽은 것으로 표시하지 않았다. Exa가 제공한 원문 텍스트를 보존했으며 PDF 바이너리 자체를 모두 내려받았다고 주장하지 않는다.

| 주장 | 1차 근거와 정확한 구간 | 실제 적용·제한 | 추적 파일 |
|---|---|---|---|
| 무플랜지 관의 저주파 끝 보정 | [Levine/Schwinger1948 DOI10.1103/PhysRev.73.383](https://doi.org/10.1103/PhysRev.73.383), APS초록 마지막 문장; [Atig2004 DOI10.1016/j.crme.2004.02.008](https://doi.org/10.1016/j.crme.2004.02.008),§2 Eq1 pp300–301 | 선형 저주파 개별 원형 관. 실제 큰 진폭/평균류/가까운 두 개구 상호 방사 검증 아님 | [A표/원문범위](../02_system/sources.md) |
| Rayleigh 상관만으로 반응 화염 안정 판정 불가 | [Nicoud/Poinsot2005 DOI10.1016/j.combustflame.2005.02.013](https://doi.org/10.1016/j.combustflame.2005.02.013),초록·§1–2 | 엔트로피와 표면 flux/손실 구별. β는 선형식에서 직접 유도·검산 | [A표](../02_system/sources.md), [D표](../05_combustion_thermal/sources/SOURCES_KO.md) |
| U형 무밸브 개구의 분출/재흡입 | [US3462955A](https://patents.google.com/patent/US3462955A/en) 유로12–19; [NALPD-PR1222](http://nal-ir.nal.res.in/10656/1/PD-PR-1222.pdf),Fig4–7 | 특허는 성능 맵 아님. NAL은 다른 직사각형 수소 엔진의 정성 shadowgraph; 정량 질량 유량 검증 아님 | [B표](../03_gas_exchange/sources.md), [구조화 장부](../03_gas_exchange/evidence_ledger.json) |
| 밸브 개폐는 압력과 즉시 동기화되지 않음 | [NASA/TM2008-215432](https://ntrs.nasa.gov/citations/20080045534),Fig6/9,Appendix; DOI10.2514/6.2008-5046 | Fig6리드 위치는 보정되지 않음,Fig9는 배기 PIV. Fig7순간 흡입 유량은 역류를 금지한 계산 | [B표](../03_gas_exchange/sources.md), [F감사](../07_verification/SOURCE_AUDIT_KO.md) |
| 리드 재료의 냉간 참고 물성/두께 | [Alleima7C27Mo2 제조사](https://www.alleima.com/en/technical-center/material-datasheets/strip-steel/alleima-7c27mo2-compressor-valve-steel/),p3두께,p5ρ/k/cp,p6E/α |20°C E와 표준 두께 참고; 로트/고온 피로 허용값으로 전이하지 않음 | [C구조화표](../04_valve_structure/sources/source_ledger.json) |
| 접촉판/위치·가공이 리드 충격 피로에 영향 | [PurdueICEC2018 paper1431](https://docs.lib.purdue.edu/icec/2607),pp4–6§3.1/Fig2–3 |305Hz냉간 compressor Flap-X.50Mrunout을 본 고온 리드 수명으로 전이하지 않음 | [C표](../04_valve_structure/sources/source_ledger.json), [F감사](../07_verification/SOURCE_AUDIT_KO.md) |
| 관체의 재료 참고값과 열팽창 | [OutokumpuCore자료](https://www.outokumpu.com/en/products/product-ranges/-/media/files/products/core/outokumpu-core-range-datasheet.pdf),Table7; [물성집](https://www.outokumpu.com/-/media/from-sharepoint/documents/product/outokumpu-steel-grades-properties-global-standards.pdf),Table13 EN1.4307 |304L표값. 구매 관재/용접부의 고온 허용값·피로 자료 아님 | [C표](../04_valve_structure/sources/source_ledger.json) |
| 연료·위상·기하 축소의 성능 전이는 조건부 | Ordon2006, McCalley2006 원문/해당 그림·Rajashekar2012PD-PR1222 | 같은 연료·기하·측정 정의가 아님. McCalley는 공기 유량·추력/TSFC 미측정이라고 명시 | [D10개 근거표](../05_combustion_thermal/sources/SOURCES_KO.md), [F원문 감사](../07_verification/SOURCE_AUDIT_KO.md) |

NASA HECC/CC3 압축기 성능 자료나 이전 Turbojet C5 결과를 펄스제트의 검증으로 사용하지 않았다. 다른 엔진의 냉간 벤치마크·리드 실험·특허·출처의 수치 검증을 현재 형상의 실물 검증으로 대체하지 않는다. 각 공급자/논문의 측정 조건을 보존하며 미확보 수치를 맞춤 계수로 사용하지 않았다.
