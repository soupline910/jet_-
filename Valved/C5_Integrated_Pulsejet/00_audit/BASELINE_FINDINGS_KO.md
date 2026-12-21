# 시작점 직접 감사

현재 Git HEAD는 `0a861a5f580cd7b7ad486930a502c59ea69a4c64`이며, 기존 소스 Blender는 `Valved/02_valved_concept.blend`이다. 최초 직접 계산 SHA-256은 `4432267a2f921f6d9c3e9a6f1222cbae0de0d5cc9be7ae0e76f4e7b5691ddede`이다. 초기 Git 상태는 `?? Turbojet/C5_Integrated_Core/` 한 항목이었다. Turbojet C5도 보호 대상에 포함했다. 저장소와 상위 경로에서 적용할 AGENTS.md가 발견되지 않았다.

기존 전체 파일 3,204개의 내용 해시를 `preexisting_files_sha256.json`에 고정했다. 기존 Turbojet C5의 현재 manifest를 실제 읽기 전용 실행한 결과 1,765개 파일이 일치했다. 이 결과는 이번 펄스제트의 성능 증거가 아니다.

이전 엔진에는 C1~C4의 통합 성능 증거가 없으며, 원본은 `Shared/Blender/generate_concepts.py`로 생성된 표시 개념 형상이다. 원본의 장면 단위는 약0.001m이고 한 모델단위는1mm이다. 별도 Blender 프로세스에서 저장 원본을 읽은 결과와 GLB 대조는 `../06_geometry/baseline/` 및 `../07_verification/baseline_*`에 남긴다. 반절개로 사라진 반쪽을 실제 개구로 사용하지 않는다.

밸브 원본의 흡입부 축z180mm와 연소관 축z185mm는5mm 다르다. x75~110mm 사각 카세트는 설명용 프레임으로 실제 리드/좌석/유효 개구를 정의하지 않는다. 뒤 원추 내경57mm 대 배기관59mm도 불일치한다. 새 후보는 공통z185mm, 실제6개 개구와 리드/정지점을 사용하며, 냉간 계산의 고정 개방 대체 덕트와 실제 밸브 CAD를 구별한다.

기존 성공 주장과 새 모델 연결·수치 검산·냉간 CFD·실험 일치를 각각 구별한다. 실제 자립 연소·순추력·고온 수명·제작 승인 상태는 현재 미확정이다.
