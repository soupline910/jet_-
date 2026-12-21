#!/usr/bin/env python3
"""Create the scope-limited independent verdict from current, passing receipts."""
import hashlib
import json
from datetime import datetime,timezone
from pathlib import Path

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]
BASE=HERE.parent
EXPECTED_MASTER="8ca402aa73bad6076f3a043d9ae8d182d15407c93b94ac2c8b6397743f480146"
EXPECTED_PDF="4b63a77da641cfa0b009f615185baa9d74ff31238e9acb3d428d2c1d984c3d40"


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    master=BASE/"01_parameters/master.json";m=json.loads(master.read_text())
    pdf=BASE/"03_drawings/C7_Valveless_Fabrication_Review_KO.pdf"
    assert sha(master)==EXPECTED_MASTER,"Frozen master changed"
    assert sha(pdf)==EXPECTED_PDF,"Final PDF changed; repeat drawing/source review"
    names=["independent_reference_results.json","independent_master_results.json",
           "independent_systems_results.json","independent_system_contract_results.json",
           "independent_patterns_results.json","independent_drawings_results.json",
           "independent_step_package_results.json","independent_geometry_summary_results.json",
           "c5_fresh_blend_glb_comparison.json"]
    names += ["mesh_"+r+"_results.json" for r in ("physical_full360","presentation_cutaway","fluid_full360","fluid_boundary_roles")]
    evidence=[]
    for name in names:
        path=HERE/name;data=json.loads(path.read_text())
        for key in ("status","source_contract_status","geometry_status","comparison_status"):
            if key in data:assert data[key]=="PASS",f"Nonpassing {name}:{key}"
        for key in ("checks","baseline_preservation","arithmetic_selfchecks"):
            if key in data:assert all(x["status"]=="PASS" for x in data[key]),f"Nonpassing rows in {name}"
        if "master_sha256" in data:assert data["master_sha256"]==EXPECTED_MASTER,f"Stale master in {name}"
        if name=="independent_patterns_results.json":assert data["text_clipping_count"]==0
        for item in data.get("inputs",[]):
            assert sha(REPO/item["path"])==item["sha256"],f"Stale input to {name}: {item['path']}"
        evidence.append({"path":str(path.relative_to(REPO)),"sha256":sha(path),"status":"PASS_IN_STATED_SCOPE"})
    findings_path=HERE/"findings.json";findings=json.loads(findings_path.read_text())
    for item in findings["findings"]:
        if item["id"]=="C7-IV-004":
            item["status"]="CLOSED_RECHECKED"
            item["recheck_evidence"]="independent_step_package_results.json:380 checks PASS; independent_geometry_summary_results.json:actual two cone surfaces yield1.5mm normal thickness,384 checks PASS"
    findings["phase"]="FINAL_R1_SCOPED_DIGITAL_REVIEW"
    findings_path.write_text(json.dumps(findings,indent=2,ensure_ascii=False)+"\n")
    open_digital=[x["id"] for x in findings["findings"] if x["id"] not in {"C7-IV-001","C7-IV-002"} and not x["status"].startswith("CLOSED")]
    assert not open_digital,open_digital
    assert all(m["release"][k] is False for k in ("physical_build_guaranteed","fabrication_process_released","functional_hot_engine_released","as_built_measurements_available"))
    more=[master,pdf,HERE/"REPORT_KO.md",findings_path,HERE/"predeclared_gates.json",BASE/"02_cad/analytic_chord_bounds.json"]
    evidence += [{"path":str(p.relative_to(REPO)),"sha256":sha(p)} for p in more]
    payload={
      "schema":"c7_independent_final_verdict_v1","created_utc":datetime.now(timezone.utc).isoformat(),
      "master_revision":m["revision"],"master_sha256":EXPECTED_MASTER,
      "final_pdf_sha256":EXPECTED_PDF,"verdict_generator_sha256":sha(Path(__file__)),
      "scopes":{
        "nominal_digital_definition":{"status":"PASS","scope":"Frozen nominal body source; independent21STEP readback and contacts/mouth roles; four fresh BLEND/GLB representations; analytic normal-wall/flat geometry; actual23pagePDF and75dimension ledger; disclosed systems/BOM boundaries","physical_build_or_function_guaranteed":False},
        "manufacturing_process":{"status":"UNRELEASED_MISSING_INPUT","released":False,"finding_ids":["C7-IV-002"]},
        "functional_hot_engine":{"status":"UNRELEASED_MISSING_INPUT","released":False,"finding_ids":["C7-IV-001","C7-IV-002"]},
        "experimental":{"status":"NOT_AVAILABLE","physical_tests_performed_by_this_package":False,"as_built_measurements_available":False}
      },
      "unresolved_actionable_digital_finding_ids":open_digital,
      "unresolved_release_finding_ids":["C7-IV-001","C7-IV-002"],
      "known_missing_inputs":[
        "Actual fuel identity/delivery phase and selected injector flow-pressure/backpressure/thermal data",
        "Actual supply/shutoff/ignition/control ratings, interfaces and calibration",
        "Actual pressure/metal-temperature/load histories, material lot and temperature-dependent welded-joint fatigue/creep/oxidation qualification",
        "Qualified WPS/joint/cap retention and sealing, cold leak acceptance and inspection evidence",
        "Continuous U-bend quote/availability, formed minimum wall/ovality and process qualification",
        "Measured stock thickness, kerf, forming neutral shift and weld shrinkage before machine-ready cutting",
        "Actual completed cart mass, acceleration/resistance/drag, complete mount/load/thermal travel definition",
        "Complete-system supplier quotes/ownership/rental and total affordability",
        "Measured autonomous hot cycle, thrust/fuel use/noise and600second endurance with uncertainties"
      ],
      "known_verification_limits":[
        "STEP independent code uses the same installed OCC kernel, not an independent-kernel proof",
        "Chord proof covers analytic supporting surfaces and explicit socket boundary curves; full finite-trimmed-face Hausdorff NOT_ASSESSED",
        "Numerical/project tolerances verify digital consistency, not machine-process capability or as-built quality",
        "1.5mm310S is a provisional fabrication-first candidate, not a demonstrated performance or life optimum"
      ],
      "evidence":evidence,
      "delivery_scope":"Root07release packager separately creates/checks ZIP bytes and final delivery links after this digital verdict; no physical or hot release is implied"
    }
    out=HERE/"FINAL_VERDICT.json";out.write_text(json.dumps(payload,indent=2,ensure_ascii=False)+"\n")
    print(json.dumps({"output":str(out),"master_revision":m["revision"],"nominal_digital_definition":"PASS","manufacturing_process":"UNRELEASED_MISSING_INPUT","functional_hot_engine":"UNRELEASED_MISSING_INPUT","experimental":"NOT_AVAILABLE","open_digital_findings":open_digital,"evidence_records":len(evidence)}))


if __name__=="__main__":main()
