# 입력·기하·방정식 대응

기준 commit은 `4074f119b0a5ab248ac49bd7eab3a0234c9f9a41`이다. C5-R1.3 공유 입력 SHA256는 `4efaf0a9392704611e7d11cc54700beeff8bbe1e4c341bf5e0fe0059f56ce2da`로 다시 일치했다. `baseline`은 C5에 있는 **기준 개념의 저차 대체모델/정지 S2→S3 부분영역**이며 완성된 원래 엔진으로 승격하지 않는다. 제작본의 실제 full CAD 일치는 별도 `geometry/` 담당 근거를 따른다.

| 모델/면 | 실제 대응·제외 | 단위·frame/부호 | 원시 연결 |
|---|---|---|---|
| 저차 S1→S2 | Euler/slip/효율 가정의 임펠러 대체모델. 실제 맵·서지선 없음 | Pt/Tt absolute total, SI, N rpm→Ω=2πN/60 | `raw/matching/results.json`의 `raw_point.up.compressor` |
| 저차 S2→S3 | 무베인 디퓨저/복귀/플리넘의 경험 K·유효면적. C2의 내장 stage 손실과 중복 차감하지 않음 | S2 radial normal+r, S3 axial normal+x; C의 legacy Cr3는 S3에서는 axial 속도 | `raw_point.up.diffuser`, `raw/matching/common_interface_state_packet.json` |
| 저차 S4→S5 | D 저속/무선회 공통 플리넘과 병렬 forward-only 홀망, 별도 총압손 curve | 절대 정압 차; cooling은 S5 전에 재합류, 2% seal overboard | `raw_point.burner.component_result` |
| S3→S4 실제 연결 | Pt/Tt 같음. Uθ·국부 정압·각운동량·혼합/벽 torque closure 없음 | 실제 면적가중 rUθ 적분은 null; scalar swirl×가정 반경으로 실제 torque를 만들지 않음 | `postprocess/S3_to_S4_feed_diagnostics.json` |
| 터빈→노즐 | map 없는 CdA/η 대체곡선과 등엔트로피 수렴 노즐. 실제 NGV/회전체 아님 | total pressure/temperature, same actual N; shaft work+external−compressor−aux | `raw_point.down`; `postprocess/nozzle_algebra_check.json` |
| CFD baseline100x10 | 5° stationary axisymmetric S2→S3 wedge,100×10×1=1000cells. rotor, 3D wakes, fuelpipe, vanes, liner holes, combustor/반응, backface cavity 제외 | 좌표 m. U absolute Cartesian. phi mass flux kg/s with mesh outward normal. full-annulus scale은 metadata72.09146648; 72로 임의 교체하지 않음 | `cases/C6_T_NEGT_EXACT`, `postprocess/reproduction_cases_manifest.json` |

작은 차원모델의 uniform/equivalent station은 mass-weighted raw 3D field가 아니다. 모든 local distribution·회전 wall torque·실제 표면 traction이 없는 경우 unknown/null을 유지한다. 형상viewer는 유체 격자나 성능 검증이 아니다.

선택 원본 CFD dictionary 감사:

| 항목 | 저장 실제 설정 | 의미/한계 |
|---|---|---|
| p | dimensions `[1 -1 -2 0 0 0 0]`, inlet totalPressure/psi=thermo:psi, Pt 평균241949Pa·±1%; outlet fixed180000Pa | p_rgh/gauge가 아닌 absolute Pa. inlet 유량을 별도 지정하지 않음 |
| T | K, inlet totalTemperature T0=402.511K, γ=1.399721448468; outlet inletOutlet/backflow380K; walls zeroGradient | 전온/정온 구별. outlet 역류는 허용되며 clipping하지 않음 |
| U | m/s, pressureInletOutletVelocity; inlet tangential profile243.925–358.515m/s; walls noSlip | 출구 `value (20 0 200)`는 저장된 BC 값이며 새로운 prescribed-flow 조건으로 해석하지 않음 |
| EOS/energy | hePsiThermo/pureMixture/const/hConst/perfectGas/specie/sensibleEnthalpy; Cp1005J/(kg K), molecular weight28.970253024924 | intent R287, saved rho/p/T에서 effective R287.0002571. 약8.96e-7 상대차는 별도 상수 convention 차이, 급격한 붕괴의 원인으로 확정하지 않음 |
| transport/turbulence | μ2.3e-5Pa s, Pr.71, SST k-ω, inlet k340m²/s²/ω10000s⁻¹ | 미측정 모델 가정. wall y+와 물리 손실 적용성 미확인 |
| energy equation | ∂(ρh)/∂t+div(phi h)+∂(ρK)/∂t+div(phi K)−dp/dt−laplacian(alphaEff,h)=0 | stationary no MRF/no fvOptions. 전엔탈피 대류만으로 전체 시간 수지를 대체하지 않음 |
| numerics | Euler, upwind/bounded advective schemes, corrected Laplacian/snGrad;2 outer×2 correctors+1 nonorth; h relax.7 | dt5.031136558345e-9s. small log residual와 positive T는 별도 |
| mesh | checkMesh Mesh OK; max nonorth83.788792°, skew2.746705; positive cell volume 역사 기록 | 같은 mesh로 재현 준비; Mesh OK는 성능/에너지/정상수렴 PASS가 아님 |

`source_evidence/`는 검증된 로컬 OpenFOAM1912.200626 upstream source tar에서 필요한 파일만 추출한 복사다. 압축 tar SHA256가 `.dsc`의 값과 일치한다. Debian1912.200626-3+b1 바이너리의 source-to-binary 재빌드 증명은 하지 않았다. 실제 binary/build와 재현 job의 실행 가능 여부는 총괄 tool/resource ledger와 연결한다. v1912는 역사적 실패 재현용이며 v2512의 설치/회귀 검증과 구별한다.
