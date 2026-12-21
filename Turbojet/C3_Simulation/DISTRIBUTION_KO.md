# 배포 범위

저장소의 `Turbojet/C3_Simulation`에는 설치 캐시와 중복 독립 재실행 작업폴더를 제외한 전체 검토 자료·원시 solver 결과를 저장했다. GitHub의 이 폴더가 전체 결과의 배포 기준이다.

대화의 간편 다운로드 ZIP은 재현 코드·고정 설치 정보·모든 입력 deck·요약/검증·그림·수정 Blender·CFD 최종 fields를 포함한다. 다음과 같은 큰 중간파일은 간편 ZIP에서 생략한다.

- FEA 각 case의 `mesh.json`, `nodal_results.csv`, `model.frd`, `model.dat`. 대표 소형 case의 원시 출력은 남길 수 있다. 모든 입력 `.inp`, 파라미터·실행/결과 JSON과 로그는 포함한다.
- OpenFOAM의 초기 입력0·최종2500을 제외한 중간 저장 반복. 안정성 비교 원시 fields는 전체 저장소에 있으며 간편본에는 비교 수치를 보존한다.
- 설치 바이너리, deb/wheel·venv, 중복 replay 폴더와 재생성 가능한 SVG.

전체 원시 결과는 저장소에서 받거나 `python reproduce.py --install --all`로 다시 생성한다. 간편 ZIP은 전체 원시결과 ZIP이라고 표시하지 않는다. 별도의 인덱스에는 포함 파일과 생략 파일을 기록한다. SHA256SUMS는 각 배포본의 실제 포함 파일만 대상으로 생성한다.

개별 담당의 session artifact 해시와 reviewed-files 표는 원래 작업 때 확보·열람한 파일의 증거다. 캐시·중간파일을 생략한 간편본의 파일 목록으로 해석하지 않는다. 파일 바이트와 코드에 대한 최상위 배포 해시를 기준으로 무결성을 확인한다.
