# UBI B1/B4 기반 냉간 형상 검토안

**GEOMETRY REVIEW ONLY / COLD ASSEMBLY / NOT A WORKING ENGINE DESIGN**

이 패키지는 원본 B1/B4 치수와 명시적 새 선택값으로 조립 외형과 접합 위치를 구체화한 검토용 STEP입니다. 작동 엔진 제작도면으로 발행하지 않습니다. 원본은 Santos (2024), UBI 논문의 B1 PDF105/printed81, B4 PDF108/printed84, B2/B3 및 printed32의 판재 자료입니다.

원추의 큰 rim 평면을 x=0, 작은 끝을 x=274로 둡니다. 원본 OD120.6→60.3과 축 길이274, 판재 normal2mm를 사용합니다. 원본 B1의161mm 기준 해석과148°로부터32°를 사용하여 C=(161,42.584124,0), u=(cos32°,sin32°,0)의 분기관 축을 계산했습니다. Ø46.4 cylinder와 원추의 교차를 새 포트 검토안으로 만들었습니다. 원본 B4의 laser profile과 동일하다고 확인하지 않았습니다.

`B4_RAW_UNPERFORATED_REFERENCE.step`는 포트 없는 원추 참고 형상입니다. 별도 R01은 계산 포트가 있는 새 검토안, R02/R03은 명시적 2mm 벽과 equal-angle miter를 적용한 흡입관, R04는 새로 선택한 구면 캡입니다. R05는 원본 길이806/OD60.3에2mm벽을 선택한 배기관, R06/R07은 원본 B2/B3 플레어 치수입니다. 이름 있는 조립체 STEP는7개 독립 솔리드를 포함합니다.

새 선택값은 `source_vs_designer_parameters.csv`와 JSON 및 A3 도면에 모두 분리 표시했습니다. 캡 projection15mm는289−274의 도면 차에서 유도했으나, 구면 형상 자체는 새 선택입니다. 구면을 선택했을 때 R=(60.3²+15²)/(2×15)=128.703mm입니다. 원본에는 sphere radius가 없습니다. 흡입관 finished wall은 미확인이고2mm는 선택값입니다. 원본187과110은 edge/miter reference이므로, 모델의 straight centerline187은 같은 값의 새 선택이며 원본 centerline 길이라고 주장하지 않습니다.

표시된 포트 좌표 CSV는 곡면상의3D 교차 검토용입니다. 판재 전개 hole이나 laser cut contour로 발행하지 않았습니다. 원본의 longitudinal seam 방향, fit/weld allowance, 실제 제작·용접·성형 공정은 미확정입니다.

인접 부품은 명목 외경과 끝면 위치로 배치했습니다. 구면 캡의 안쪽 rim과 원추 내경은 완전히 정렬되지 않으며, normal-wall 원추와 원통의 연결부에도 내경 단차가 있습니다. 계산 포트/분기관은 외벽 saddle edge 접촉, 분기관/직관은 동일 평면 miter입니다. 이는 접합 위치 검토이며 용접 준비·fit·허용오차의 제작 적합성을 입증하지 않습니다. 세부 내경 및 저장 STEP 재열기 검증은 `fresh_export_verification.json`에 기록합니다.

질량은 저장 STEP 금속 체적 × 가정 밀도 7850kg/m³인 형상 추정입니다. 용접재, 피팅, 연료·점화 부품, 엔진 장착부와 프레임은 포함하지 않습니다. `source_vs_designer_parameters.json`의 `mass_estimate` 값을 확인하십시오.

연료 인젝터, 점화 구멍과 위치, 시동 조건, 장착부는 추가하지 않았습니다. 공력·음향·열·강도·100N추력·10분 연속 운전을 검증하지 않았습니다. 형상을 그렸다는 사실과 작동 엔진 완성 가능성은 별개이며, 남은 항목은 JSON `remaining_gaps`에 기록했습니다.

원본 URL: https://ubibliorum.ubi.pt/server/api/core/bitstreams/50e91576-4326-40c2-9f65-b00927c6e9b0/content

재생성: ZIP을 한 폴더에 풀고 Python 환경의 cadquery, numpy, matplotlib, pypdf에서 `python generate_ubi_cold_review.py`, `python verify_ubi_cold_review.py`를 순서대로 실행합니다. 원본 치수 JSON은 ZIP에 포함되어 있습니다. 원본 논문 페이지 이미지는 이 부품 ZIP에 재배포하지 않았습니다.
