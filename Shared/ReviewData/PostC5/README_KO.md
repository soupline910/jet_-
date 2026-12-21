# C6 계산 케이스 보관본

밸브식과 무밸브의 C6 `cases/` 전체와 크기 제한을 넘는 공통 solver 로그 네 개를 32 MiB 이하 분할 gzip으로 보관한다. 새 형상이나 해석을 추가한 자료가 아니다. 분할본의 SHA-256, 연결한 gzip의 SHA-256, 원래 경로별 크기와 해시는 각 엔진의 `manifest.json`에 있다.

| 유형 | 파일 수 | 풀린 바이트 | 분할 파일 수 |
| --- | ---: | ---: | ---: |
| [Valved](Valved/manifest.json) | 14,454 | 530,610,864 | 7 |
| [Valveless](Valveless/manifest.json) | 31,479 | 781,778,953 | 10 |
| [공통 solver 로그](CampaignLogs/manifest.json) | 4 | 450,699,061 | 3 |

Python 3.11 이상으로 저장소 루트에서 실행한다. 파일을 풀지 않고 검사하려면 `--check`를 쓴다. `--restore`는 원래 경로에 복원하며 기존 파일의 해시가 다르면 중단한다. 한 엔진만 받았다면 `--engine Valved` 또는 `--engine Valveless`를 사용한다. 압축 연결 임시 공간은 최대 약 307 MB, 세 세트의 복원 공간은 합계 약 1.77 GB가 필요하다.

```bash
python Shared/ReviewData/PostC5/restore_cases.py --check
python Shared/ReviewData/PostC5/restore_cases.py --restore
python Shared/ReviewData/PostC5/restore_cases.py --restore --engine Valved --dest ./restored-c6
```

터보제트 C6 케이스와 공통 상태표, 검산, 보고서는 각 원래 폴더에 있다. 원시 결과를 복원한 뒤 [C6 재현 및 재개 문서](../../C6_Verification/REPRODUCE_AND_RESUME_KO.md)의 도구 버전과 명령을 사용한다. C5 원시 자료는 [기존 복원 안내](../README_KO.md)를 따른다.
