# C5 독립 검증

**작동 코어/제작·운전 승인: INSUFFICIENT.** 저장입력 산술은 PASS, 사전 기준 국소근 좌표 일치는 FAIL(13/27), 새 CFD 수치 채택은 FAIL(9건), C→D 선회/정압 연결은 INSUFFICIENT다. 최종 CAD 통과는 저장 형상·단위·포트·냉간 접촉 검사의 범위다.

- [독립 보고서](report_KO.md)와 [기계 판독 게이트](gate_results.json)
- [사전 수용기준](ACCEPTANCE_KO.md), [원문 감사](SOURCE_AUDIT_KO.md)
- [독립 코드·명령 재현](REPRODUCE_KO.md), [입출력 해시](verification_manifest.json)
- [성분 재생](component_replay.json), [통합 수식/근 재생](system_replay.json), [C→D 운동량 누락](momentum_transfer_audit.json)
- [원시 CFD 재생](cfd_replay.json), [경계/프로파일 대응](cfd_contract_audit.json), [저장 형상/GLB](geometry_snapshot_summary.json)
- [수정 전 실제 형상 실패 증거](failed_geometry/)

F는 주 설계/계산 코드를 작성·수정하지 않았다. 같은 가정의 독립 수식과 원시 데이터 재생은 물리모델 충분성이나 실물 validation을 대신하지 않는다. 모든 검사를 통과했다고 주장하지 않는다.
