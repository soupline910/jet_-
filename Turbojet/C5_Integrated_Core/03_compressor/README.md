# C5 centrifugal compressor

[Korean report](report_KO.md) · [primary source metadata](sources/primary_metadata.json) · [results](results/results.json)

This is an uncalibrated, conditional impeller model and new parametric geometry proposal. NASA HECC/CC3 are separate source benchmarks. No measured candidate map, stall/surge margin, permitted RPM, or fabrication release is provided.

Run from `C5_Integrated_Core`:

```bash
python 03_compressor/compressor_model.py --config shared/parameters.json --out 03_compressor/results
python 03_compressor/verify_compressor.py
python 03_compressor/reference_scaling.py
python 03_compressor/make_figures.py
python 03_compressor/make_report.py
```

The calculator and verification use Python standard libraries. Figures require NumPy/Matplotlib. Every candidate numerical input comes from the root-owned frozen `shared/parameters.json`; `proposed_parameters.json` is a historical proposal only. Source benchmark parameters are separately identified in `sources/primary_metadata.json`.

Callable API:

```python
evaluate(mdot_air_kg_s, N_rpm, Pt1_Pa, Tt1_K, config)
```

`config` is the per-variant `compressor` block plus `diagnostic_air_viscosity` copied from the authoritative `system.properties.diagnostic_air_viscosity` block. `load_shared()` and component A's adapter perform that injection. Output scope is `impeller_only`, S1→S2. Principal outputs are `Pt2_Pa`, `Tt2_K`, `PR_impeller`, `eta_tt_impeller`, `dh_J_kg_air`, `power_W`, `Cr2_m_s`, `Ctheta2_m_s`, `Ps2_Pa`, `Ts2_K`, Mach/area/clearance diagnostics, and explicit `valid/status/reasons`. Downstream diffuser/return losses are applied once by component C. Baseline numerical rows are explicitly hypothetical surrogates for symbolic geometry.

`sources/` preserves connector-returned primary metadata/PDF text and exact public URLs. Binary PDFs, page images, the NASA ZIP, as-manufactured CAD, and measured map CSV files were not acquired. See the report and metadata for exact retrieval limits.
