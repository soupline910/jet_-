# GitHub 원시 자료 묶음

기존 C5 계산·모델은 바이트를 바꾸지 않았다. 원시 NPZ, 시간별 CFD 필드와 실행 로그는 일반 GitHub 파일 크기 제한 때문에32MiB 이하의 gzip 분할 묶음으로 게시한다. 모델·도면·보고서·코드·주요 CSV/JSON은 원래 경로에 있다. 원시 자료를 버리거나 실패 기록을 제외한 것이 아니다. 용량과 포함 파일은 `index.json`, 엔진별 `manifest.json`을 참조한다.

저장소 전체를 받은 뒤 Python3.12에서 실행한다. 추가 압축 라이브러리나 Git LFS는 필요 없다.

```bash
python Shared/ReviewData/restore_raw.py --restore
python Turbojet/C5_Integrated_Core/08_integration/finalize_manifest.py --verify
python Valveless/C5_Integrated_Pulsejet/08_integration/finalize_manifest.py --verify
python Valved/C5_Integrated_Pulsejet/08_integration/finalize_manifest.py --verify
```

`--engine Valveless`로 한 엔진만 복원할 수 있다. `--dest /tmp/fresh-results`로 별도 폴더에서 검사할 수도 있다. 기존 파일이 원래 해시와 다르면 덮어쓰지 않고 중단한다. 파일 경로·분할 파일 해시·압축 해제된 내용 해시를 모두 검사한다. 공간은 원시 자료 약5.86GB(십진)와 저장소 압축 파일 약2.70GB만큼 필요하다.

원래 보고서의 “로컬 전용/미커밋” 기록은 당시 감사 상태다. 이후 사용자의 GitHub 게시 지시에 따라 이 묶음을 추가했다. 원래 계산의 입력·코드·결과와 과학적 실패/근거 부족 판정은 변경하지 않았다. 새 통합 뷰어의 화면 검사는 엔진 성능 검증이 아니다.

게시 경로의 누락 여부는 `python Shared/ReviewData/check_publication.py`로 검사한다. 각 C5 원본 파일이 직접 Git에 포함되었거나 해시가 일치하는 원시 묶음에 포함되었는지 확인하고, 압축 분할 파일 자체의 해시도 검사한다. 실제 별도 폴더 복원과 전체 C5 해시 검사는 `verification.json`에 기록했다.

[게시 내역과 실제 검사 범위](PUBLICATION_KO.md) · [원시 복원 결과](verification.json) · [게시 누락 검사](publication_coverage.json).

[GitHub 커밋·원격 파일 재확인](github_readback.json)에는 실제 게시한 본문 커밋과 원격에서 읽은 파일의 Git 해시가 있다.
