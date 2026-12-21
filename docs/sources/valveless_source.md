# Valveless source audit — revision 2
Status: **UBI drawing pixels verified; B2/B3 complete frustum callouts available. Whole-engine geometry remains incomplete; Cal Poly geometry remains unverified.**

## Revision: actual UBI drawing pixels now inspected

The earlier pixel-access limitation below is superseded for UBI: Wolfram returned actual PNG ImageContent for all four appendix drawings, saved and inspected. Cal Poly remains blocked.

| Part | Printed / PDF page | Finished OD, small→large (mm) | Axial length (mm) | Source flat inner/outer radius (mm) | Sector angle |
|---|---|---:|---:|---:|---:|
| B2 Admission Flare | 82 / 106 | 46.40→73 | 30 | 55 / 88 | 145.5° |
| B3 Exhaust Flare | 83 / 107 | 60.3→85 | 63 | 152 / 215.8 | 69° |
| B4 Chamber | 84 / 108 | 60.3→120.6 | 274 | 267 / 542 | 39° |

B2/B3 end-diameter extension lines terminate on the outermost projected end circles: finished OD confirmed in enlarged pixels. B4 large/small diameters also reference outer rims. Source text specifies 2 mm normal wall and EN 1.4835 stainless. B4 side port is labelled “Laser cut” with no profile/location callouts on that sheet.

B1 assembly shows overall1158, exhaust straight806, intake straight187 and angled110, axisoffset80, bend148°, intakeØ46.40. An initial upside-down44.40 reading was corrected using upright enlarged pixels. B1 chamberØ121 differs from B4Ø120.6 by0.4.

Enlarged B1 pixels show161mm beginning at the cone large-end rim plane and ending at the branch-centerline/cone-outer-wall intersection. This supports a proposed port calculation: with cone x=0 at the large rim and x=274 at the small rim, r(x)=60.3−30.15x/274; branch-axis point C=(161,42.5841,0)mm; outward direction u=(cos32°,sin32°,0), where32°=180°−148°. The straight intake axis is y=80mm. A Ø46.4mm cylinder/cone intersection provides a reference-grounded proposed cut, **not a verified copy of the original B4 Laser-cut contour**. Specify fit clearance and seam placement as new fabrication choices. The110mm angled-piece callout follows outer-edge/miter references; do not equate it to a pure centerline segment length.

The289mm chamber-region dimension starts at the dome apex, while the274mm cone begins at its rim. Thus15mm dome projection follows from the dimension difference. The dome's curve type/radius is unprovided. An explicitly chosen new spherical-cap design would have sphere radius128.703mm for rimradius60.3 and sag15; do not attribute that spherical profile to the source.

These values support proposed B2/B3 component fabrication drawings. Preserve original flat-sector callouts separately from calculated neutral-surface flats; explicitly label chosen manufacturing tolerances and seam details. B4 uncut cone is defined; its operating side port is not yet fully defined.

Original page PNGs: `/workspace/work/rev2/ubi_pdf_page_105.png` through `108.png`.
Upright B1/B4: `ubi_pdf_page_105_readable.png`, `ubi_pdf_page_108_readable.png`.
OD enlargements: `ubi_pdf_page_106_dimension_detail.png`, `ubi_pdf_page_107_dimension_detail.png`.
Part data: `ubi_verified_parts.json`.



## Cal Poly FWE VIII Twin Stack (Kerr and Reynolds, June 2010)

[Official report and original SolidWorks 2010 model](https://digitalcommons.calpoly.edu/aerosp/6/).
[Original report PDF](https://digitalcommons.calpoly.edu/cgi/viewcontent.cgi?article=1014&context=aerosp).

The official landing provides FWEVIII_pulsejet.SLDPRT (1225 kB) and the original run video. Indexed report text identifies a blueprint immediately after Section III and flat templates in the appendix. **I have not seen those drawing pixels or opened the CAD model.**

| Observed fact | Value | Location / qualification |
|---|---:|---|
| Material | Stainless steel 304 | Introduction |
| Sheet stock | 20 gauge, 18 × 18 in | Section IV, Table 1; gauge standard unstated, so thickness unconfirmed |
| Longitudinal template tab | 5 mm | Section IV and Appendix; used as lap seam |
| Approximate smallest cone diameter | 0.75 in ≈ 19.05 mm | Section IV narrative; approximate, not a finished ID/OD callout |
| Fuel tube OD | 0.25 in = 6.35 mm | Section V; Table 1 instead lists “4mm copper tubing”; discrepancy unresolved |
| Reported thrust | More than 4 lbf ≈ 17.8 N | Abstract; no 600-second endurance qualification |
| Templates | Print without scaling | Appendix; exact dimensions unavailable here |

Formed cones were TIG seam-welded and joined end-to-end. Intake flares were formed separately after flaring attempts cracked the tubes. No final wall, hole locations or joint stack dimensions can be inferred from that narrative.

## UBI Chinese-type engine (Ana Teresa Rodrigues de Almeida Santos, January 2024)

[Original complete thesis PDF](https://ubibliorum.ubi.pt/server/api/core/bitstreams/50e91576-4326-40c2-9f65-b00927c6e9b0/content).

| Observed fact | Value | Printed page / qualification |
|---|---:|---|
| Bulk sheet | 2 mm EN 1.4835 stainless | pp.32–34 |
| Intake material | EN 1.4845 stainless | p.33 |
| Intake **stock** | Ø48.26 × 3.68 mm | p.33; subsequently turned inside/outside; **not finished geometry** |
| Intake bend | 148° | p.33; no reliable axis or miter reference without drawing |
| Spark-plug thread | M10 × 1 mm, NGK CMR6H | p.39; dome-wall placement, no hole coordinates |
| Propane mean / peak | 15.91 / 18.86 N | p.62 |
| Propane flow | 2.54 g/s | p.62 |
| Stable propane interval | 170–250 s (80 s) | pp.56–57 |
| Stable gasoline interval | 244–281 s (37 s) | p.60 |
| 53.46 N | Prediction, not demonstrated nominal thrust | pp.60,71 |

### Exact drawing page map

| Sheet | Printed page | PDF page, 1-based | Screenshot index, 0-based |
|---|---:|---:|---:|
| B.1 Pulsejet | 81 | 105 | 104 |
| B.2 Admission Flare | 82 | 106 | 105 |
| B.3 Exhaust Flare | 83 | 107 | 106 |
| B.4 Combustion Chamber | 84 | 108 | 107 |

## Required geometry still missing

B2/B3 frustum OD/length/flat-sector geometry is verified above; B4 plain cone OD/length/flat sector is also verified. Remaining whole-engine items are dome/cap profile, exact interpretation of B1 intake intersection reference, branch port profile, spark-hole coordinates, injector tube bore/end/orientation/depth, joint end preparation and overlaps, seam details, shrinkage and fabrication tolerances. Some mechanical fabrication choices can be explicitly specified as new proposed design values; operating-critical geometry must remain identified as unvalidated if newly chosen.

**Do not silently assign substitute values or rescale either source.** Ø48.26 × 3.68 is stock, and approximately 0.75 in is not a verified finished dimension. The two references describe different engines; do not combine their dimensions or injectors. Completed B2/B3 proposed part drawings can be manufacturing drafts while full-engine and performance qualifications remain separate.

## Access and observation limits

- Cal Poly official landing read successfully; original PDF returned HTTP 403 in web open; PDF/CAD link clicks produced internal errors.
- UBI full PDF text opened successfully (113 pages). Initial web screenshot results had only text markers. Subsequently Wolfram fetched the same original PDF and returned actual PNG image blocks; all four Appendix B sheets were visually inspected and saved locally.
- Ordinary HTTPS downloads of both sources were blocked by the execution environment’s tunnel HTTP 403. No workaround was used.
- Adobe PDF tools also failed before rendering because their wrapper treated the HTTPS URL as a missing local file.

A local upload remains useful for Cal Poly PDF/SLDPRT geometry. UBI B2/B3 original part callouts are now checked. These sources do **not** establish 30 kg cart travel at 15 m/s for 600 s or a present-day ₩500,000 complete-system cost.

