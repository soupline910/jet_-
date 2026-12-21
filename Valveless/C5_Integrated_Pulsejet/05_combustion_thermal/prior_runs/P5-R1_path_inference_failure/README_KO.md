# 분리 출력 경로 재현 실패 보존

출력 디렉터리 부모에 acoustic_network.py가 있다고 가정했던 코드37fd5d…에서 외부 출력 폴더를 주면 FileNotFoundError가 발생했다. 이 로그는 D가 로컬에서 같은 원인을 재현한 기록이다. 현재 코드는 선택 인자 --acoustic-code FILE로 원본 코드 위치를 지정하고 actual path/hash를 기록한다. SHA 검사는 유지한다. 현재 results/portability_check.json 및 portability_logs에 기본 경로/외부 경로 성공과 의도한 코드 해시 불일치의 거부를 보존했다.
