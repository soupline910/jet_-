#!/usr/bin/env python3
"""Rebuild D source snapshots and review tables without network or solver work.

This validates documentary traceability and arithmetic, not an LPG assembly.
All writes remain within 04_connections. C9 evidence is copied, never edited.
"""
from __future__ import annotations

import csv
import argparse
import hashlib
import json
import pathlib
import re
import shutil

HERE = pathlib.Path(__file__).resolve().parent
C9 = HERE.parent.parent / "C9_Component_Selection"
DATE = "2026-10-31"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def content_text(path):
    raw = json.loads(path.read_text(encoding="utf-8"))
    assert not raw.get("isError"), f"Error response cannot supply evidence: {path}"
    return "\n".join(c["text"] for c in raw.get("content", []) if c.get("type") == "text")


def page_for_url(path, url):
    """Split only connector document headers, never repeated in-page headings."""
    text = content_text(path)
    matches = list(re.finditer(r"^# [^\n]+\nURL: ([^\n]+)\n", text, re.M))
    hits = [(i, m) for i, m in enumerate(matches) if m.group(1) == url]
    assert len(hits) == 1, (path.name, url, len(hits))
    i, match = hits[0]
    stop = matches[i + 1].start() if i + 1 < len(matches) else len(text)
    return text[match.start():stop].rstrip() + "\n"


# Sections identify the evidence actually used. A title/URL is not SKU approval.
SPECS = [
    ("D01", "GOK PS10bar medium-pressure hose manual, 04 40050d / 06.2022",
     "gok_current_hose_manual_full_fetch.json",
     "https://www.gok.de/media/6c/dc/e1/1779113652/0440050_schl10_DE_EN_FR_ES_NL_IT_DA_NO_SV_FI_RU_HR_SL_SK_PL_HU.pdf?ts=1779113652",
     ["INTENDED USE / LPG gas phase", "Non-intended use: liquid phase and unregulated cylinder-direct connection", "CONNECTIONS / ASSEMBLY / hose tag", "TECHNICAL DATA: rubber TS -30..+70 C; PS10bar"],
     "Rubber-hose family manual. Match exact0450200 delivered tag/material/end fittings; no installed hot/pressure-wave qualification. Extraction is multilingual and column-interleaved."),
    ("D02", "GOK: Which connections and adapters can you find in an LPG system?",
     "gok_adapters_fetch.json",
     "https://www.gok-blog.de/en/which-connections-and-adapters-can-you-find-in-an-lpg-system/",
     ["Ball-cone connector: internal taper/coupling nut; all1/4,3/8,1/2 LPG ball-cone connections LH"],
     "Connection-family explanation only; no exact cone angle/radius, seal drawing or approval of0154216+0450200. Connector publication metadata2017-05-02 differs from visible15June2026 date; retrieval date governs snapshot age."),
    ("D03", "GOK adapter family /1404000 landing page",
     "gok_adapters_fetch.json",
     "https://www.gok.de/en/Adapter-1404000?cat=8b34ecb665f9f4c1eda9c6b7c27ef163",
     ["Male thread x pipe socket table: G3/8LH M to8mm/12mm socket", "Exact-SKU search supplement:1404000 adjacent to G1/4LH-KN, not assigned to3/8"],
     "Exact3/8LH variant SKU was not recovered. URL suffix cannot be assigned to every family row. No valve-side compression/seat path selected."),
    ("D04", "Swagelok Pipe Fittings MS-01-147 revT",
     "swagelok_catalog_en_fetch.json",
     "https://www.swagelok.com/downloads/webcatalogs/en/MS-01-147.pdf",
     ["Pipe Thread Sealants / Temperature Ratings / Gasket,O-ring Materials", "Pressure ratings: ASME B31.3 at ambient temperature", "Female NPT to Male ISO Parallel(RS): -6-A-6RS row", "Adapter Gaskets: RS/RSD and stainless-outer-ring option", "Reducing Bushings Male to Female NPT: -6-RB-2 row"],
     "Ambient316SS ratings5800psig(400bar) and9200psig(633bar) are fitting data, not hot LPG system ratings.537C is body material maximum; RS-FKM -15..204C and sealant can limit assembly. Specific Bürkert counterface remains unknown."),
    ("D05", "Swagelok SS-6-A-6RS exact adapter",
     "swagelok_adapter_exact_success_fetch.json",
     "https://products.swagelok.com/en/c/straights/p/SS-6-A-6RS",
     ["Specifications:316SS;3/8 femaleNPT x3/8 maleISOparallel; straight shoulder"],
     "Exact thread and shoulder identified; not evidence of compatible322103 spotface, propane-qualified assembled seal, landed price or cyclic rating."),
    ("D06", "Swagelok SS-6-RS-2V exact gasket",
     "swagelok_adapter_gasket_fetch.json",
     "https://products.swagelok.com/en/c/gaskets/p/SS-6-RS-2V",
     ["Specifications:3/8ISOparallel(RS), stainless outer/FKM inner ring"],
     "Numeric temperature interval comes from D04 RS-FKM family, not an independent Burkert interface approval. Actual fuel, compression and counterface need confirmation."),
    ("D07", "Swagelok SS-6-RB-2 exact reducing bushing",
     "swagelok_adapter_gasket_fetch.json",
     "https://products.swagelok.com/en/c/straights/p/SS-6-RB-2",
     ["Specifications:316SS;3/8maleNPT x1/8femaleNPT"],
     "Standard thread/material identification; sealant, assembly procedure, fuel compatibility and hot/cyclic rating remain unclosed."),
    ("D08", "Swagelok Thread and End Connection Identification Guide MS-13-77 revH",
     "thread_guide_fetch_fetch.json",
     "https://www.swagelok.com/downloads/webcatalogs/en/ms-13-77.pdf",
     ["Thread versus end-connection standards / seal area", "Thread identification reference tables: ISO228/1 3/8 19TPI; NPT1/8-27 and3/8-18", "End connections using ISO228/1 threads; seal configurations"],
     "Identification values are expressly not inspection criteria. Standard pitch/geometry mapping is not an as-built measurement or proof of a particular seal."),
    ("D09", "Swagelok SS-2MG4 exact medium-flow metering valve",
     "alternative_metering_fetch.json",
     "https://products.swagelok.com/en/c/straight-pattern-medium-flow/p/SS-2MG4",
     ["Specifications:316SS;1/8FNPT both ends;Cvmax0.03;-23..204C;price requires login"],
     "Exact numeric temperature and ports are clearer than TypeB hot-temperature data. Explicit exact-propane scope, real gas calibration, demand coverage, dynamic qualification and landed price were not recovered."),
    ("D10", "Swagelok Metering Valves S,M,31 series MS-01-142",
     "alternative_metering_fetch.json",
     "https://www.swagelok.com/downloads/webcatalogs/EN/MS-01-142.pdf",
     ["S/M pressure-temperature ratings and downstream adjustment footnote", "Materials/options: standard stainless Mseries FKM", "Testing: nitrogen1000psig shell test", "Flow Data at70F(20C): Mseries maximumCv0.03; shutoffService No"],
     "1000psig(68.9bar) is Mseries family rating, with500psig(34.4bar) downstream limit while adjusting. Interleaved tables retained; air flow is not a propane curve or calibrated delivered unit. Not a shutoff device."),
    ("D11", "RIEGLER155103/BE.20.4,5 propane burner insert",
     "alternative_metering_fetch.json",
     "https://www.riegler.de/media/catalog/product/pdf/c0/155103/155103_e.pdf",
     ["Technical data:155103,BE.20.4,5;propane;1.5bar maximum;0.05kg/h;M20x1.0IT"],
     "Single nominal consumption without pressure/temperature curve. No hot assembly temperature, seat/seal drawing, pulse data or Korean landed price. Datasheet date05.01.2026."),
]


def snapshot_sources():
    pages = HERE / "evidence/pages"
    inherited = HERE / "evidence/inherited_raw"
    pages.mkdir(parents=True, exist_ok=True)
    inherited.mkdir(parents=True, exist_ok=True)
    sources = []
    for sid, title, filename, url, sections, limitations in SPECS:
        raw = HERE / "evidence/raw" / filename
        page = pages / f"{sid}.md"
        page.write_text(page_for_url(raw, url), encoding="utf-8")
        entry = dict(source_id=sid, title=title, url=url, source_type="manufacturer",
                     source_sections=sections, retrieved_date_utc=DATE,
                     exact_retrieval_time_utc=None, original_document_bytes_downloaded=False,
                     page_text=str(page.relative_to(HERE)), page_text_sha256=sha(page),
                     raw_tool_response=str(raw.relative_to(HERE)), raw_tool_response_sha256=sha(raw),
                     limitations=limitations)
        if sid == "D03":
            support = HERE / "evidence/raw/gok_exact_transition_search.json"
            entry["supporting_raw_responses"] = [{"path": str(support.relative_to(HERE)),
                                                   "sha256": sha(support),
                                                   "kind": "search highlights, not full page"}]
        sources.append(entry)

    supply_root = C9 / "02_supply_hardware"
    supply_sources = json.loads((supply_root / "source_ledger.json").read_text())
    for old in supply_sources:
        if old["source_id"] not in {"H03", "H04", "H05", "H06", "H07", "H11", "H12", "H13", "H14", "H15"}:
            continue
        page = supply_root / old["page_archive"]
        assert sha(page) == old["page_text_sha256"], old["source_id"]
        raw = supply_root / old["raw_archive"]
        raw_copy = inherited / ("supply_" + raw.name)
        page_copy = pages / ("C9_" + old["source_id"] + ".md")
        shutil.copyfile(page, page_copy)
        shutil.copyfile(raw, raw_copy)
        entry = dict(source_id="C9_" + old["source_id"], title=old["title"], url=old["url"],
                     source_type=old["source_type"], source_sections=[old["locator"]],
                     retrieved_date_utc=old["retrieved_date_utc"],
                     copied_into_C10_date_utc=DATE, original_document_bytes_downloaded=False,
                     page_text=str(page_copy.relative_to(HERE)), page_text_sha256=sha(page_copy),
                     raw_tool_response=str(raw_copy.relative_to(HERE)), raw_tool_response_sha256=sha(raw_copy),
                     inherited_from=str(page.relative_to(HERE.parent.parent.parent)),
                     limitations=old["limitations"])
        sources.append(entry)

    injector_root = C9 / "01_injector_catalog"
    injector_sources = json.loads((injector_root / "SOURCE_LEDGER.json").read_text())["sources"]
    for old in injector_sources:
        if old["source_id"] not in {"B02", "B03", "B05", "G01", "P02", "P03", "P04"}:
            continue
        page = injector_root / old["page_text"]
        raw = injector_root / old["raw_tool_response"]
        assert sha(page) == old["page_text_sha256"], old["source_id"]
        assert sha(raw) == old["raw_tool_response_sha256"], old["source_id"]
        page_copy = pages / ("C9_" + old["source_id"] + ".md")
        raw_copy = inherited / ("injector_" + raw.name)
        shutil.copyfile(page, page_copy)
        shutil.copyfile(raw, raw_copy)
        sources.append(dict(source_id="C9_" + old["source_id"], title=old["source_id"] + " O'Keefe inherited evidence",
                            url=old["url"], source_type=old["source_role"],
                            source_sections=old["source_sections"],
                            retrieved_date_utc=old["retrieved_utc"][:10], retrieved_utc=old["retrieved_utc"],
                            copied_into_C10_date_utc=DATE, original_document_bytes_downloaded=False,
                            page_text=str(page_copy.relative_to(HERE)), page_text_sha256=sha(page_copy),
                            raw_tool_response=str(raw_copy.relative_to(HERE)), raw_tool_response_sha256=sha(raw_copy),
                            inherited_from=str(page.relative_to(HERE.parent.parent.parent)),
                            limitations=old.get("limitations", "Inherited cold catalog evidence; not hot/cyclic assembled-system approval.")))
    project = HERE / "evidence/project"
    project.mkdir(parents=True, exist_ok=True)
    project_artifacts = []
    for source, target in [(C9 / "REPORT_KO.md", "C9_REPORT_KO.md"),
                           (HERE.parent / "00_basis/TEAM_TASK_KO.md", "TEAM_TASK_KO.md"),
                           (HERE.parent / "00_basis/common_parameters.json", "common_parameters.json")]:
        copied = project / target
        shutil.copyfile(source, copied)
        project_artifacts.append(dict(path=str(copied.relative_to(HERE)), sha256=sha(copied),
                                      source_path=str(source.relative_to(HERE.parent.parent.parent)),
                                      type="internal project artifact, not manufacturer evidence"))
    inventory = []
    for raw in sorted((HERE / "evidence/raw").glob("*.json")):
        value = json.loads(raw.read_text())
        inventory.append(dict(path=str(raw.relative_to(HERE)), sha256=sha(raw), bytes=raw.stat().st_size,
                              error_response=bool(value.get("isError")),
                              used_by_source_ids=[s["source_id"] for s in sources if s["raw_tool_response"] == str(raw.relative_to(HERE))],
                              note="Preserved search/fetch response. Error responses are excluded from factual evidence."))
    write_json(HERE / "source_response_inventory.json", inventory)
    ledger = dict(schema="C10_D_source_ledger_v1", generated_date_utc=DATE,
                  hash_scope="SHA256 of preserved connector-response JSON and extracted text. Not original publisher HTML/PDF bytes and not independent authentication of publication.",
                  network_method="Existing Exa connector responses only; restricted network retained, no network bypass. No new network request in this resumed build.",
                  project_artifacts=project_artifacts, sources=sources)
    write_json(HERE / "source_ledger.json", ledger)
    return ledger


def write_csv(path, rows, fields):
    with path.open("w", encoding="utf-8-sig", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(row.get(k), ensure_ascii=False) if isinstance(row.get(k), (list, dict)) else row.get(k) for k in fields})


def build_tables(data):
    components = data["components"]
    rows = []
    for c in components:
        pressure = {k: v for k, v in c.items() if "pressure" in k or k == "outlet_nominal_bar"}
        temperature = {k: v for k, v in c.items() if "temperature" in k or k == "ambient_maximum_C"}
        rows.append(dict(component_id=c["id"], manufacturer=c["manufacturer"], sku=c["sku"],
                         role=c["role"], ports=c.get("ports", []),
                         pressure_evidence=pressure, temperature_evidence=temperature,
                         LPG_evidence=c.get("LPG_evidence"), dynamic_evidence=c.get("dynamic_evidence"),
                         selection=c["selection"], landed_price_KRW=c["landed_price_KRW"],
                         source_ids=c["source_ids"]))
    write_csv(HERE / "component_matrix.csv", rows, list(rows[0]))
    write_csv(HERE / "joint_matrix.csv", data["interfaces"], ["id", "from", "to", "status", "reason", "needed", "source_ids"])
    port_rows = []
    for c in components:
        for p in c.get("ports", []):
            t = data["threads"].get(p.get("thread_ref"), {})
            port_rows.append(dict(component_id=c["id"], sku=c["sku"], port=p["id"],
                                  thread=p.get("designation", t.get("designation")),
                                  sex=p.get("sex", t.get("sex")),
                                  direction=t.get("direction"),
                                  pitch_mm=p.get("pitch_mm", t.get("pitch_mm", t.get("pitch_mm_if_14TPI"))),
                                  seat=p.get("seat", t.get("seat")), seal=p.get("seal", t.get("seal", t.get("seal_principle"))),
                                  evidence_scope="Catalog/standard mapping; no as-built measurement",
                                  source_ids=sorted(set(c["source_ids"] + t.get("source_ids", [])))))
    write_csv(HERE / "port_matrix.csv", port_rows, list(port_rows[0]))


def build_bom(data):
    rows = []
    reference_ids = {"C_ACTUAL", "R_GOK", "H_GOK", "V_BURKERT", "A_RS", "G_RS", "A_RB", "B28", "B39", "B55"}
    for c in data["components"]:
        rows.append(dict(id=c["id"], role=c["role"], manufacturer=c["manufacturer"], sku=c["sku"],
                         path="C9 broad-range cold calibration reference" if c["id"] in reference_ids else "alternative comparison; do not sum into reference chain",
                         indicative_quantity=1,
                         quantity_is_final=False,
                         installed_note="Only one B-series restrictor installed at a time;3-SKU kit is a reference calibration set" if c["id"] in {"B28", "B39", "B55"} else "Candidate; incomplete connection chain",
                         display_price=c.get("display_price"),
                         historical_Korean_display_KRW=c.get("korean_display_price_ex_VAT_KRW"),
                         landed_unit_price_KRW=c["landed_price_KRW"],
                         extended_landed_price_KRW=None,
                         selection=c["selection"], source_ids=c["source_ids"]))
    missing = [
        ("U01", "Actual cylinder-valve to GOK inlet adapter/assembly, if any"),
        ("U02", "Hose G3/8LH ball-cone male counterpart and complete valve-inlet transition"),
        ("U03", "Valve-port approved seals/counterface and exact NPT LPG-compatible sealant"),
        ("U04", "Post-meter tube, unions, cold block and separate qualified hot lance/mount"),
        ("U05", "Pressure protection for regulator failure/lock-up and actual reverse pressure; exact configuration unresolved"),
        ("U06", "Required filter/protection, ignition/electrical supply and control components"),
        ("U07", "Fuel, actual container, transport, taxes, fabrication and assembly"),
        ("U08", "Calibrated measurement, gas-flow/thermal/interface qualification and support hardware"),
    ]
    for rid, role in missing:
        rows.append(dict(id=rid, role=role, manufacturer=None, sku=None, path="required scope not fully selected",
                         indicative_quantity=None, quantity_is_final=False, installed_note="No zero-cost assumption",
                         display_price=None, historical_Korean_display_KRW=None, landed_unit_price_KRW=None,
                         extended_landed_price_KRW=None, selection="MISSING_DESIGN_OR_QUOTE", source_ids=[]))
    bom = dict(schema="C10_D_conditional_procurement_v1", budget_target_KRW=500000,
               status="INCOMPLETE_CANDIDATE_BOM_NOT_ASSEMBLY_OR_PURCHASE_RELEASE", engine_mass_optimization=False,
               complete_total_KRW=None, budget_pass=None,
               missing_costs_are_zero=False, currency_conversion_applied=False,
               historical_reference_only={
                   "C9_three_TypeB_display_sum": {"value": 77.85, "currency": "$ symbol;ISOcurrency not established", "Korean_landed_cost": None},
                   "GOK0154216_display": {"value": 69.90, "currency": "EUR", "includes": "German19%VAT", "excludes": "shipping and verified Korean landed charges", "Korean_landed_cost": None},
                   "DK305_display_ex_VAT_KRW": 39100,
                   "DK305_10pctVAT_plus3000_basic_shipping_arithmetic_KRW": 46010,
                   "C9_mixed_plan_3kg_example_partial_KRW": 492236,
                   "C9_mixed_plan_12L_5kg_example_partial_KRW": 523586,
                   "examples_are_actual_quote_or_proven_lower_bound": False,
                   "source_artifact": "C9_Component_Selection/REPORT_KO.md and02_supply_hardware sourcesC9_H07,C9_H13,C9_H15",
                   "source_report_sha256": sha(C9 / "REPORT_KO.md"),
                   "not_included_in_examples": "restrictor,fuel,cylinder delivery,shutoff,filter,hose,adapters,measurement/calibration,hot interface,ignition,power,test/support costs"},
               rows=rows)
    write_json(HERE / "candidate_bom.json", bom)
    write_csv(HERE / "candidate_bom.csv", rows, list(rows[0]))
    return bom


def verify(data, ledger, bom):
    checks = []
    def add(name, result, detail):
        checks.append(dict(name=name, passed=bool(result), detail=detail))
    known = {s["source_id"] for s in ledger["sources"]}
    refs = []
    for collection in (data["threads"].values(), data["components"], data["interfaces"]):
        for item in collection:
            refs.extend(item.get("source_ids", []))
    add("All connection evidence references resolve", set(refs) <= known, sorted(set(refs) - known))
    for s in ledger["sources"]:
        add(s["source_id"] + " source snapshot hashes", sha(HERE / s["page_text"]) == s["page_text_sha256"] and sha(HERE / s["raw_tool_response"]) == s["raw_tool_response_sha256"], "Local response/extraction integrity only")
        for extra in s.get("supporting_raw_responses", []):
            add(s["source_id"] + " supplementary response hash", sha(HERE / extra["path"]) == extra["sha256"], extra["kind"])
    for item in ledger.get("project_artifacts", []):
        add(item["path"] + " project snapshot hash", sha(HERE / item["path"]) == item["sha256"], item["type"])
    add("Pressure and thermal full-chain qualification remain unclaimed", data.get("system_pressure_qualified") is False and data.get("hot_assembly_qualified") is False, "Missing exact seals, protections, actual pressure/T and hot interface")
    add("Actual demand and backpressure remain unknown", data["actual_required_fuel_kg_s"] is None and data["actual_chamber_pressure_trace"] is None, "No CAD inference of actual measured demand")
    add("All landed component costs remain null", all(c["landed_price_KRW"] is None for c in data["components"]), "Historical foreign/seller display prices remain separately labelled")
    add("No complete budget pass from unknown costs", bom["complete_total_KRW"] is None and bom["budget_pass"] is None and not bom["missing_costs_are_zero"], "50만원 target cannot be judged with incomplete quote")
    add("No qualified chain asserted", not data["full_chain_documentary_fit"] and not data["full_chain_assembled_and_tested"], "Exact adapter SKU identification is not whole-chain approval")
    add("NPT and G pitches preserved", abs(data["threads"]["G3_8_LH"]["pitch_mm"] - 25.4 / 19) < 1e-12 and abs(data["threads"]["NPT3_8"]["pitch_mm"] - 25.4 / 18) < 1e-12 and abs(data["threads"]["NPT1_8"]["pitch_mm"] - 25.4 / 27) < 1e-12, "25.4/TPI; nominal identification, not inspection tolerance")
    alt = next(c for c in data["components"] if c["id"] == "M_ALT")
    add("Metering alternative does not replace shutoff", alt["shutoff_rated"] is False, "Swagelok Mseries No shutoff service")
    add("DK305 seller-price arithmetic", 39100 * 1.1 + 3000 == 46010, "Historical arithmetic, not landed quote")
    status = dict(scope="Author documentary/reproduction checks; not independent technical review, gas test or assembly qualification", status="PASS" if all(c["passed"] for c in checks) else "FAIL", checks=checks)
    write_json(HERE / "verification.json", status)
    assert status["status"] == "PASS", status
    return status


def build_manifest():
    rows = []
    for f in sorted(HERE.rglob("*")):
        if f.is_file() and f.name != "artifact_manifest.json" and "__pycache__" not in f.parts:
            rows.append(dict(path=str(f.relative_to(HERE)), bytes=f.stat().st_size, sha256=sha(f)))
    write_json(HERE / "artifact_manifest.json", dict(schema="C10_D_artifacts_v1", files=rows))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify-only", action="store_true", help="Check preserved C10 evidence without C9 originals")
    args = parser.parse_args()
    data = json.loads((HERE / "connections.json").read_text())
    if args.verify_only:
        ledger = json.loads((HERE / "source_ledger.json").read_text())
        bom = json.loads((HERE / "candidate_bom.json").read_text())
        status = verify(data, ledger, bom)
        print(json.dumps(dict(status=status["status"], checks=len(status["checks"]), mode="C10 preserved evidence only"), ensure_ascii=False))
        return
    ledger = snapshot_sources()
    build_tables(data)
    bom = build_bom(data)
    status = verify(data, ledger, bom)
    build_manifest()
    print(json.dumps(dict(status=status["status"], source_count=len(ledger["sources"]), component_count=len(data["components"]), joint_count=len(data["interfaces"]), checks=len(status["checks"])), ensure_ascii=False))


if __name__ == "__main__":
    main()
