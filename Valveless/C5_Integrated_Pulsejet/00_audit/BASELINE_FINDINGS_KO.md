# 시작점 직접 감사

현재 Git HEAD는 `0a861a5f580cd7b7ad486930a502c59ea69a4c64`이며, 기존 소스 Blender는 `Valveless/01_valveless_concept.blend`이다. 최초 직접 계산 SHA-256은 `a943eb48172d58552750bb36bb66c810b26649694c8840b7b4cbbe5183862b35`이다. 초기 Git 상태는 `?? Turbojet/C5_Integrated_Core/` 한 항목이었다. Turbojet C5도 보호 대상에 포함했다. 저장소와 상위 경로에서 적용할 AGENTS.md가 발견되지 않았다.

기존 전체 파일 3,204개의 내용 해시를 `preexisting_files_sha256.json`에 고정했다. 기존 Turbojet C5의 현재 manifest를 실제 읽기 전용 실행한 결과 1,765개 파일이 일치했다. 이 결과는 이번 펄스제트의 성능 증거가 아니다.

이전 엔진에는 C1~C4의 통합 성능 증거가 없으며, 원본은 `Shared/Blender/generate_concepts.py`로 생성된 표시 개념 형상이다. 원본의 장면 단위는 약0.001m이고 한 모델단위는1mm이다. 별도 Blender 프로세스에서 저장 원본을 읽은 결과와 GLB 대조는 `../06_geometry/baseline/` 및 `../07_verification/baseline_*`에 남긴다. 반절개로 사라진 반쪽을 실제 개구로 사용하지 않는다.

무밸브 원본은 연소관 내경112mm, 흡입 직관39mm, 배기관59mm다. 앞 원추 끝37mm 대 직관39mm, 뒤 원추 끝114mm 대 연소관112mm의 불일치가 있다. 새 후보는 이 접속 내경을 일치시키며 U자 곡관을 실제 연속 형상으로 만든다. 원본 배치에는 음향 주파수·역류·가열 위상 검증이 없다.

기존 성공 주장과 새 모델 연결·수치 검산·냉간 CFD·실험 일치를 각각 구별한다. 실제 자립 연소·순추력·고온 수명·제작 승인 상태는 현재 미확정이다.
