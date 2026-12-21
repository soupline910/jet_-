# C5 Integrated Core — 로컬 검토 묶음

**C5-R1.3 · 조건부 통합 설계/계산 자료. 작동 엔진의 제작 확정 도면이 아닙니다.**

압축기–디퓨저/복귀–연소실을 연결해 두 후보를 구성했습니다. 최소안은 길이650/외경180/임펠러140mm, 확대 후보는 길이650/외경254/임펠러160mm입니다. 확대한 외형은 실제 방사 디퓨저와 복귀 굽힘 공간을 위한 선택이며 효율 향상이 입증된 것은 아닙니다. 명목 계산은 축동력이 부족하고, S3→S4 선회/정압 회복은 미입증이며 냉간 CFD9건은 모두 수치 실패했습니다. 독립 근 좌표의 엄격 일치도13/27개에서 실패했습니다. 전체 보고서에서 통과/실패/근거 부족을 나눠 확인할 수 있습니다.

## 읽기 순서

1. [통합 설계·검토 보고서](DESIGN_REVIEW_KO.md) — 결과, 수지, 대안, 한계. [HTML](DESIGN_REVIEW_KO.html)/[PDF](DESIGN_REVIEW_KO.pdf)도 같은 내용입니다.
2. [모델·치수도·로컬 뷰어](06_geometry/README_KO.md) — full360 / 표시 절개 / 유체 모델을 분리합니다.
3. [요구·가정·미정 입력](01_requirements/REQUIREMENTS_KO.md), [공통 인터페이스](shared/INTERFACES_KO.md), [공통 입력](shared/parameters.json).
4. [A 시스템](02_system/report_KO.md), [B 압축기](03_compressor/report_KO.md), [C 디퓨저/CFD](04_diffuser/report_KO.md), [D 연소기](05_combustor/report_KO.md).
5. [독립 검증](07_verification/README_KO.md), [게이트 장부](08_integration/gate_results.json), [문헌 색인](08_integration/EVIDENCE_INDEX_KO.md).
6. [재현 명령](REPRODUCE_KO.md), [미해결·다음 측정](08_integration/UNRESOLVED_AND_TESTS_KO.md), [버전](08_integration/version.json), [파일 해시](SHA256SUMS).

## Blender 빠른 경로

[로컬 3D 뷰어](06_geometry/viewer/dist/index.html)에서 두 후보와 기존 기준을 전환하고 GLB를 저장할 수 있습니다. [치수 단면도](06_geometry/images/dimensions_and_sections.png), [공동·간극 확대](06_geometry/images/backface_cavity_sections.png), [분해도](06_geometry/images/performance_candidate_exploded.png), [공기 분배도](06_geometry/images/air_distribution.png)도 바로 열 수 있습니다.

| 구분 | 최소 변경안 | 외형 확대 후보 |
|---|---|---|
| full360 물리 형상 | [minimal full360](06_geometry/candidate/minimal_change/minimal_change_physical_full360.blend) | [performance full360](06_geometry/candidate/performance_candidate/performance_candidate_physical_full360.blend) |
| 표시용 절개 | [minimal cutaway](06_geometry/candidate/minimal_change/minimal_change_presentation_cutaway.blend) | [performance cutaway](06_geometry/candidate/performance_candidate/performance_candidate_presentation_cutaway.blend) |
| 유체영역 | [minimal fluid](06_geometry/candidate/minimal_change/minimal_change_fluid_full_annulus.blend) | [performance fluid](06_geometry/candidate/performance_candidate/performance_candidate_fluid_full_annulus.blend) |

물리 형상은 전체360°의 비절개 고체입니다. 누락된 실제 터빈/씰/분사기는 조건부 경계로 표시하며 완성 엔진을 뜻하지 않습니다. 유체의 수학적 입출구/씰 인터페이스 cap과 표시 절개는 다릅니다. 자세한 포트 및 제외 부품은 E/F 감사를 확인하십시오.

원본 기준 SHA-256 `bdf6aa250309b77f3f68e3e2fbf6dc84f057f31976bced4c83e860defb4cb900` · 현재 공통 입력 SHA-256 `4efaf0a9392704611e7d11cc54700beeff8bbe1e4c341bf5e0fe0059f56ce2da`. C1–C4 원본은 보존합니다. 이 작업에서는 GitHub push/게시를 하지 않습니다. 팀의 실제 생성 설정과 파일 소유권은 [TEAM_KO.md](TEAM_KO.md)에 기록했습니다.
