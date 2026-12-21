"""Independent source transcription, archive lineage and cross-model audit."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
C8 = HERE.parent


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def parse_antoine(text):
    found = []
    for line_no, line in enumerate(text.splitlines(), 1):
        cells = [c.strip().replace("\\", "") for c in line.split("|")]
        if len(cells) < 6 or " to " not in cells[1]:
            continue
        try:
            tlo, thi = map(float, cells[1].split(" to "))
            aa, bb, cc = map(float, cells[2:5])
        except ValueError:
            continue
        found.append({"Tmin_K": tlo, "Tmax_K": thi, "A": aa, "B": bb, "C": cc,
                      "source_line_1based": line_no, "source_text": line})
    return found


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--thermo-results", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    fuel_dir = C8/"01_fuels"
    ledger_path = fuel_dir/"source_ledger.json"
    prop_path = fuel_dir/"primary_properties.json"
    ledger = json.loads(ledger_path.read_text())
    props = json.loads(prop_path.read_text())
    gates = json.loads((HERE/"gates.json").read_text())["source_model_compatibility"]
    sources = {r["id"]: r for r in ledger["sources"]}
    archive_checks, transcription, comparisons, failures = [], [], [], []
    for source in ledger["sources"]:
        for prefix in ("raw", "text"):
            path = Path(source[prefix+"_path"])
            if not path.is_absolute():
                path = fuel_dir/path
            actual = sha(path) if path.is_file() else None
            ok = actual == source[prefix+"_sha256"]
            archive_checks.append({"source_id": source["id"], "role": prefix,
                                   "path": str(path), "sha256": actual, "pass": ok})
            if not ok:
                failures.append({"type": "archive_hash", "source_id": source["id"], "path": str(path)})
    injector_ledger_path = C8/"02_injectors/SOURCE_LEDGER.json"
    injector_checks = []
    if injector_ledger_path.exists():
        injector_ledger = json.loads(injector_ledger_path.read_text())
        for source in injector_ledger["sources"]:
            for field in ("page_text", "raw_tool_output"):
                path = C8/"02_injectors"/source[field]
                actual = sha(path) if path.is_file() else None
                ok = actual == source[field+"_sha256"]
                injector_checks.append({"source_id": source["source_id"], "role": field,
                                        "path": str(path), "sha256": actual, "pass": ok})
                if not ok:
                    failures.append({"type": "injector_archive_hash", "source_id": source["source_id"], "path": str(path)})
            text_lines = (C8/"02_injectors"/source["page_text"]).read_text().splitlines()
            for locator in source["locations"]:
                observed = [i for i, line in enumerate(text_lines, 1) if locator["needle"] in line]
                ok = bool(observed) and observed == locator["extracted_text_lines"]
                injector_checks.append({"source_id": source["source_id"], "role": "locator",
                                        "needle": locator["needle"], "observed_lines": observed, "pass": ok})
                if not ok:
                    failures.append({"type": "injector_locator", "source_id": source["source_id"], "needle": locator["needle"]})
    idmap = {"ethanol_pure": "ethanol", "n_dodecane_surrogate": "n_dodecane"}
    thermo = {r["fuel_id"]: r for r in json.loads((args.thermo_results/"fuel_properties.json").read_text())}
    with (args.thermo_results/"saturation_properties.csv").open(newline="") as f:
        saturation = list(csv.DictReader(f))
    for fuel in props["fuels"]:
        source = sources[fuel["source"]]
        path = fuel_dir/source["text_path"]
        text = path.read_text()
        parsed = parse_antoine(text)
        selected = []
        for fit in fuel["antoine"]:
            matches = [row for row in parsed if all(row[k] == fit[k]
                       for k in ("Tmin_K", "Tmax_K", "A", "B", "C"))]
            ok = len(matches) == 1
            transcription.append({"fuel": fuel["id"], "check": "Antoine_transcription_exact",
                                  "pass": ok, "matches": matches})
            selected.extend(matches)
            if not ok:
                failures.append({"type": "Antoine_transcription", "fuel": fuel["id"]})
        phase = fuel["combustion_fuel_phase"]
        combustion_rows = []
        for ln, line in enumerate(text.splitlines(), 1):
            if "ΔcH°"+phase not in line or fuel["combustion_reference"] not in line:
                continue
            cells = [c.strip().replace("\\", "") for c in line.split("|")]
            try:
                value = float(re.split(r"\s*(?:±|\+/-)\s*", cells[2])[0])
            except ValueError:
                continue
            if value == fuel["standard_combustion_enthalpy_kJ_mol"]:
                combustion_rows.append({"line_1based": ln, "text": line})
        ok = len(combustion_rows) == 1
        transcription.append({"fuel": fuel["id"], "check": "named_combustion_row_and_fuel_phase",
                              "pass": ok, "matches": combustion_rows})
        if not ok:
            failures.append({"type": "combustion_transcription", "fuel": fuel["id"]})
        fid = idmap.get(fuel["id"], fuel["id"])
        hhv_source = -fuel["standard_combustion_enthalpy_kJ_mol"]/fuel["MW_g_mol"]
        hhv_model = thermo[fid]["HHV_phase_correct_MJ_kg"]
        err = abs(hhv_model/hhv_source-1)
        ok = err <= gates["HHV_NIST_vs_simulated_relative_difference_max"]
        comparisons.append({"kind": "named_NIST_combustion_vs_simulated_HHV", "fuel": fid,
                            "source_fuel_phase": phase, "source_MJ_kg": hhv_source,
                            "simulation_MJ_kg": hhv_model, "relative_difference": err,
                            "source_reference": fuel["combustion_reference"], "pass": ok,
                            "interpretation": "Standard complete-combustion/liquid-water endpoint, HHV-style comparison; source table itself labels combustion enthalpy, not LHV/HHV. NIST standard near298.15K versus simulated300K; broad sanity check, not within stated source uncertainty."})
        if not ok:
            failures.append({"type": "HHV_compatibility", "fuel": fid, "relative_difference": err})
        for row in saturation:
            if row["fuel_id"] != fid or row["status"] != "ok":
                continue
            temperature = float(row["temperature_K"])
            valid = [fit for fit in selected if fit["Tmin_K"] <= temperature <= fit["Tmax_K"]]
            for fit in valid:
                psat = 10**(fit["A"]-fit["B"]/(temperature+fit["C"]))*1e5
                model = float(row["saturation_pressure_Pa_abs"])
                err = abs(model/psat-1)
                ok = err <= gates["pure_saturation_Antoine_vs_HEOS_relative_difference_max"]
                comparisons.append({"kind": "pure_Antoine_vs_HEOS_same_T", "fuel": fid,
                                    "temperature_K": temperature, "source_Pa_abs": psat,
                                    "HEOS_Pa_abs": model, "relative_difference": err,
                                    "source_line_1based": fit["source_line_1based"], "pass": ok})
                if not ok:
                    failures.append({"type": "Psat_compatibility", "fuel": fid,
                                     "temperature_K": temperature, "relative_difference": err})

    # Independent literal table audit of the manufacturer benchmark inputs.
    feed_inputs = C8/"04_feed_dynamics/input_proposal.json"
    catalog_checks = []
    if feed_inputs.exists():
        feed = json.loads(feed_inputs.read_text())
        page = C8/"02_injectors/evidence/pages/okeefe_b60.md"
        text = page.read_text()
        section = text.split("## Air Flow at Pressure - Standard Liters Per Minute (SLPM)", 1)[1].split("##", 1)[0]
        b = feed["manufacturer_benchmark"]
        for p, q in zip(b["inlet_psig"], b["catalog_SLPM"]):
            pattern = rf"(?<!\d){p:g} psig \([^)]*\):\s*({q:g})(?![\d.])"
            ok = re.search(pattern, section) is not None
            catalog_checks.append({"inlet_psig": p, "catalog_SLPM": q, "pass": ok})
            if not ok:
                failures.append({"type": "catalog_table_transcription", "inlet_psig": p})

    result = {"schema": "C8_independent_sources_audit_v1", "observed_utc": datetime.now(timezone.utc).isoformat(),
              "input_hashes": {str(p.relative_to(C8)): sha(p) for p in [ledger_path, prop_path, args.thermo_results/"fuel_properties.json", args.thermo_results/"saturation_properties.csv", HERE/"gates.json", Path(__file__)]},
              "source_archive_checks": archive_checks, "source_transcription_checks": transcription,
              "injector_archive_and_locator_checks": injector_checks,
              "source_model_comparisons": comparisons, "catalog_transcription_checks": catalog_checks,
              "source_scope_findings": [
                  "F07 SK Gas describes stated supplier butane-product ranges; it does not certify purchased propane purity or vapor composition.",
                  "F08 E1 partial extraction supports n/iso-butane mixture identity only, not a reconstructed grade table or latest legal specification.",
                  "F04 dodecane low-ambient Antoine extrapolation excluded; pure dodecane freezing/volatility does not define kerosene blend behavior.",
                  "F06 RegO text extraction does not verify PDF figure/page layout, and 100 lb US vessel draw tables do not qualify a Korean source or 600 s draw.",
                  "F09 McCalley uses another geometry and unmatched gaseous/liquid fuel-flow basis; not equal-chemical-power evidence for C7 fuel superiority.",
                  "B60 standard conversion 70 F / 14.7 psia is explicit; actual inlet temperature and atmospheric outlet remain conditional benchmark assumptions."
              ], "failure_count": len(failures), "failures": failures, "pass": not failures}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False)+"\n")
    print(json.dumps({"archive_checks": len(archive_checks), "transcription_checks": len(transcription),
                      "comparisons": len(comparisons), "catalog_checks": len(catalog_checks),
                      "injector_archive_locator_checks": len(injector_checks),
                      "failures": len(failures), "pass": not failures, "output": str(args.output)}))
    return 0 if not failures else 2


if __name__ == "__main__":
    raise SystemExit(main())
