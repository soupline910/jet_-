# 통합 문헌 근거 색인

| 핵심 주장 | 1차 출처 | 위치 | 적용/한계 |
| --- | --- | --- | --- |
| HECC 공개 실험·배치 | [GT2023-103128](https://ntrs.nasa.gov/citations/20230008978), DOI [10.1115/GT2023-103128](https://doi.org/10.1115/GT2023-103128) | 설계 파라미터 표, Metal/Plastic Inlet Performance 절 | 임펠러 PR5.1과 stage4.55의 경계 구별; C5 보정 성능맵 아님 |
| HECC 형상·제조 | [NASA/CR-2014-218114/REV1](https://ntrs.nasa.gov/citations/20180001471) | Table2 p41; §4.4 p45; §6.1 pp63–64; AppendixC pp213–283 | hot/no-fillet 설계 좌표와 5축 제조 과정. 본 후보는 새 조건부 loft |
| HECC 데이터 규약 | [NASA/TM-20240003692/REV1](https://ntrs.nasa.gov/citations/20250000831) | §4.1 p6; §§4.5–4.6 p9; Table3 p10; §6.1 pp11–12 | 실험은 As-Manufactured. 공개 Design-Intent/실물/열변형 좌표를 혼용하지 않음 |
| CC3 해석/실험 비교 | [NASA/TM-2013-216566](https://ntrs.nasa.gov/citations/20140009583) | Table1; Figs3,8–14; Conclusion | 난류모델별 효율 약7%p 차이, 벽 역류·박리 영향. C5 서지/효율을 확정하지 않음 |
| 수치 검증 | [NASA verification assessment](https://www.grc.nasa.gov/www/wind/valid/tutorial/verassess.html) | Consistency/iterative/spatial/temporal convergence 항목 | 잔차·격자오차·실험 일치의 구별 |
| 공간 수렴 | [NASA spatial convergence](https://www.grc.nasa.gov/www/wind/valid/tutorial/spatconv.html) | Observed Order/Asymptotic Range/GCI | 수렴하지 않은 C5 3격자에 GCI를 적용하지 않음 |
| 라이너 공기홀 Cd | [NACA TN-3663](https://ntrs.nasa.gov/citations/19930084890) | pp1–2,6–7,12–14 Appendix | 평행유동·차압·t/D 적용성. Cd=.65는 설계 가정; 작은 냉각홀은 실험 범위 밖 |
| 실험 연소기 | [NASA TM X-2857](https://ntrs.nasa.gov/citations/19730020186) | pp1–2,5–7; Figs3,6; Summary of Results | 디퓨저 포함 압손, 실제 스월러/분사기/온도패턴 시험; C5로 수치 이전하지 않음 |
| 금속온도 열수지 | [NASA TM X-2711](https://ntrs.nasa.gov/citations/19730007232) | pp1–2,6–8 eqs1–2 | 가스와 벽 온도 구별. C5 열 시나리오 계수는 미교정 |
| 분사기 정격 | [Danfoss Oil Nozzles OD](https://assets.danfoss.com/documents/567602/AI106986454275en-010401.pdf) | AI106986454275en-010401 pp1–2 | 정격7bar/3.4cSt/820kgm⁻³, 유량만 비교. C5 실제 분무 성능 미검증 |

전체 열람 본문·실패·정확한 위치와 조건은 `03_compressor/sources/`, `04_diffuser/sources.md`, `05_combustor/sources/`, `07_verification/SOURCE_AUDIT_KO.md`를 따른다. 추출 텍스트는 원본 PDF/그래프/바이너리 성능맵과 다르며, 원문 페이지 이미지에서 수치를 디지털화한 자료라고 주장하지 않는다.
