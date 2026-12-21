# C7 R1 명목 제작 검토 도면

현재 개정은 **C7-VL-MC-S15-R1**, 동결 master SHA256은
`8ca402aa73bad6076f3a043d9ae8d182d15407c93b94ac2c8b6397743f480146`이다.
주외피 P001–P006은 법선 명목 1.5 mm 310S 후보, P007은 독립 OD6/ID3,
P008은 Ø6×축 두께 1 mm 디스크이다. 실제 제작품 실측 또는 열간 승인 도면이 아니다.

- [23장 조합 PDF](C7_Valveless_Fabrication_Review_KO.pdf)
- [전체 미리보기](previews/CONTACT_SHEETS.png)
- [시트 목록 / 축척 / 용지 크기](sheet_index.json)
- [시트별 PDF / SVG](sheets/) 및 [PNG 미리보기](previews/)
- [1:1 mm DXF 5종](flat_patterns/)
- [치수 원장 JSON](dimension_ledger.json) / [CSV](dimension_ledger.csv)
- [BOM JSON](bom.json) / [CSV](bom.csv)
- [실측 기록용 CSV](inspection_measurement_sheet.csv)
- [JL/JC/JS와 CAD W01–W07 대조](joint_id_cross_reference.json)
- [총조립 YZ 투영 외형/서비스 가림 기준](YZ_projection_features.json)
- [디지털 도면 검증](drawing_verification.json) / [CAD 계약 대조](cad_contract_check.json)
- [출처 파일 및 전체 SHA256](source_manifest.json)

19번 전개 용지는 420×500 mm, 21번은 1350×297 mm, 22번은 420×330 mm이다.
다른 시트는 A3 가로이다. 19–23의 PDF는 원래 용지 크기에 **100%**로 인쇄하고,
검정 100 mm 바를 실측한다. 페이지 맞춤·축소 인쇄는 1:1가 아니다. PNG는
열람용이다. DXF는 `$INSUNITS=4`(mm), LINE/ARC로 된 순형상과 법선 방향
3 mm 트림 여유를 서로 다른 레이어에 둔다. `TEXT`/`DIMENSIONS`는 절단선이 아니다.

원추 전개는 진짜 법선 두께의 기하 중립면 K=0.5를 사용한다. 실제 성형
중립축 이동, 판두께, 절단폭, 용접 수축은 미측정이다. U곡관 토러스는 평판에
정확히 전개할 수 없으므로 허위 평판 패턴/소재 절단길이를 만들지 않았다.
P001 서비스 구멍은 평면 원이 아닌 원통-원통 교선이며, 성형 후 가공/밀봉
검토용이므로 전개 DXF에는 구멍 절단선이 없다.

02번 YZ 정투영은 최대 콘 외경, 연속 U곡관의 투영 외곽, 전면 개구와
P007/P008을 포함한다. 내부/숨은 윤곽은 스텁 끝단 위치 참조 외 생략한다.
주황 개구 화살표는 외향 법선(+X)이며 순간 유동 방향을 고정하지 않는다.
05/08번의 원형 환대는 각각 X170/X540 끝면 단면이며 전체 축방향 투영이 아니다.

P007/P008은 냉간 서비스 형상이다. 캡의 외주 연속 TIG edge-seal 영구 폐쇄는
공정 후보이며 쿠폰과 누설계획은 HOLD이다. 연료, 작동 노즐과 점화 계통은
선정되지 않았다. 실측 공차, 실제 U곡관 최소벽, WPS, 밀봉, 고온 강도와
운전 성능을 디지털 도면 검사 결과로 승인하지 않는다.

재생성은 이 디렉터리에서 다음 순서로 실행한다.

```bash
python build_drawings.py
python verify_drawings.py
```

생성기는 master SHA와 제조/CAD 입력의 동일 개정을 검사한다. master가
바뀌면 루트 소유 개정 결정 후 생성기 SHA 잠금을 갱신하고 모든 입력/출력을
함께 재생성해야 한다. R0 기록은 루트 보관 ZIP
`../07_release/history/C7_R0_before_mass_priority_change.zip`에 보존되어 있다.

한글은 로컬 Noto CJK에서 만든 TrueType 부분집합을 PDF/SVG에 포함한다.
글꼴 라이선스는 `assets/Noto_CJK_SIL_Open_Font_License.txt`이다. 최초 디지털
검증 실패 원인과 결과는 `qa_history/`에 남겨 두었다. 초기 실패는 PDF 곡선의
제어점 외접범위를 실제 도형 외접범위로 오인한 검사와 장변 용지의 소수점
정밀도였으며, 실제 cubic Bézier 극값을 계산하도록 검사를 수정하였다.
