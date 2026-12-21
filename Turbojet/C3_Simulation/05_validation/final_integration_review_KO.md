# 최종 통합본 독립검토 — 발견사항

검토일:2026-10-21 UTC. 대상은 통합 결과 Markdown, 최상위 README/reproduce.py/DISTRIBUTION_KO.md다. 읽기 전용으로 문서·호출 소스·기존 결과를 대조했으며, 기존333파일 감사·해시 산출물은 변경하지 않았다. 추가 solver 실행은 하지 않았다.

1. **중간: 간편본의 대형 서명 인덱스 생략과 `--all` 마지막 감사의 필수 입력이 충돌한다.** README45행은 서명검증용 대형 인덱스를 생략할 수 있고 재현으로 필요한 파일을 복원한다고 설명한다. 그러나 `reproduce.py:61`이 호출하는 `05_validation/reproduce_validation.py:166–170`은 `03_structure/sources/debian_bookworm_Packages.xz`를 필수로 읽는다. 이 파일은8,790,396 bytes다. `03_structure/scripts/install_solver.py:53–57`은 manifest의 ccx/SPOOLES 두 deb만 확보하며 이 인덱스를 다운로드하지 않는다. 따라서 해당 인덱스를 뺀 간편본에서는 `python reproduce.py --install --all`이 solver 계산 뒤 마지막 감사에서 `FileNotFoundError`로 중단된다. **그 정확한 인덱스를 배포에 포함하거나, 저장된 Release의 SHA256과 맞는 인덱스를 복원하는 단계를 추가해야 한다.** 인덱스가 실제 포함되는 배포본에는 이 문제가 적용되지 않는다.

2. **중간: 원본의 ‘예상 간섭 실패’가 일반 Python 오류와 구분되지 않는다.** `reproduce.py:46–48`은 Blender의 `--python-exit-code1`과 `expected=1`만으로 원본의 예상 실패를 승인한다. `test_fuel_lumen_clearance.py`는 정상 검사 후 두 간섭 check의 실패뿐 아니라 파일 열기·import·객체 접근 등 임의 Python 예외도 동일 종료코드1로 돌려줄 수 있다. launcher는 생성 JSON을 읽지 않으므로 그런 오류 뒤에도 다음 계산을 완료하면 `PASS_NUMERICAL_REPRODUCTION_ONLY`를 출력할 수 있다. **실행 전 해당 JSON을 삭제하고, 새 JSON의 입력 SHA256과 정확한 두 실패 항목을 확인해야 한다.** 예상 false 항목은 `three_lumen_points_clear_of_fuel_and_shroud`, `off_seam_feed_segment_no_shroud_intersections`이며, 나머지6개는 true여야 한다. 수정본도 새 JSON의 `pass=true`와 입력 해시를 확인하는 편이 명시된 재현 의미에 맞다.

검토한 버전의 SHA256:

| 파일 | SHA256 |
|---|---|
| `00_integration/시뮬레이션_결과_KO.md` | `de2cbf64ca3d7e7add4724875530040903393e1703d4f0c8f997f4a85d932ca8` |
| `README.md` | `6b93e49bf0af2d30afc0cced863b7f644bcbf4f98a82f681d65510e17ccff878` |
| `reproduce.py` | `080a14bd28f7e12b07a1af8a1ba16665e707e34d7bf8a86bca800976c22756a7` |
| `DISTRIBUTION_KO.md` | `9bb90188a1407dab3b59943cc7398a0733f6d9d18c0b733e95db9dc229cacb7d` |
