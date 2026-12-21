#!/usr/bin/env python3
"""Build hashes/locators for the preserved connector evidence. Offline, stdlib only."""
from pathlib import Path
import hashlib, json
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent
SOURCES = [
 ("I01","O'Keefe B-60-SS current catalog product","https://catalog.okeefecontrols.com/item/precision-metal-orifices-npt-connections/precision-metal-orifices-npt-hex-nipple/b-60-ss","okeefe_b60","Exa web_fetch_exa",["## Air Flow Notes","## Maximum Operating Pressure","## Air Flow at Pressure - Standard Liters Per Minute (SLPM)","## Flow Data Status"],"Generic published air curve; not an individual delivered-unit certificate. Temperature, fuel approval and max differential/reverse pressure not given."),
 ("I02","O'Keefe Gas Flow Technical Data","https://www.okeefecontrols.com/wp-content/uploads/TechBrief-GAS-FLOW-5.18.19.pdf","okeefe_gas","Firecrawl scrape maxAge0; independent web PDF parser",["##### SPECIFIC GRAVITY","# Gas Flow Measurement","## Metal Orifice Air Flow"],"6-page PDF text extraction, not original PDF bytes. Filename2019, technical copyright2021 and chart copyright2003 coexist. Rotameter p3 says14.7psig; standard conditions elsewhere say14.7psia. Preserve inconsistency; disputed sentence excluded."),
 ("I03","O'Keefe Precision Orifices","https://www.okeefecontrols.com/precision-orifices/","okeefe_products","Firecrawl scrape maxAge0",["## **Precision Metal Orifices**","## Standard Conditions in Flow Measurement"],"General product and standard-condition descriptions; not a fuel-specific thermal qualification."),
 ("I04","O'Keefe NPT Hex Nipple catalog price page4","https://catalog.okeefecontrols.com/viewitems/precision-metal-orifices-npt-connections/precision-metal-orifices-npt-hex-nipple?pagenum=4&pagesize=25","okeefe_price","Exa web_fetch_exa",["| B-60-SS |","| B-60-BR |"],"Listed price label only. Currency code, MOQ, stock, calibration surcharge, Korea shipping/tax and quote validity unconfirmed. No current stock or purchase release."),
 ("I05","STAG AC W031 STD official product","https://mystag.pl/en/product/stag-ac-w031-std/","stag_w031","Exa web_fetch_exa",["### Gas injector","### Technical materials","| Operating pressure"],"LPG/CNG stated. Pressure basis and maximum-flow reference state/test gas not stated. Automotive application does not qualify pulsejet heat/backpressure."),
 ("I06","AC W031 STD/BFC official manual","https://mystag.pl/wp-content/uploads/2026/06/M6M-0219-EAC_20-03-2025-INSTRUKCJA-WTRYSKIWACZA-AC-W031-i-AC-W031-BFC-EAC_PL-EN-RU-ES.pdf","stag_manual","Exa web_fetch_exa",["| Technical parameters","Installation:"],"Manual filename dated20-03-2025 hosted under2026/06; no newly measured2026 performance inferred. STD vsBFC and nominal12V vsproduct12-16V kept distinct."),
 ("I07","Danfoss Oil Nozzles EH/ES data sheet","https://assets.danfoss.com/documents/516894/AI000086447539en-010301.pdf","danfoss_ehes","Exa web_fetch_exa",["### Description","Identification","| OFTEC specification point","| Reference specification point","#### Dimensions & weights"],"Kerosene qualification only.7bar and8bar rating bases have different viscosity/density. Thread drawing and temperature rating not closed in extraction."),
 ("I08","Danfoss030F6312 design-center product","https://designcenter.danfoss.com/products/climate-solutions-for-heating/burner-components/oil-nozzles/eh-es/p/030F6312","danfoss_030f6312","Exa web_fetch_exa",["### Product specifications","| LE anti-drip valve","| Reference point","| Specification point"],"Comparison SKU only. Ethanol compatibility, price, stock and maximum thermal/pressure envelope not verified. CapacityL/h0.00 displayed is a database field and is not used as physical zero flow."),
 ("I09","Delavan Combustion Nozzles & Accessories brochure","https://delavan.fr/wp-content/uploads/2025/02/020425-Combustion-Brochure-Master.pdf","delavan_brochure","Firecrawl scrape maxAge0",["#### SNA","| Siphon Nozzle Capacity Chart","| 30609-005","***30609","***30610"],"29-page PDF text extraction. SNA is extracted page-segment17; physical printed page was not visually verified. SNA chart test-liquid properties, CFM reference, SMD and backpressure map unspecified."),
 ("I10","Delavan SNA official product","https://delavan.com/products/sna-nozzle/","delavan_sna","Firecrawl scrape maxAge0",["# SNA","The Siphon Type","- The air compressor"],"Qualitative spray and minimum10% compressor margin; no numerical droplet-size/thermal/fuel compatibility guarantee."),
 ("I11","Bosch NGI2 natural-gas injector","https://www.bosch-mobility.com/en/solutions/valves/natural-gas-injector/","bosch_ngi","Firecrawl scrape maxAge0",["### Technical data","#### Rail pressure","#### Gaseous fuels"],"Natural gas only, not LPG. Rail pressure explicitlyabsolute; CH4 massflow7.7kg/h reference conditions not stated. Excluded as propane SKU."),
 ("I12","AMAL atmospheric injectors manufacturer technical page","https://amalcarb.co.uk/technical/amal-atmospheric-injectors","amal","Exa web_fetch_exa",["### Burner Systems","### Propane and butane injectors","### Injector selection"],"Calibrated LPG burner mixer with choke/venturi; not a C7 drop-in jet. Full table is images absent from text; no image-table numbers inferred."),
 ("I13","Danfoss current oil-nozzles category","https://www.danfoss.com/en/products/dhs/spray-and-burner-technologies/premium-fuel-burner-components-for-residential-heating-systems/oil-nozzles/","danfoss_oil","Firecrawl scrape maxAge0",["# Oil nozzles","We produce nozzles"],"Manufacturer family/product existence; not all catalog families share one reference rating.")
]

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

entries=[]
for sid,title,url,stem,method,needles,limits in SOURCES:
    textfile=ROOT/"evidence"/"pages"/(stem+".md")
    rawfile=ROOT/"evidence"/"raw"/(stem+".json")
    if not textfile.is_file() or not rawfile.is_file():
        raise SystemExit("Missing source evidence:"+stem)
    lines=textfile.read_text().splitlines()
    loc=[]
    for needle in needles:
        matches=[i+1 for i,line in enumerate(lines) if needle in line]
        if not matches:
            raise SystemExit("Unresolved source locator:"+sid+":"+needle)
        loc.append({"needle":needle,"extracted_text_lines":matches})
    entries.append({
        "source_id":sid,"title":title,"source_role":"primary_manufacturer",
        "url":url,"retrieved_date_UTC":"2026-10-30","retrieval_method":method,
        "retrieval_date_is_not_document_publication_date":True,
        "page_text":str(textfile.relative_to(ROOT)),
        "page_text_sha256":sha(textfile),
        "raw_tool_output":str(rawfile.relative_to(ROOT)),
        "raw_tool_output_sha256":sha(rawfile),
        "original_PDF_or_HTML_bytes_downloaded":False,
        "original_document_bytes_sha256":None,
        "locations":loc,"limitations":limits
    })
supplementary=[]
for name in ["okeefe_pdf_secondary_parser","okeefe_page3_screenshot_placeholder","firecrawl_credit_error","tavily_auth_error","acumen"]:
    path=ROOT/"evidence"/"raw"/(name+".json")
    supplementary.append({"name":name,"file":str(path.relative_to(ROOT)),"sha256":sha(path),
        "design_evidence":name=="okeefe_pdf_secondary_parser",
        "note":"Screenshot response is text placeholder only, not visual verification" if "screenshot" in name else None})
basis=[]
for rel in ["../00_basis/DESIGN_SCOPE_KO.md","../../C7_Fabrication/01_parameters/master.json","../../C7_Fabrication/05_systems/SYSTEMS_SPEC_KO.md"]:
    path=ROOT/rel
    basis.append({"path_relative_to_02_injectors":rel,"sha256":sha(path),"read_only":True})
ledger={"schema":"C8_injector_source_ledger_v1",
        "created_UTC":datetime.now(timezone.utc).isoformat(),
        "hash_scope":"SHA256 of preserved extracted text and tool output, not original publisher PDF/HTML bytes",
        "basis_inputs":basis,"sources":entries,"supplementary":supplementary,
        "source_inconsistency_resolution":{"id":"E-PUNIT-01","source_id":"I02","issue":"p3Rotameter outlet14.7psig conflicts with14.7psia standard state and atmospheric exhaust",
           "independent_parser_also_returns_psig":True,"original_visual_letter_confirmed":False,
           "benchmark_downstream_pressure_basis":"14.7psia fromI01/I03 andI02p2 standard/outlet context; disputed rotameter sentence excluded",
           "raw_source_modified":False,"manufacturer_clarification_obtained":False},
        "current_availability_limit":"A catalog listing is not proof of Korean stock or lead time. No supplier was contacted."}
(ROOT/"SOURCE_LEDGER.json").write_text(json.dumps(ledger,ensure_ascii=False,indent=2)+"\n")
for name in ["candidate_comparison.json","procurement_spec.json","catalog_curve_points.json"]:
    json.loads((ROOT/name).read_text())
candidate=json.loads((ROOT/"candidate_comparison.json").read_text())
assert len(candidate["candidates"])==5
for k in ["selected_SKU","selected_orifice_diameter_m","selected_Cd","selected_operating_supply_pressure_absolute_Pa","selected_operating_massflow_kg_s"]:
    assert candidate["selection"][k] is None, k
assert candidate["selection"]["C7_modified"] is False
verification={"schema":"C8_injector_evidence_verification_v1","verified_UTC":datetime.now(timezone.utc).isoformat(),
    "all_expected_source_files_present":True,"source_count":len(entries),"candidate_architecture_count":5,
    "unresolved_selection_fields_are_null":True,"C7_marked_read_only":True,
    "artifacts":[{"file":n,"sha256":sha(ROOT/n)} for n in ["candidate_comparison.json","procurement_spec.json","catalog_curve_points.json","INJECTOR_SELECTION_KO.md","SOURCE_EXCERPTS_KO.md","SOURCE_LEDGER.json"]],
    "verification_scope":"JSON integrity, null holds, source-file existence, provenance hashes and locators. No hot engine or actual delivered injector test."}
(ROOT/"verification.json").write_text(json.dumps(verification,ensure_ascii=False,indent=2)+"\n")
print(json.dumps({"sources":len(entries),"candidates":5,"verification":"PASS","source_ledger_sha256":sha(ROOT/"SOURCE_LEDGER.json")},ensure_ascii=False))

