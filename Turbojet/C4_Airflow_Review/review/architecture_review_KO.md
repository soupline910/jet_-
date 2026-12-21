검토 결론: 검은 표시의 노란 원심압축기 backplate를 관통시켜 연소실로 공기를 보내는 수정은 타당하지 않다. 이 모델은 흡입 공기를 impeller 앞쪽에서 반경 방향으로 내보낸 뒤, 외주 diffuser와 굽은 return 통로를 거쳐 연소기 전방 plenum으로 보내는 개념이다. 실제 C3 파생본의 선택 경로에서 이러한 연결을 확인했다. 단면 전체의 통과 면적·압력회복·유량 분배·작동 성능이 검증됐다는 뜻은 아니다.

검토 파일은 `/workspace/rocket-planer/Turbojet/C3_Simulation/01_geometry/corrected_variant/C3_local_fuel_clearance.blend`, SHA-256 `bdf6aa250309b77f3f68e3e2fbf6dc84f057f31976bced4c83e860defb4cb900`이다. Blender 4.3.2로 읽었으며 원본 저장 전후 해시는 동일하다. 1 BU는 의도상 1 mm이며 실제 저장 scale_length는 0.0010000000474974513 m/BU다. 아래 x는 모델 축 방향, R은 중심축 (y=0,z=90 mm)으로부터 반경이다. 숫자는 운전 설계값이 아니라 저장 형상의 nominal 치수다.

| 부위 | 저장 형상 / source nominal 치수 | 연결 해석 |
|---|---|---|
| 흡입 eye / hub | eye x75..100, 내경 R32 / 벽 R32..35; hub x80..142, R18 | eye 내부에서 hub 바깥 R18..32가 열린 입구다. 날개 사이를 따라 외주로 나가야 한다. |
| 노란 backplate | x142..150, R70, 두께 8 mm | solid 유지가 원심 impeller 구조와 맞는다. 뒤판을 축방향으로 통과하는 경로가 아니다. |
| impeller 외주 출구 | 날개 tip R70, 앞면 x134 / backplate 앞면 x142 | tip의 nominal 축방향 passage 높이는 8 mm다. blade가 점유하는 둘레 방향 면적은 별도다. |
| radial diffuser | 앞 shroud x130..134, R70..84; 뒤 shroud x145..150, R71..78 | 출구 바깥 공간을 x134..145로 확대한다. 두 shroud 사이 nominal 축방향 간격은 11 mm다. |
| diffuser→return 굽힘 | outer wall 내면 R84; inner return 시작 외면 R78, x150 | x150에서 nominal 반경 간격 6 mm가 좁은 연결 후보다. 이 값만으로 압력손실·유량 충분 여부를 판정하지 않는다. |
| return→dome plenum | inner return 외면 R78→41, x150..220; dome 시작 x228 | x220..228의 8 mm 구간을 통해 dome 전방 공간과 내측 liner 공급측으로 연결할 수 있다. 연료 분기관이 일부 각도를 점유하므로 경로는 관 사이로 돌아야 한다. |
| dome | x228..232, R41..74, 포트 nominal Ø14 at R58 | 압축공기가 포트 주변을 통과해 working annulus로 들어간다. injector placeholder 바깥에도 공기 통로가 남는다. 주석의 8 위치 중 보존된 반절개 벽과 교차하는 것은 4개다. |
| working annulus | inner liner 금속 R41..45 / outer liner 금속 R70..74; x232..390 | 뜨거운 기체의 주 annulus는 R45..70, nominal 반경 폭 25 mm다. 중심축 주변 R8..41은 이 연소 공간과 다른 공급측 영역이다. |
| liner 공급 공간 | 외측 R74..87, 내측 shaft R8 바깥..R41 | outer liner holes뿐 아니라 inner liner holes의 upstream 공급도 연결돼야 한다. 두 공급측 모두 선택 경로가 열려 있었다. |
| liner 포트 | outer primary x280 Ø7 / inner primary x285 Ø6; dilution x350 outer Ø10 / inner Ø8 | 실제 Boolean 개구지만 공기 분배율·화염안정·냉각 적합성을 보장하지 않는다. |
| combustor→turbine | liner 끝 x390, working annulus R45..70; turbine blades x410..438 R21..60 | 선택 hot-gas 경로는 열린다. NGV/stator·실제 turbine throat·tip seal·압축기와의 일량 매칭은 제공되지 않았다. |

독립 증거는 같은 폴더 `inspect_route.py`와 `route_probe.json`이다. 화면 화살표와 비교 frame을 고체 검사에서 제외하고, 실제 world-space mesh로 BVH를 만들었다. 0.001 mm씩 ray를 전진해 각 선분의 중복 교차를 피했다. 반절개 seam에 의존하지 않는 15°, 18°, 30° 등의 경로에서 다음 여섯 항목이 모두 clear였다.

- eye→swept blade 사이→R70.5 외주 출구.
- 외주 출구→radial diffuser→return→dome 포트→working annulus.
- 전방 plenum→내측 liner 공급 공간.
- 전방 plenum→내측 공급 공간→inner primary port.
- 외측 공급 공간→outer primary port.
- working annulus→상징 turbine blades 사이→exhaust.

이 검사는 선택된 가느다란 경로의 존재만 보인다. cross-section 전체의 유효 면적, 모든 각도/포트의 연결, 비정상 유동, 질량 보존, 회전·정지 계면, 압력·온도·연소·분무를 검사하지 않는다. 연료 injector와 같은 15°에서 x222/R61→x224/R38을 단순 직선으로 그으면 연료관을 가로지른다. 30°의 관 사이로 돌아 내측 공간에 진입하면 clear다. 그러므로 시각화 화살표도 관을 관통하는 직선으로 그리면 안 된다.

화면을 정확하게 고칠 방법은 backplate를 뚫는 것이 아니라, 다음 경로를 한 번에 보이는 side section과 연결 화살표를 제공하는 것이다.

`흡입 eye → impeller 날개 사이 → 외주 R70에서 반경 방향 출구 → diffuser/굽힘 → dome 앞 plenum → [dome 포트 / outer liner 포트 / inner liner 포트] → R45..70 연소 annulus → turbine → exhaust`

backplate에는 “회전 뒤판 · solid · 주 공기 출구는 외주”를 표시하고, R78..84의 6 mm 연결부와 x220..228의 plenum 진입부가 가려지지 않는 확대 단면을 둔다. 차가운 공급 공기와 뜨거운 annulus를 서로 다른 색으로 표시한다. 숨긴 반쪽의 빈 공간을 경로로 사용하지 않고 보존된 반쪽 내부를 따라 경로를 표시한다. 연료관은 별도 색으로 유지한다. full 360° 실물 경계가 검증된 것처럼 표현해서는 안 된다.

C3 결과의 한계는 명확하다. `02_cfd/report_KO.md`와 `input_provenance.json`의 실제 OpenFOAM 계산 영역은 x551..650 mm, 길이 99 mm의 배기 말단이다. 반절개/facet 단면을 매끈한 360° 축대칭 관으로 복원한 비반응 부분 모델이며, 압축기·dome·liners·turbine은 포함하지 않는다. 그 CFD는 여기서 검토한 공기 공급과 분배를 입증하지 않는다. 기존 17개 mesh 선분 검사는 더 넓은 정량적 유량/전체 engine 검증으로 확대할 수 없다.

구조 해석도 별도 backplate 부분 모델이다. 노란 판을 관통시킬 근거를 제공하지 않으며, 형상 변경 후 강도 적합성을 자동 보장하지 않는다. 전체 engine 작동·설계 목표 충족을 주장하려면 여기의 정적 시각화와 다른 증거가 필요하다.

구성 원리를 뒷받침하는 공공 문헌:

- FAA, *Pilot’s Handbook of Aeronautical Knowledge*, Chapter 7: 원심형은 공기를 engine 축에 수직인 바깥쪽으로 가속한다고 설명한다. <https://www.faa.gov/sites/faa.gov/files/regulations_policies/handbooks_manuals/aviation/phak/09_phak_ch7.pdf>
- Rolls-Royce, *CLEEN III Final Report* (2025), Figure 1 / §2, FAA 공개본: 실제 rig의 impeller→diffuser system→exit plenum 연결과 shroud를 제시한다. <https://www.faa.gov/about/office_org/headquarters_offices/apl/eee/technology_saf_operations/cleen/Rolls-Royce-Centrifugal-Compressor-Technology-Final-Report.pdf>
- NASA Glenn, *Combustor–Burner*: compressor와 turbine 사이 annular burner, 축 중심통과, perforated liner의 연료/공기 혼합을 도해와 설명한다. <https://www.grc.nasa.gov/WWW/k-12/airplane/burner.html>

위 문헌은 구성 원리의 근거다. 이 개념 모델의 치수나 운전 성능을 검증하는 자료로 사용하지 않았다.
