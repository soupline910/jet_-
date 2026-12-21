# 배포 위치에서의 최종 재현

2026-10-21 KST. `python reproduce.py --all`을 실제 `Turbojet/C3_Simulation` 위치에서 실행해 exit0과 `PASS_NUMERICAL_REPRODUCTION_ONLY`를 확인했다. 설치 캐시는 이미 해시 검증한 같은 실행파일을 임시 로컬 링크로 연결했고, 게시 전에 링크를 제거했다. 전체 solver 결과와 설치 정보는 별도로 보존했다.

- 원본의 알려진 연료 내강 차폐: 기대 exit1을 관측하고 새 JSON의 입력 SHA·정확한 실패2항목·나머지 통과를 확인.
- 국부 수정 파생본: 기대 exit0과8/8 검사 통과, 입력 SHA 확인.
- 실제 OpenFOAM6케이스, 후처리·그림 재생성 완료.
- 실제 CalculiX16케이스,79개 수치 검사·그림 재생성 완료.
- 실제 SciPy 차량 계산·30개 수치 검사 재실행 완료.
- 누락된 Debian Packages 인덱스를 공식 고정 by-hash URL에서 실제 재다운로드하고 서명 Release의 SHA256과 일치함을 확인.
- 독립 output audit 재실행 완료. 물리 요구 판정은 UNPROVEN 유지.

명령·종료코드·시간·입력 해시는 [launcher_reproduction.json](launcher_reproduction.json), 요약 출력은 [deployment_reproduction.log](deployment_reproduction.log)에 있다. 개별 실행 로그는 `launcher_logs/`에 있다. 추가 대표 케이스의 독립 파싱/재실행은 `smoke_reproduction.json`에 있다.

최종 통합 검토에서 찾은 재현 결함2건도 수정했다. `reproduce.py`가 생략 인덱스를 복원하고, 예상 실패를 exit코드만으로 승인하지 않는다. 이전 JSON을 삭제하고 새 JSON의 모델 해시·검사 scope·정확한 두 간섭 실패를 확인해 일반 Python 오류나 과거 결과를 통과로 오인하지 않게 했다.

이 기록의 PASS는 소프트웨어 수치 재현이다. 전체 터보제트의 연소·자립 회전·허용rpm·10분 내구·주행/예산을 입증하지 않는다. 국부 통과부의 기밀/접합도 시험하지 않았다.
