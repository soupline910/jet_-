# 다운로드 묶음 범위

- `C8_Fuel_Injector_Review_Package.zip`: C8의 출처 추출문·코드·입력·기준·모든 원시 결과·실패 이력·검산·보고서·그림·해시를 포함한다. 약163MB 규모다.
- `C8_Fuel_Injector_Light_Review.zip`: 같은 검토 자료에서 큰 시간 이력 gzip만 제외한 빠른 열람본이다. 전체 과도 수지 재적분에는 전체 묶음이 필요하다.
- `C8_Fuel_Injector_Selection_KO.pdf`: 6쪽 한국어 통합 요약이다. 개별 전문 보고서와 원시 데이터는 ZIP/저장소에 있다.

두 ZIP은 `rocket-planer/Valveless/C8_Fuel_Injector` 경로로 풀린다. 기존 C1–C7/ThreeJS 원본 및 Python 가상환경 바이너리는 포함하지 않는다. 기존 형상은 저장소를 유지한 채 기준 해시로 대조한다. C7 물리 모델을 변경하지 않은 이번 연료·분사 방식 선정 계산은 C8에 보관한 물성/입력으로 재현한다. C7 계보 검사는 기존 저장소 파일이 필요하다.

manifest의 각 항목은 원본 파일 바이트의 SHA-256이다. manifest·최종 ZIP·그 ZIP의 receipt는 자기참조 해시를 만들지 않도록 payload 목록에서 제외하고 별도로 기록한다. ZIP 안에 있는 manifest로 포함 파일을 확인하고, 다운로드한 ZIP 자체는 DOWNLOAD_SHA256.txt로 확인한다.
