# UBI B.2/B.3 플레어 원본 기반 부품 자료

원본 논문은 Ana Teresa Rodrigues de Almeida Santos, *Design, Construction, and Testing of a Gasoline Valveless Pulsejet Engine* (2024)입니다. 원본 B.2/B.3의 실제 픽셀과 치수선 끝을 확인하여 표시 직경이 완성 **OD**임을 확인했습니다. 2 mm 판재는 원본 본문 printed p.32, 재료 EN 1.4835는 원본 자료에 근거합니다.

- UBI_B2: OD 46.40 → 73, 축방향 길이 30 mm.
- UBI_B3: OD 60.3 → 85, 축방향 길이 63 mm.

`CALCULATED_NEUTRAL`의 STEP는 이 완성 OD·길이를 사용하며, 두께 2 mm를 **원뿔 면에 수직인 실제 normal wall**로 적용합니다. 같은 폴더의 전개는 두께 중간 면을 중립면으로 가정한 기하 계산값입니다. seam/edge allowance 0은 계산을 위한 명시적 선택이며, 원본에 그러한 allowance가 지정되었다고 주장하지 않습니다.

`ORIGINAL_SOURCE`의 DXF/SVG는 원본에서 직접 표시한 전개값을 그대로 사용합니다. B2는 R55/R88/145.5°, B3는 R152/R215.8/69°입니다. 계산 중립면 전개로 교체하거나 보정하지 않았습니다. DXF는 mm 단위의 두 정확한 ARC와 두 LINE, SVG는 1 SVG unit=1 mm입니다. 레이저 kerf/절단 edge 보정은 추가하지 않았습니다.

`DRAWINGS`의 A3 PDF/SVG/PNG와 `source_forming_comparison.json`에서 두 전개의 차이를 확인하세요. 원본 전개와 계산 전개를 혼용하면 완성 OD·길이가 달라질 수 있습니다. 원본의 중립면·seam·trim convention은 확인되지 않았으므로 제작 공정의 기준을 확정해야 합니다.

제안 공차(완성 OD/길이 ±0.5 mm, 전개 R ±0.5 mm, 전개 각도 ±0.25°)는 설계자의 시제품 제작 목표이며 원본 공차의 복사가 아닙니다. 성형·용접 수축 보정과 실제 맞춤은 검증되지 않았습니다.

이 패키지는 **부품 두 개**의 확인된 형상 자료입니다. B4 연소기의 side-port 위치·프로파일, 전체 흡입관·접합부, 연료·시동·성능·10분 운전은 정의하지 않았습니다. 치수가 없는 hole을 임의로 추가하지 않았으며, 전체 엔진 완성 제작도면으로 발행하지 않습니다.

원본 URL: https://ubibliorum.ubi.pt/server/api/core/bitstreams/50e91576-4326-40c2-9f65-b00927c6e9b0/content
