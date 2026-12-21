# Valveless C5 통합 펄스제트 검토

무밸브식의 **최소 변경 후보와 음향 길이 변경 후보**, 실제 수치 해석, 독립 검토를 로컬 자료로 구성했다. 이 자료의 상태는 **조건부 연구 후보**다. 평균 추력·자립 연소·10분 운전·고온 수명·제작 확정은 입증하지 않았다. 실패/근거 부족은 보고서에 유지했다.

## 먼저 열기

- [한국어 통합 보고서PDF](DESIGN_REVIEW_KO.pdf) / [HTML](DESIGN_REVIEW_KO.html) / [Markdown](DESIGN_REVIEW_KO.md)
- [3D 뷰어](06_geometry/viewer/dist/index.html): 원본·최소 변경·음향 길이,전체 금속/절개/가스 영역,GLB저장
- [대표 전체Blender](06_geometry/candidate/acoustic_layout/acoustic_layout_open_physical_full360.blend) / [표시절개Blender](06_geometry/candidate/acoustic_layout/acoustic_layout_open_presentation_cutaway.blend)
- [치수/단면PNG](06_geometry/images/dimensions_and_sections.png) / [실제메시단면](06_geometry/images/actual_mesh_sections.png) / [분해도](06_geometry/images/acoustic_layout_open_exploded_display.png)

![후보치수와단면](06_geometry/images/dimensions_and_sections.png)

## 읽는순서

1. [직접감사](00_audit/BASELINE_FINDINGS_KO.md), [요구·가정·미정](01_requirements/REQUIREMENTS_KO.md)
2. [공통입력](shared/parameters.json), [단위/정의](shared/SCHEMA_KO.md), [공통측정면집계](shared/interface_results.csv)
3. [연결음향](02_system/report_KO.md), [기체교환/CFD](03_gas_exchange/README_KO.md), [밸브/구조](04_valve_structure/report_KO.md), [연료/열](05_combustion_thermal/report_KO.md)
4. [모델생성/검사](06_geometry/README_KO.md), [독립검토](07_verification/report_KO.md)
5. [대안](08_integration/ALTERNATIVES_KO.md), [미해결/다음측정](08_integration/UNRESOLVED_AND_TESTS_KO.md), [원문근거](08_integration/EVIDENCE_INDEX_KO.md)

과거30kg·15m/s·600초·50만원은현재합격요구로재확정하지않았다.공통냉간외란100Pa와강제열10W는운전압력/화학출력이아니다.단방향리드응답과압력파모델의유량불일치를숨기지않았고,CFD의전체에너지잔차와음향규모잔차를구별한다.

```bash
cd /workspace/rocket-planer/Valveless/C5_Integrated_Pulsejet
python reproduce.py --mode check
python reproduce.py --mode numerics --out /tmp/valveless-p5-fresh
python -m http.server 8768 --bind 127.0.0.1 --directory 06_geometry/viewer/dist
#브라우저: http://127.0.0.1:8768/index.html
```

형상/CFD재현은해당README의실제명령을사용한다.뷰어는최초로컬HTML을연뒤외부연결없이동작한다.관리형브라우저의file://제한시위로컬서버를사용한다.

리비전`P5-R1` / 입력SHA-256`abb802ff587a17f38d548d365171625064bcc04f59b475b85d60a0306cccaafa`. [팀/소유권](08_integration/TEAM_KO.md), [버전](08_integration/version.json), [보존검사](00_audit/final_preservation_audit.json), [SHA256SUMS](SHA256SUMS). 기존C1~C4/Turbojet와다른작업자의파일을보존하며Gitcommit/push를하지않았다.
