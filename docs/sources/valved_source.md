# Valved pulsejet source audit

Research date: 2026-10-11. Scope: public primary references and historic plans for a university club cart; seek an operating reference with component dimensions, not a dimension set synthesized from target thrust.

## Finding

No complete, visually verified, dimensioned manufacturing package for a self-sustaining approximately 50 N valved engine was recovered. Verified numerical dimensions below can support a source audit, but cannot fill the omitted reed/head/fuel-system details. Do not scale a successful engine to 50 N and call the new geometry qualified.

## Actual pixel inspection and limits

The web PDF screenshot tool initially returned only a `TextContent` placeholder ending `<<ImageDisplayed>>`; those calls did not qualify as visual inspection. That limitation was resolved for Westberg pp33–34 and the 2025 academic source by using Wolfram `URLRead` plus PDF-page import and rasterization. Its returned `ImageContent` PNGs were actually displayed and inspected. Westberg page33 was saved at 1526×2105 pixels; page34 at 2204×3041 pixels and rotated for reading. No image-placeholder output was treated as pixels.

The historic plan scans remain low resolution internally. Numeric labels that could not be distinguished were withheld instead of inferred from proportions or standard dimensions. Shell downloads returned proxy 403; Adobe URL input failed; Firecrawl credits were exhausted. No paid download, video upload, ASR or provider inference was run.

## 1. NASA tested Dynajet reference — operating, but only approximately 19 N

Primary source: Daniel E. Paxson and Kevin T. Dougherty, *Ejector Enhanced Pulsejet Based Pressure Gain Combustors: An Old Idea With a New Twist*, NASA/TM—2005-213854, August 2005.

URL: https://ntrs.nasa.gov/api/citations/20050216392/downloads/20050216392.pdf

PDF page 7 / printed page 3, Figure 3 and subsection A:

| Item | Explicit source value | Exact SI conversion | Status |
|---|---:|---:|---|
| Overall length | 21.25 in | 539.75 mm | PDF text callout |
| Maximum chamber diameter | 2.5 in | 63.50 mm | PDF text callout |
| Tailpipe diameter | 1.25 in | 31.75 mm | PDF text callout |
| Nominal operation | 220 Hz | 220 Hz | Source operating statement |
| Static open-air thrust | approximately 4.25 lbf | approximately 18.905 N | Source operating statement, not a new measurement by us |

The commercial-design head is aluminum; chamber/tail are Inconel; petals are blued spring steel. Gasoline is supplied through a venturi system and remotely operated shutoff. Startup uses spark and short air bursts; both stop after resonance. Tank pressurization to shroud pressure belongs to NASA's enclosed research rig.

Missing manufacturing information: body segment lengths, transitions, wall thickness, inlet contour/throat, valve port count/diameter/pitch, reed outline/thickness/material heat treatment, retainer curvature and flat, fasteners/seat/seal, fuel metering dimensions, production tolerances and endurance qualification. This source cannot produce a complete fabrication CAD assembly.

## 2. Official 2025 academic reference — measured, but approximately 140 N and incomplete component specification

Primary publisher PDF: https://jhmtr.semnan.ac.ir/article_9445_f74412c3c1c8899f3c130bb30ed0e363.pdf

Publisher page: https://jhmtr.semnan.ac.ir/article_9445.html

Title: *Experimental Investigation and Performance Simulation Development of a Valved Pulsejet Engine* (Sadeghi/Lekzian and coauthors, 2025).

Table 1, PDF page 8:

| Item | Explicit source value |
|---|---:|
| Chamber diameter | 168 mm |
| Exhaust diameter | 128 mm |
| Chamber length | 200 mm |
| Overall length | 1460 mm |

Table 3 separates experimental and simulation results; listed experimental thrust spans 104–168.25 N. The abstract reports approximately 140 N, 56 Hz and ten-minute valve life. The procedure describes a calibrated load-cell thrust stand, pump-fed injector and 90-degree spray cone. Actual pixels of PDF page 6 / printed p276 show component photographs and a labelled assembled-engine photograph, not a dimensioned body drawing. Table1 on page8 and Table3 on page9 were also pixel-checked.

No dimensioned reed outline, head/seat/stopper construction or fully specified fuel plumbing was verified. No numerical reed thickness was recovered from readable text. The paper supports a measured operating engine, not a 50 N derivative or turnkey manufacturing plan.

## 3. UiTM Denni Pusin thesis — reject as qualified operating reference

Official repository: https://ir.uitm.edu.my/id/eprint/73947/

Public PDF: https://ir.uitm.edu.my/73947/1/73947.pdf

The public PDF is a five-page excerpt, not the complete thesis. Its 1.5 kgf figure is a design target. The abstract states that continuous vacuum-cleaner air was needed; running lasted only 15–20 seconds before a front fire from reed leakage/wear. Therefore neither self-sustaining operation nor target thrust was demonstrated. Detailed manufacturing drawings are absent from the public excerpt.

## 4. Historic Brauner / Alpha plans — actual component drawings, incomplete release evidence

Source: Fredrik Westberg, *Inside the pulsejet engine*, report1.0, 2000.

Public mirrored author document: https://www.kimerius.com/app/download/5781455751/Inside%2Bthe%2Bpulsejet%2Bengine.pdf

Original current host: https://pulse-jets.com/wp-content/uploads/inside_pj-westberg.pdf (fetch rejected).

Actual PNG pixels of PDF/printed pp33–34 were inspected. These pages contain considerably more component detail than an envelope sketch:

| Sheet | Component coverage visible in pixels | Numerical facts retained | Manufacturing gaps |
|---|---|---|---|
| Brauner, p33 | Assembled cross-section, inlet/venturi, reed flower, ported head, valve backplate, fuel and air nozzle details, body/tailpipe drawing, BOM | Venturi part4 overall axial length55 mm; ten-petal reed arrangement | Several critical labels are too blurred to transcribe reliably. The reed drawing does have dimension callouts, but their values and thickness are not released here. Exact material grade, tolerance, seat finish and operating qualification absent. |
| Alpha, p34 | Assembled cross-section, cooled inlet/head, fuel/air pieces, clamp ring, valve plate, ten-petal reed, body/tailpipe, BOM | Ten inlet holes arranged at36°; main head/body connection thread M60×1.5; body straight section80 mm; dimension from front body face to cone end230 mm | Part9 reed outline has no numerical dimension callouts on this sheet. Reed material/thickness, retainer curvature value and several small diameters could not be read confidently. Complete external fuel plumbing, tolerances and measured performance absent. |

These retained dimensions were read directly from image pixels; they do not form a fabrication-ready engine. The Alpha overall body length label was deliberately withheld because this scan could be misread as685/885; neither reading is entered as an accepted value. The Brauner reed thickness and diameter values were likewise withheld rather than guessed. BOM raw-stock size must not be silently substituted for finished dimensions.

Internal inspection images: `westberg33.png`, `westberg34.png`, `alpha_plan_rotated.png`, `brauner_head.png`, `brauner_components.png`, `alpha_body_full.png`, `alpha_head_zoom.png`, `alpha_stop_actual.png`, `alpha_reed_actual.png` in `/workspace/work/rev2/`. These are research intermediates, not a newly licensed blueprint package.

Printed p35 is Westberg's own engine drawing. Westberg explicitly says his own two engines did not work well; that drawing is not an operating qualification. No calibrated thrust/fuel-flow/600-second endurance measurements for Brauner or Alpha were recovered.

Corroborating historic site: https://airtoi.eu/pulse.htm reports multiple successful homebuilt Brauner examples but no calibrated Brauner thrust. It attributes P90 geometry/fuel data to other builders; that does not fill the missing Brauner/Alpha values or replace the unavailable original P90 CAD.

## 5. Additional academic candidate — limited demonstrated run

Thomas Naughton, University of Limerick, *Design, Construction & Analysis of a Pulsejet Engine*, March 2010. Author's report is indexed in a third-party copy: https://fr.scribd.com/doc/105416213/90217249-Design-Construction-Analysis-of-a-Pulsejet-Engine . Associated chapter extraction: https://1library.net/article/jet-design-design-construction-analysis-pulsejet-engine.q57r7lry .

The report abstract states self-sustained resonance for up to two minutes. Design-stage tailpipe ID78 mm/length1.1 m and calculated72.6 N are not measured thrust. No source-grounded 600-second endurance or fully qualified 50 N blueprint can be inferred from it.

## Manufacturing consequence

For a valved-engine drawing, all unknown functional dimensions must remain visibly marked UNKNOWN / SOURCE REQUIRED. An assembly with only envelope dimensions is a reference schematic. Release for fabrication would require a complete original head/reed/retainer/fuel drawing, confirmed material/thickness, measured thrust/fuel flow, and successful endurance test of that exact design. None of the above sources proves the requested 30 kg cart at15 m/s for600 s within500,000 KRW.
