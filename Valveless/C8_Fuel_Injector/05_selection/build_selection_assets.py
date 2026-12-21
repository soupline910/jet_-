#!/usr/bin/env python3
"""Generate integration inputs, purchase gates and a conceptual technical SVG.

This program does not size pressure components or simulate an engine.
All unknown procurement values remain JSON null / CSV empty cells.
"""
from __future__ import annotations

import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
C8 = HERE.parent
C7 = C8.parent / "C7_Fabrication"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(name: str, data: object) -> None:
    (HERE / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def main() -> None:
    master_path = C7 / "01_parameters/master.json"
    cost_path = C7 / "04_manufacturing/procurement_cost_summary.json"
    master = json.loads(master_path.read_text())
    cost = json.loads(cost_path.read_text())
    criteria = json.loads((HERE / "decision_criteria.json").read_text())
    inputs = {
        "schema": "C8_selection_input_snapshot_v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "criteria_frozen_utc": criteria["frozen_utc"],
        "source_authority": "C7 is read-only; this snapshot does not revise its master or physical files",
        "sources": [],
        "C7_master_revision": master["revision"],
        "user_priority": master["user_requirements"],
        "C7_physical_baseline": {
            "main_shell_normal_thickness_mm": master["fabrication"]["wall_nominal_mm"],
            "main_shell_material_candidate": master["fabrication"]["material_candidate"],
            "chamber_ID_mm": master["gaspath"]["chamber"]["inner_diameter_mm"],
            "inlet_ID_mm": master["gaspath"]["intake_straight"]["inner_diameter_mm"],
            "tail_ID_mm": master["gaspath"]["tail"]["inner_diameter_mm"],
            "service_interface": master["service_interface"],
        },
        "budget": {
            "target_KRW": 500000,
            "hard_maximum_KRW": None,
            "body_planning_incl_assumed10pctVAT_KRW": cost["if_VAT_10pct_total_low_high_KRW"],
            "body_is_vendor_quote": False,
            "planning_remainder_after_low_body_KRW": round(500000 - cost["if_VAT_10pct_total_low_high_KRW"][0]),
            "planning_overrun_at_high_body_KRW": round(cost["if_VAT_10pct_total_low_high_KRW"][1] - 500000),
            "full_system_cost_KRW": None,
            "target_met": None,
            "unpriced_is_zero": False,
        },
        "actual_operating_inputs": {
            "target_fuel_flow_kg_s": None,
            "fuel_pressure_history_Pa_abs": None,
            "injector_tip_backpressure_history_Pa_abs": None,
            "injector_temperature_history_K": None,
            "gas_demand_inferred_from_cart_speed": False,
            "fuel_inventory_for_600s_kg": None,
            "actual_completed_cart_mass_kg": None,
            "required_thrust_N": None,
        },
    }
    source_rows = [
        ("C7-M", "01_parameters/master.json", "revision; user_requirements; fabrication; gaspath; service_interface", "C7 identity, no engine-mass objective, capped-stub preservation, nominal dimensions", "Nominal design, not as-built or hot qualification"),
        ("C7-R", "REPORT_KO.md", "sections 1, 2, 5 and 7", "Fabrication-first body selection and remaining fuel/ignition/thermal/budget inputs", "Body design review; does not demonstrate hot operation"),
        ("C7-C", "04_manufacturing/procurement_cost_summary.json", "if_VAT_10pct_total_low_high_KRW; excluded; complete_functional_system_cost_known", "380996–1007490 KRW partial body planning scenario; exclusions remain unpriced", "Planning placeholders, not vendor quotes or full-system total"),
        ("C7-F", "04_manufacturing/full_system_cost_matrix.csv", "F01–F12 and TOTAL", "Include body, fuel, ignition, support/cart, tests, tooling routes and avoid subtotal double counting", "F03 is subtotal; F10 labour and F11 existing tool capex are separate from new cash"),
        ("C7-B", "05_systems/system_bom.csv", "B-F01–B-F13, B-E01–B-E02, B-I01–B-I08, B-M01–B-T01", "Full functional component scope for selected gas branch", "Function list; exact parts/quantity/rating unresolved"),
        ("C7-I", "05_systems/input_requirements.csv", "R-F01–R-F10, R-E01–R-I01, R-P01", "Supplier/measured evidence required to release fuel, injector, ignition, measurement and mission", "MISSING statuses are not converted to passes by architecture choice"),
        ("C7-S", "05_systems/complete_system_components.json", "components; interface_definitions IF-F01, IF-F02, IF-E01, IF-I01", "Unknown SKU/orifice/price and separate new operational interfaces", "Cold service stub is not working injector; all exact values pending"),
        ("C7-L", "05_systems/load_and_budget_contract.json", "load_equation; fuel_inventory_equation; mandatory_additional_price_scope", "Speed does not specify thrust or fuel flow; 600s inventory is demand integral; full-system budget scope", "Actual completed cart mass, acceleration, rolling/aero loads not measured"),
    ]
    for sid, rel, locator, claim, limit in source_rows:
        path = C7 / rel
        inputs["sources"].append({"id": sid, "path": str(path.relative_to(C8.parent.parent)), "sha256": sha(path), "locator": locator, "supports": claim, "limitation": limit})
    dump("selection_inputs.json", inputs)

    # Row prices and exact components deliberately remain unknown.
    definitions = [
        ("P01", "F05", "프로판 조성/기상 취출 인증 공급원 및 용기", "1 source assembly", "B-F01/B-M02; R-F01/02", "실제 연료 SDS/조성·사용 지역 승인·밸브/안전장치·기상 취출 방향·유효 충전량·최저온도 인출능력; 600초 적분 수요와 공급자 기화표 대조", "실제 배치/용기·기화능력 확인 전 발주규격 미완료"),
        ("P02", "F05", "LPG 기상용 상용 조압기와 공급자 지정 보호/계기", "supplier-defined stage count", "B-F02; R-F03", "입출구 절대/게이지압 기준·최대유입압·유량별 droop/lockup·기상 프로판 적합·릴리프/후압 허용·접속; 실제 후압을 반영한 동특성 확인", "정압 설정 하나로 정격/응답 승인 불가"),
        ("P03", "F05", "수동 연료 격리", "1 station; integral source valve may satisfy after evidence", "B-F05; R-F05/07", "연료/압력/온도·접속 정격과 고온부 밖 접근성·기밀; 공급원 일체형 사용 시 중복 구매 제외", "공급원 밸브가 기능을 충족하는지 문서 확인"),
        ("P04", "F05", "무전원 닫힘 연료 차단 및 상태 확인", "functional chain; count by assessment", "B-F06; R-F05/E02", "연료·압력·온도·누설·유량손실·폐쇄시간·전원/전류·실제 상태 확인; 냉간 정전/정지 시험·차단 하류 잔류량", "OFF 명령을 실제 차단으로 간주하지 않음"),
        ("P05", "F05", "연료용 필터/스트레이너", "1 applicable assembly", "B-F07; R-F03/07/09", "선정 제트/조압기 제조사 청정도·입도·유량/차압·온도/연료 정격·유지보수; 위치는 실제 공급자 지침", "일반 공압 필터를 LPG 적합품으로 가정하지 않음"),
        ("P06", "F05", "정격 호스/튜브·호환 피팅/실·스트레인 릴리프", "actual piping list", "B-F09; R-F07", "길이/ID/OD·모든 나사/시트/실 표준·압력/온도/연료 적합·굴곡/열격리·잔류체적·완조립 누설 검사", "임의 호스·호칭관·나사 혼용 금지"),
        ("P07", "F05/F08", "연료 소비량 계량법과 장치", "1 primary method", "B-F08; R-F06", "가스 교정 질량유량계 또는 교정된 용기 질량감소법의 범위/분해능/시간창/불확실성; 체적계면 표준 p/T/조성; 압력손실/맥동 영향", "정확 방법 선택 전 가격/정밀도 미확정; 동적 유량은 p(t)와 별도 평가"),
        ("P08", "F05", "교체형 연속 단일 기체 제트와 독립 몸체/장착", "1 replaceable calibrated assembly", "B-F12; R-F09", "연료/온도별 signed m_dot–p_up_abs–p_tip_abs 곡선·Cd 또는 실교정·열정격·시트/나사·혼합/방향/침입량·역류/잔류유량; 정확 구멍은 실측 수요로 결정", "SKU와 orifice null; P007/P008을 사용하지 않는 새 운전 인터페이스 심사"),
        ("P09", "F05", "역류 억제/맥동 격리 장치(적용성 판정)", "conditional; no default quantity", "B-F10; R-F08", "실제 역압/온도/유량·cracking pressure·역누설·폐쇄/채터링 동특성·압력손실; 조건부 공급 모델만으로 검증 불가", "체크밸브를 화염방지기로 간주하지 않음"),
        ("P10", "F05", "화염방지기(필요성이 입증된 경우)", "conditional; no default quantity", "B-F11; R-F08", "가연 혼합영역·화염형태/방향·가스군·P/T/유량·설치/정비에 맞는 인증과 손실; 제조사 적용 범위", "일반 용접용 arrestor 자동 채택 금지"),
        ("P11", "F06", "점화 플러그·독립 보스·드라이버·배선·접지", "1 matched assembly", "B-E01; R-E01", "선정 연료/혼합에 맞는 제조사 시트·나사·reach·열범위·절연·전원·드라이버 적합; 별도 위치/침입량 심사", "정확 나사/간극/에너지/위치 null; 현 C7에 가공하지 않음"),
        ("P12", "F06", "전원·퓨즈·격리·독립 정지/차단 제어", "1 assembly", "B-E02; R-E02", "실제 전압/전류·차단기/퓨즈·정전 닫힘 경로·피드백·fault latch/수동 재설정·냉간 고장 주입 기록", "임계값은 실제 정격·계측에 연결; 자동 재점화 미승인"),
        ("P13", "F06", "시동 공기/퍼지 서비스(필요성 판정)", "conditional service", "B-F13; R-F10", "필요성을 실제 시동계로 판단; 필요한 경우 별도 매질/공급원·계량·격리·포트·crossflow/혼합저장 방지·질량/에너지 장부", "범용 시동 압력/시간을 만들지 않음"),
        ("P14", "F07", "용기 고정·고온 지지/카트·차폐·체결", "actual drawings and load path", "B-M01/B-M02/B-T01; R-M01/T03", "용기 방향·허용온도·엔진과 열격리·실제 하중·고정/슬라이딩 열성장·호스 반력·차폐의 유동/열 영향", "보유/제공 여부 미확인; 임의 무료 계상 안 함"),
        ("P15", "F08", "연료 상류 P/T 및 팁 후압의 동기 계측", "selected channels and calibration", "B-I02; R-F09/I01", "절대압 기준·영점/정적/동적 범위·과압·온도·대역/위상·압력탭 전달함수·공유시간축·점화노이즈", "예측맥동을 실제 C7 후압으로 간주하지 않음"),
        ("P16", "F08", "입구/챔버/배기 압력·역방향 유동/상태 계측", "actual measurement planes", "B-I01/B-I03; R-G01/I01", "양 개구 유동 부호·공간적분·온도/조성·압력 전달함수·공통시간축·불확실성·대역", "양 개구 평균 공기유량을 단방향 센서로 가정하지 않음"),
        ("P17", "F08", "금속/가스/용접/분사기/연료선 온도 계측", "multi-location calibrated schedule", "B-I04; R-T01/I01", "가스와 금속 분리·응답/복사/전도 편향·설치/부착·실제 범위·열순환 이력", "단열화염온도는 금속 허용온도가 아님"),
        ("P18", "F08", "추력대/로드셀·교정 및 호스 반력 보정", "1 calibrated mounted assembly", "B-I06; R-M01/P01", "실조립 상태 범위·다축/동특성·교정·서비스선 반력·이동/구속 영향·카트 요구 추력 계측", "속도15m/s만으로 요구 추력 산정 불가"),
        ("P19", "F08", "공통 시간축 DAQ/기록·교정 전원", "actual channels", "B-I08; R-I01", "채널 수·샘플/동기/anti-alias·주파수 응답·점화노이즈 절연·이벤트 기록·센서 정격", "보유/대여 사실과 교정 유효성 확인 전 비용 null"),
        ("P20", "F08/F09", "음향 계측·적합 시험 장소/차폐·검사/재작업", "site and equipment plan", "B-I07; R-N01; C7-F F09", "실제 장소/반사/배압/소음 기준과 교정된 측정법; 추가 검사/열처리/재작업 견적", "연구 모델로 장소 적합성/소음 통과 선언 불가"),
        ("P21", "F04", "C7 P007/P008 냉간 밀봉품 추가 조달비", "only if not covered in body quote", "B-G02; C7-F F04", "최소 구매/가공·성적서·본체견적 포함범위 대조; 밀봉 상태 유지", "연료/점화 운전 부품으로 전환하지 않음; 중복 계상 방지"),
        ("P22", "F12", "추가 성형/가공 공구 또는 대여/외주 경로", "conditional route", "C7-F F12", "현 보유 TIG/선반/절단기 이외 실제 필요성·대여/외주·소량공구 견적; 본체외주와 중복 제거", "새 공구 구매를 기존 보유로 오인하지 않음"),
    ]
    rows = []
    for pid, cost_scope, item, quantity, trace, evidence, limit in definitions:
        rows.append({
            "id": pid, "cost_scope_C7": cost_scope, "item": item,
            "quantity_basis": quantity, "C7_trace": trace,
            "acceptance_evidence_needed": evidence, "limitation": limit,
            "manufacturer": None, "exact_SKU": None, "actual_quantity": None,
            "actual_orifice_m": None, "rated_flow_kg_s": None,
            "actual_supply_setpoint_Pa_abs": None, "unit_price_KRW": None,
            "VAT_included": None, "price_evidence": None,
            "stock_and_leadtime_evidence": None, "ownership_or_rental_status": None,
            "acceptance_state": "HOLD_EVIDENCE_AND_MATCHING_NOT_APPROVED_FOR_PURCHASE",
        })
    dump("procurement_acceptance_matrix.json", {
        "schema": "C8_selected_architecture_procurement_acceptance_v1",
        "unknown_numeric": "JSON null; CSV empty cell; never zero",
        "quote_or_purchase_sent": False,
        "no_zero_cost_assumption": True,
        "exact_injector_SKU": None, "exact_orifice_m": None,
        "full_system_cost_KRW": None, "budget_target_met": None,
        "rows": rows,
    })
    with (HERE / "procurement_acceptance_matrix.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)

    # Diagram is drawn as a technical schematic, not as an image edit.
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="1080" viewBox="0 0 1600 1080">',
           '<defs><marker id="arr" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 Z" fill="#164e63"/></marker><marker id="ctl" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto"><path d="M0,0 L7,3.5 L0,7 Z" fill="#7c3aed"/></marker></defs>',
           '<rect width="1600" height="1080" fill="#fff"/>',
           '<style>text{font-family:DejaVu Sans,Arial,sans-serif;fill:#172333}.title{font-size:29px;font-weight:bold}.sub{font-size:18px;fill:#475569}.head{font-size:17px;font-weight:bold}.body{font-size:15px}.small{font-size:14px}.gas{fill:none;stroke:#164e63;stroke-width:4;marker-end:url(#arr)}.control{fill:none;stroke:#7c3aed;stroke-width:2.5;stroke-dasharray:8 5;marker-end:url(#ctl)}.measure{fill:none;stroke:#2563eb;stroke-width:2;stroke-dasharray:5 5}</style>']

    def text(x: float, y: float, lines: list[str], cls: str = "body", lh: int = 25) -> None:
        for i, line in enumerate(lines):
            svg.append(f'<text x="{x}" y="{y+i*lh}" class="{cls}">{escape(line)}</text>')

    def box(x: int, y: int, w: int, h: int, title: str, lines: list[str], color: str = "#e8f3f7", stroke: str = "#164e63") -> None:
        svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{color}" stroke="{stroke}" stroke-width="2"/>')
        text(x+14, y+29, [title], "head")
        text(x+14, y+61, lines, "body", 24)

    text(40, 48, ["C8 integration concept: propane vapour / regulated continuous gas jet"], "title")
    text(40, 80, ["Functional architecture only. Exact component order, ratings, location and operating point require supplier + measured evidence."], "sub")
    text(40, 108, ["No operating fuel path through C7 P007/P008. No SKU, bore diameter or pressure setting is released by this drawing."], "sub")
    box(40, 170, 230, 166, "Certified source", ["Verified composition", "VAPOUR draw only", "Usable inventory +", "draw capacity at Tmin"])
    box(320, 170, 180, 166, "Manual isolation", ["Source valve may", "fulfil function", "after rating review"])
    box(550, 170, 240, 166, "LPG-vapour regulator", ["Supplier-defined stages", "Droop / lockup / relief", "Backpressure limits", "Outlet P/T measured"])
    box(840, 170, 230, 166, "Filter + metering", ["Compatible filter", "Calibrated consumption", "Reference state recorded", "Actual order per supplier"])
    box(1120, 170, 200, 166, "NC fuel shutoff", ["Power loss = close", "State feedback", "Closure / leakage test", "Residual volume known"])
    box(1370, 170, 190, 166, "Replaceable jet", ["Continuous gas flow", "Signed flow curve", "Bore = unknown", "New interface review"])
    for a, b in [(270,320),(500,550),(790,840),(1070,1120),(1320,1370)]:
        svg.append(f'<path d="M{a},248 H{b-5}" class="gas"/>')
    text(42, 365, ["All connecting hose, tube, fittings and seals: fuel / pressure / temperature rated; real lengths and trapped volume in the piping list."], "small")
    box(840, 415, 480, 152, "Reverse flow / flame assessment", ["Signed flow permits reversal if p_tip > p_fuel.", "Check valve and arrestor serve different functions.", "Match applicability, certification, dynamics and loss.", "No generic check valve or arrestor approval."], "#fff7ed", "#b45309")
    svg.append('<path d="M1220,336 V405" class="measure"/>')
    svg.append('<path d="M1465,336 V580 H1175 V595" class="gas"/>')
    box(1000, 600, 350, 182, "C7 engine / new interface", ["Mount / position requires review", "Read-only C7 gaspath reference", "Review blockage, heat and sealing", "Review mixing and acoustics", "P007/P008 remain capped"], "#f1f5f9", "#475569")
    svg.append('<rect x="1365" y="622" width="190" height="130" rx="8" fill="#f8fafc" stroke="#64748b" stroke-dasharray="7 5" stroke-width="2"/>')
    text(1378, 653, ["C7 P007 / P008"], "head")
    text(1378, 686, ["Sealed cold stub", "NO fuel connection", "NO cap conversion"], "small", 22)
    box(40, 445, 330, 165, "Stop / power / control chain", ["Independent de-energized closure", "Fault latch + manual reset", "Feedback and event record", "Limits tied to real component data"], "#f3e8ff", "#7c3aed")
    svg.append('<path d="M370,478 H420 V390 H1220 V342" class="control"/>')
    box(40, 665, 330, 145, "Matched ignition assembly", ["Driver + cable + ground + plug", "Separate reviewed boss / reach", "No selected gap, energy or port yet"], "#f3e8ff", "#7c3aed")
    svg.append('<path d="M370,738 H988" class="control"/>')
    text(490, 725, ["Separate ignition interface review"], "small")
    box(425, 810, 1125, 145, "Synchronized measurement + calibrated checks", ["Fuel P/T + gas-tip pressure | engine pressures + bidirectional mouth state | gas and metal temperatures", "Fuel consumption + independent inventory check | mounted thrust with hose-force correction | sound / event DAQ", "Common timebase, transfer functions and uncertainty. Equilibrium/feed calculations do not prove self-sustain or 600 s."], "#eff6ff", "#2563eb")
    svg.append('<path d="M680,336 V795" class="measure"/>')
    svg.append('<path d="M1175,782 V803" class="measure"/>')
    text(40, 1000, ["Scope boundary: technical concept, not a pressure-system construction drawing or a hot-test operating procedure."], "sub")
    text(40, 1032, ["Procurement matrix includes source, regulation, isolation, filter/lines, metering, ignition, supports, controls, instruments and site."], "sub")
    svg.append('</svg>')
    english_svg = "\n".join(svg) + "\n"
    (HERE / "architecture.svg").write_text(english_svg)
    translations = {
        "C8 integration concept: propane vapour / regulated continuous gas jet": "C8 연료계 통합 개념: 기상 프로판·조압·연속 제트 우선 후보",
        "Functional architecture only. Exact component order, ratings, location and operating point require supplier + measured evidence.": "기능 구성도. 실제 부품의 정격·배치·설정은 제조사 자료와 운전점 계측으로 확정한다.",
        "No operating fuel path through C7 P007/P008. No SKU, bore diameter or pressure setting is released by this drawing.": "기존 밀봉 스텁은 보존한다. 별도 운전 인터페이스와 유량 교정으로 분사기 상세를 연결한다.",
        "Certified source": "인증 연료 공급원",
        "Verified composition": "실제 조성 확인",
        "VAPOUR draw only": "기상 취출",
        "Usable inventory +": "사용 가능 재고와",
        "draw capacity at Tmin": "최저온도 인출능력",
        "Manual isolation": "수동 격리",
        "Source valve may": "공급원 밸브의",
        "fulfil function": "기능 충족 여부를",
        "after rating review": "정격 자료로 확인",
        "LPG-vapour regulator": "LPG 기상용 조압기",
        "Supplier-defined stages": "단계 수는 제조사 기준",
        "Droop / lockup / relief": "유량별 압력·잠금·릴리프",
        "Backpressure limits": "허용 후압 확인",
        "Outlet P/T measured": "출구 압력·온도 계측",
        "Filter + metering": "필터와 소비량 계량",
        "Compatible filter": "연료 적합 필터",
        "Calibrated consumption": "교정된 소비량 계량",
        "Reference state recorded": "기준 상태 명시",
        "Actual order per supplier": "배열은 제조사 기준",
        "NC fuel shutoff": "무전원 닫힘 차단",
        "Power loss = close": "정전 시 닫힘",
        "State feedback": "실제 상태 피드백",
        "Closure / leakage test": "폐쇄·누설 확인",
        "Residual volume known": "하류 잔류량 확인",
        "Replaceable jet": "교체형 단일 제트",
        "Continuous gas flow": "연속 기체 공급",
        "Signed flow curve": "부호 있는 유량 교정",
        "Bore = unknown": "구멍 크기 미정",
        "New interface review": "새 인터페이스 심사",
        "All connecting hose, tube, fittings and seals: fuel / pressure / temperature rated; real lengths and trapped volume in the piping list.": "호스·튜브·피팅·실은 실제 연료·압력·온도에 적합한 정격품. 배관표에 실제 길이와 잔류체적을 기록한다.",
        "Reverse flow / flame assessment": "역류·화염 전파의 적용성 판단",
        "Signed flow permits reversal if p_tip > p_fuel.": "팁 압력이 연료 압력보다 높으면 역류할 수 있다.",
        "Check valve and arrestor serve different functions.": "체크밸브와 화염방지기의 기능은 서로 다르다.",
        "Match applicability, certification, dynamics and loss.": "적용성·인증·동특성·압력손실을 실제 조건에 연결한다.",
        "No generic check valve or arrestor approval.": "필요한 기능과 실제 부품의 허용 범위를 대조한다.",
        "C7 engine / new interface": "C7 엔진과 새 운전 인터페이스",
        "Mount / position requires review": "장착·위치는 실제 부품으로 심사",
        "Read-only C7 gaspath reference": "읽기 전용 C7 주유로 기준",
        "Review blockage, heat and sealing": "유로 방해·열·밀봉 영향 확인",
        "Review mixing and acoustics": "혼합·음향 영향 확인",
        "P007/P008 remain capped": "기존 밀봉 스텁 보존",
        "C7 P007 / P008": "P007 / P008 보존",
        "Sealed cold stub": "기존 밀봉 스텁",
        "NO fuel connection": "냉간 서비스 유지",
        "NO cap conversion": "새 연료계와 분리",
        "Stop / power / control chain": "독립 정지·전원·제어",
        "Independent de-energized closure": "독립적인 무전원 닫힘 경로",
        "Fault latch + manual reset": "고장 유지와 수동 복귀",
        "Feedback and event record": "피드백과 이벤트 기록",
        "Limits tied to real component data": "한계값은 실제 부품 자료에 연결",
        "Matched ignition assembly": "적합한 점화 조립체",
        "Driver + cable + ground + plug": "드라이버·케이블·접지·플러그",
        "Separate reviewed boss / reach": "별도 보스·돌출량 심사",
        "No selected gap, energy or port yet": "전기 사양·간극·포트 상세는 미정",
        "Separate ignition interface review": "독립 점화 인터페이스 심사",
        "Synchronized measurement + calibrated checks": "공통 시간축 계측과 교정된 확인",
        "Fuel P/T + gas-tip pressure | engine pressures + bidirectional mouth state | gas and metal temperatures": "연료 압력·온도와 팁 후압 | 엔진 압력과 양 개구의 유동 부호·상태 | 가스·금속 온도",
        "Fuel consumption + independent inventory check | mounted thrust with hose-force correction | sound / event DAQ": "연료 소비량과 독립 재고 확인 | 호스 반력을 보정한 실조립 추력 | 소리·이벤트·데이터 수집",
        "Common timebase, transfer functions and uncertainty. Equilibrium/feed calculations do not prove self-sustain or 600 s.": "공통 시간축·전달함수·불확실성 기록. 자율 연소와600초 유지 성능은 실제 엔진 검증으로 확인한다.",
        "Scope boundary: technical concept, not a pressure-system construction drawing or a hot-test operating procedure.": "판정 범위: 연료계의 기능 통합 개념. 실제 부품·가공·운전 설정의 승인과 구별한다.",
        "Procurement matrix includes source, regulation, isolation, filter/lines, metering, ignition, supports, controls, instruments and site.": "전체 조달 범위: 공급원·조압·차단·필터/배관·계량·점화·지지·제어·계측·시험 장소.",
    }
    korean_svg = english_svg.replace("DejaVu Sans,Arial,sans-serif", "Noto Sans CJK KR,DejaVu Sans,sans-serif")
    for source, target in translations.items():
        korean_svg = korean_svg.replace(escape(source), escape(target))
    (HERE / "architecture_KO.svg").write_text(korean_svg)
    dump("asset_build_receipt.json", {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "generator": str(Path(__file__).name),
        "criteria_sha256": sha(HERE / "decision_criteria.json"),
        "generated": {p: sha(HERE / p) for p in ["selection_inputs.json", "procurement_acceptance_matrix.json", "procurement_acceptance_matrix.csv", "architecture.svg", "architecture_KO.svg"]},
        "procurement_row_count": len(rows),
        "all_unit_prices_unknown": all(r["unit_price_KRW"] is None for r in rows),
        "all_SKUs_unknown": all(r["exact_SKU"] is None for r in rows),
        "pressure_system_or_engine_sized": False,
    })
    print(json.dumps({"generated_rows": len(rows), "full_system_cost_KRW": None, "budget_target_met": None}, ensure_ascii=False))


if __name__ == "__main__":
    main()
