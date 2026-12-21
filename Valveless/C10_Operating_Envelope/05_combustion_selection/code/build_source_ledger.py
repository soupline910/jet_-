#!/usr/bin/env python3
"""Index archived retrieval responses without refetching external documents."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


SPECS = [
    ("S01", "primary_fetch_0.json", "https://cantera.org/3.2/userguide/faq.html",
     "Input Files; Thermodynamics & Equilibrium",
     "Cantera lists FFCM-2 for C1-C4 fuels and warns that a listed mechanism is not endorsed for an arbitrary engineering purpose. Reference enthalpy conventions are arbitrary; enthalpy differences are the relevant comparison.",
     "A mechanism listing does not validate this pulsejet's fuel, pressure, temperature, mixing or oscillatory combustion."),
    ("S02", "primary_fetch_0.json", "https://cantera.org/3.2/userguide/flame-temperature.html",
     "Complete Combustion; Incomplete Combustion",
     "Official methane example distinguishes fixed complete-product species from a larger equilibrium species set at prescribed enthalpy and pressure.",
     "Method illustration for methane. The present propane/butane numerical results come from the archived NASA species data, not this methane example. The page's prose saying constant enthalpy and temperature is not used to redefine HP; the API defines HP as enthalpy and pressure."),
    ("S03", "primary_fetch_0.json", "https://www.osti.gov/servlets/purl/15013956",
     "A Detailed Modeling Study of Propane Oxidation; Shock Tube; Conclusions",
     "Curran et al., UCRL-CONF-203063 (2004), studied propane shock-tube ignition, flames and reactor species. It reports good high-temperature comparisons but significantly overlong low/intermediate-temperature ignition delays and a need to refine that portion of the model.",
     "A specific 2004 model and stated experiments. Neither proof that propane kinetics is unavailable nor validation of a transient pulsejet, unspecified bottle blend or the present fuel-line temperatures. Archived bytes are extracted text response, not the original PDF bytes."),
    ("S04", "primary_fetch_1.json", "https://web.stanford.edu/group/haiwanglab/FFCM2/index.html",
     "Current model release",
     "FFCM-2 (2023) documents 96 C0-C4 species, 1054 reactions and optimization against 1192 fundamental datasets.",
     "Documented kinetic candidate exists. FFCM-2 was not downloaded, converted, executed or validated for this assembly in C10-E."),
    ("S05", "primary_fetch_1.json", "https://cantera.org/3.2/python/thermo.html#cantera.ThermoPhase.equilibrate",
     "HP; cp_mass; equilibrate; elemental_mass_fraction",
     "HP means fixed enthalpy and pressure. API defines element-potential, Gibbs and VCS equilibrium solvers and constant-composition heat capacity and elemental mass fraction conventions.",
     "Software definitions support implementation semantics; solver success is not experimental or hardware qualification."),
    ("S06", "primary_fetch_1.json", "https://cantera.org/3.2/reference/thermo/species-thermo.html",
     "The NASA 7-Coefficient Polynomial Parameterization",
     "NASA7 species heat capacity, enthalpy and entropy are functions of the seven coefficients in each temperature region.",
     "Independent formula reconstruction shares those fitted coefficients and thermodynamic model. It does not measure their physical error."),
    ("S07", "primary_fetch_2.json", "https://cantera.org/3.2/userguide/input-tutorial.html",
     "Input Files Distributed with Cantera",
     "Official documentation describes gri30.yaml as natural-gas combustion and cautions that supplied files are for convenience and may not suit research purposes.",
     "The installed GRI30 inspection finds propane species; that fact alone neither validates nor invalidates propane chemistry at an unspecified operating state. No GRI30 kinetic integration was performed."),
    ("S08", "primary_fetch_3.json", "https://web.stanford.edu/group/haiwanglab/FFCM2/docs/Download/",
     "FFCM-2 in Cantera format; Thermochemistry",
     "Optimized FFCM-2 is available in Cantera/Chemkin formats; standard thermochemical fits are stated sufficient when local temperature does not exceed 4000 K.",
     "Availability and fit range are not validation at unknown pressure, mixture composition or pulsejet flow conditions."),
    ("S09", "primary_fetch_3.json", "https://web.stanford.edu/group/haiwanglab/FFCM2/docs/Results/",
     "Results",
     "FFCM-2 distinguishes validation including prediction uncertainty against optimization-target experiments from nominal prediction tests on a wider dataset.",
     "This statistical distinction does not grant this engine experimental validation."),
    ("S10", "primary_fetch_3.json", "https://web.stanford.edu/group/haiwanglab/FFCM2/docs/ExperimentalData/SFCPD/",
     "Experimental database; Target selection",
     "FFCM-2 targets neat fuels; blends and nitrogen-diluted shock-tube mixtures are additional tests. Shock-tube ignition below 1000 K and RCM data are not considered in the stated effort.",
     "Those exclusions describe optimization/database scope. They are not a universal invalidity boundary or evidence that no model can handle low-temperature propane."),
    ("S11", "primary_fetch_3.json", "https://web.stanford.edu/group/haiwanglab/FFCM2/docs/TrialModel/Species/",
     "Species in FFCM-2",
     "FFCM-2 covers foundational species up to C4 and does not include aromatic reaction kinetics in its stated model.",
     "Species presence or count alone does not establish the relevant validation state space."),
    ("S12", "primary_fetch_4.json", "https://web.stanford.edu/group/haiwanglab/FFCM2/docs/Results/Validation/",
     "Model Validation",
     "Validation targets are indexed by property, neat fuel, temperature, pressure, equivalence ratio, mixture composition and experimental method; plotted error bars are two standard deviations.",
     "The archived text response does not include the interactive propane target rows. A relevant propane operating-state benchmark remains unselected."),
    ("S13", "primary_fetch_4.json", "https://web.stanford.edu/group/haiwanglab/FFCM2/docs/Results/Summary/",
     "Optimization and Uncertainty Minimization",
     "Published aggregate agreement statistics describe the 1192-target optimization and its uncertainties.",
     "Aggregate error statistics must not be reused as this engine's predicted error or as a uniform propane accuracy bound."),
    ("S14", "primary_fetch_4.json", "https://web.stanford.edu/group/haiwanglab/FFCM2/docs/Results/InconsistentTargets/",
     "Inconsistent Targets",
     "The model documentation identifies target inconsistencies and limitations, including aromatic chemistry exclusions for some targets.",
     "Not a numerical adjustment or exclusion of failing C10 states. This page is contextual model evidence."),
]


def main():
    source_dir = HERE / "sources"
    extracted = source_dir / "extracted"
    extracted.mkdir(exist_ok=True)
    entries = []
    for sid, raw_name, url, section, supports, limit in SPECS:
        raw_path = source_dir / "raw" / raw_name
        response = json.loads(raw_path.read_text())
        assert not response.get("isError"), raw_name
        text = "\n".join(c["text"] for c in response["content"] if c["type"] == "text")
        headings = list(re.finditer(r"(?m)^#+ ([^\n]+)\nURL: ([^\n]+)\n", text))
        matches = [(i, m) for i, m in enumerate(headings) if m.group(2).strip() == url]
        assert len(matches) == 1, (raw_name, url, len(matches))
        i, match = matches[0]
        end = headings[i + 1].start() if i + 1 < len(headings) else len(text)
        excerpt_path = extracted / f"{sid}.md"
        excerpt_path.write_text(text[match.start():end].rstrip() + "\n")
        entries.append({
            "id": sid, "type": "primary_official_publication_or_documentation",
            "title": match.group(1), "url": url, "section": section,
            "supports": supports, "applicability_and_limits": limit,
            "response_path": str(raw_path.relative_to(HERE)),
            "response_sha256": digest(raw_path),
            "response_kind": "archived_connector_extracted_text_not_origin_document_bytes",
            "extracted_path": str(excerpt_path.relative_to(HERE)),
            "extracted_sha256": digest(excerpt_path),
            "original_retrieval_timestamp": "NOT_PRESENT_IN_ARCHIVED_RESPONSE",
            "review_date_utc": "2026-10-31",
        })
    for sid, path, kind, section, supports, limit, url in [
        ("S15", HERE / "raw/campaign_r0/nasa_gas_source.yaml", "archived_solver_data",
         "description header; C3H8/C4H10 NASA7 records",
         "Exact NASA gas dataset consumed by R0, R1 and R2; all archived copies have the same SHA-256. Header attributes original data to McBride, Gordon and Reno, NASA TM-4513 (1993).",
         "Package data conversion was generated with Cantera 2.6 in 2022, loaded here with Cantera 3.2. Ideal-gas thermodynamic species data are not a reaction mechanism or a validation experiment.",
         "https://github.com/Cantera/cantera/blob/v3.2.0/data/nasa_gas.yaml"),
        ("S16", HERE.parents[1] / "C9_Component_Selection/REPORT_KO.md", "read_only_prior_local_study",
         "선정 결과; 열간 인터페이스; 비용",
         "C9 pure-propane-vapor candidate, GOK 0154216 and B28/B39/B55 calibration set; absent hot assembly ratings, completed connections and landed budget remain unresolved.",
         "Prior calculated scenarios and product-specific source ledger, not actual engine measurements. C9 files are unchanged.", "LOCAL_PRIOR_STUDY"),
    ]:
        assert path.is_file(), path
        entries.append({"id": sid, "type": kind, "path": str(path),
                        "sha256": digest(path), "url": url, "section": section,
                        "supports": supports, "applicability_and_limits": limit,
                        "review_date_utc": "2026-10-31"})
    raw_path = source_dir / "raw/cantera_gibbs_source_fetch.json"
    response = json.loads(raw_path.read_text())
    assert not response.get("isError"), raw_path
    retrieved = response["structuredContent"]
    url = "https://raw.githubusercontent.com/Cantera/cantera/v3.2.0/src/equil/MultiPhaseEquil.cpp"
    assert retrieved["metadata"]["sourceURL"] == url
    assert retrieved["metadata"]["statusCode"] == 200
    excerpt_path = extracted / "S17.cpp"
    excerpt_path.write_text(retrieved["markdown"].rstrip() + "\n")
    entries.append({
        "id": "S17", "type": "official_version_pinned_software_source",
        "title": "Cantera v3.2.0 MultiPhaseEquil.cpp", "url": url,
        "section": "equilibrate; stepComposition; error (source lines 153-171, 360-622, 626-651)",
        "supports": "The stopping error is computed from reaction free-energy residuals. This motivated testing a different single-phase equilibrium formulation after tolerance tightening failed.",
        "applicability_and_limits": "Diagnostic context only: this source inspection does not establish an upstream software defect or uniquely explain the observed elemental drift. R2 tests the solver-formulation hypothesis against unchanged physical inputs and gates.",
        "response_path": str(raw_path.relative_to(HERE)), "response_sha256": digest(raw_path),
        "response_kind": "archived_connector_extracted_source_text_not_origin_response_bytes",
        "extracted_path": str(excerpt_path.relative_to(HERE)), "extracted_sha256": digest(excerpt_path),
        "original_retrieval_timestamp": "NOT_PRESENT_IN_ARCHIVED_RESPONSE",
        "review_date_utc": "2026-10-31",
    })
    discovery = []
    for path in sorted((source_dir / "raw").glob("search*.json")):
        response = json.loads(path.read_text())
        value = response.get("value", response)
        discovery.append({"path": str(path.relative_to(HERE)), "sha256": digest(path),
                          "is_error": bool(value.get("isError")),
                          "role": "discovery_or_failed_attempt_not_primary_evidence"})
    ledger = {"schema": "C10-E-source-ledger-v1", "review_date_utc": "2026-10-31",
              "acquisition_note": "Original archived connector responses are retained byte-for-byte. No new network retrieval in resumption. A source response hash is not the origin PDF/HTML hash.",
              "entries": entries, "discovery_and_failed_attempts": discovery}
    path = source_dir / "SOURCE_LEDGER.json"
    path.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"primary_extracted_documents": len(SPECS), "source_entries": len(entries),
                      "discovery_or_error_archives": len(discovery), "ledger_sha256": digest(path)}))


if __name__ == "__main__":
    main()
