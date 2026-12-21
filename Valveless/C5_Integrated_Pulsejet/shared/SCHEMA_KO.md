# 단일 공통 입력

리비전 `P5-R1`, 엔진 `valveless`, 현재 SHA-256 `abb802ff587a17f38d548d365171625064bcc04f59b475b85d60a0306cccaafa`. 총괄만 이 파일을 수정한다. 변경 시 모든 의존 산출물을 다시 생성하고 해시를 갱신해야 한다. `parameters.sha256`은 입력 파일 자체의 다이제스트다.

- `geometry.variants`: `minimum_change`, `acoustic_layout`의 SI 물리 치수. 뒤 후보 이름은 성능 우월성을 뜻하지 않는다.
- `candidates.*.network`: 체적과 관성/압력파를 계산하는1D 분할. `baseline_proxy`는 원본의 누락된 형상을 가정으로 메운 대체 모델이다.
- `system`: 기준 대기, 선형 비정상 분포정수 모델, 손실/방사/온도/위상 민감도와 사전 게이트.
- `cold_cfd`: 선택 후보를 단순화한 냉간 해석 형상·경계·물성·격자/시간 조건. `equivalent_network`는 같은 경계/형상으로1D와 비교할 때만 사용한다.
- `valve`: 리드의 재료 참고값·모달 변수·개구/좌석 위치·접촉·민감도. 무밸브에서는 없음.
- `combustion_thermal`: 화학 출력·지연·증발·벽 열전달 진단 시나리오. 실제 연료·분무기가 확인된 값은 아니다.
- `interface`: 부호, 평균, 실제 외향 법선과 냉간 연료 서비스 포트 캡을 정의한다.

값 분류는 측정/문헌/계산/설계 선택/미정이다. `null`은 미정이다. 기본 형상·초기 외란·비보정 손실은 설계 선택이며, 결과는 별도 입력 해시를 가진 계산값이다. 재료 문헌은 구매 로트/고온 허용 응력의 측정을 대신하지 않는다.

X는 조립 축, Y는 횡방향, Z는 위쪽이다. 새 CAD는m단위다. 원본은mm단위를m로 변환한다. GLB는 표준glTF Y-up 변환을 별도 검사한다. 무밸브의 두 입구 외향 법선은 둘 다+X이므로 곡관을 직선화한 CFD의 운동량으로 실제 추력을 구할 수 없다. 체적유량Q[m³/s]는 질량유량[kg/s]과 같지 않으며, 선형 음향 질량/에너지와 반응 총질량/총에너지를 구별한다.

의도적인 형상 편집 재생성 검사는 CAD 생성 가능성을 확인한다. `geometry.variants`, `candidates.*.network`, `cold_cfd`는 역할이 다른 명시적 표현이므로, 새 설계 리비전에서는 총괄이 길이·면적·경계의 대응을 다시 확인하고 모든 의존 계산을 재실행해야 한다. CAD만 편집하면 기존 계산이 자동으로 갱신된다고 주장하지 않는다.

수치 재현의 실제 사용 버전은 `numerical_requirements.txt`에 고정했다. 별도 Python3.12 환경에서 `python -m pip install -r shared/numerical_requirements.txt`로 설치할 수 있다. CAD/웹 생성의 별도 의존성은06_geometry/tools/requirements.txt와viewer/package-lock.json을 따른다. 이미 번들된 웹 뷰어와 저장 Blender를 여는 데 npm 재설치는 필요하지 않다.
