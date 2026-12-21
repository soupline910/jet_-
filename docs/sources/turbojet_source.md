# Turbojet source evidence — 2026-10-11

Purpose: assess a directly fabricated compressor/impeller design against total mass 30 kg, level wheeled cart, 15 m/s, 600 s, and KRW 500,000. This is source evidence, not a released manufacturing drawing package.

## Strongest documented scratch-built candidate

Kurt Schreckling FD3/64. [GTBA original design page](https://www.gtba.co.uk/engine_designs/schreckling.php) reports maximum outside diameter 110 mm, length 265 mm, thrust range 4–24 N, maximum speed 75,000 rpm, temperature 630 °C, and engine mass 0.87 kg. The original compressor is plywood reinforced with carbon fibre; turbine, combustor and guide-vane components are fabricated. GTBA also describes later aluminium compressor and combustor revisions, with their drawings in association newsletters. Versions must not be mixed casually.

The original reference is *Gas Turbine Engines for Model Aircraft*, Kurt Schreckling, Traplet; a [library catalog](https://rclibrary.co.uk/title_details.asp?ID=2515) identifies the 1994 second edition and construction/specification chapters. Its linked PDF download returned HTTP 404 through the web tool. A [bookseller catalog](https://www.ploughbooksales.com.au/007216.htm) identifies ISBN 9781900371339 and working drawings. Stock and pricing are not freshly verified. Do not redistribute or recreate the whole copyrighted book.

A [2003 book OCR mirror](https://ru.djvu.online/file/JzRjeRnlWGUel), original author content hosted by a third party, has a compressor parameter comparison table (web extraction lines 1045–1057). FD3/64 column: d2=66 mm; d1=33 mm; b1=13 mm; b2=7.5 mm; beta1=34°; beta2=45°; blade arc R=42.3 mm; centre-offset parameter rho=30.1 mm; z=11; blade thickness s=0.88 mm. These are factual aerodynamic reference values, not visually checked drawing callouts. OCR, angle conventions, the precise meaning of rho, and discrepancies with individual manufacturing drawings need verification in the original scan. Do not issue a rotor drawing from this table alone.

Missing to call any new FD3 manufacturing package complete: original dimensioned cover/base-disc/slot/bush drawings; shaft and spigot fits and concentricity; complete reinforcement and adhesive specification; original turbine and NGV profiles and angular definitions; liner geometry and complete hole coordinates; bearing product/clearance/preload; tolerances, hot clearances, material condition, rotor balance and acceptance limits. A 3D model or STL found on an aggregator does not establish any of these or prove a running engine.

## Why Kamps/KJ66 are not direct-fabricated fan solutions

[GTBA Kamps](https://www.gtba.co.uk/engine_designs/kamps.php): 110 mm diameter, 235 mm length, 50 N, 103,000 rpm, 1.140 kg; uses KKK No.2018 turbocharger compressor. Turbine revisions include hand-ground and cast wheels. Original and revised bearings/combustors differ. Book/plans no longer supplied by GTBA.

[GTBA KJ66](https://www.gtba.co.uk/engine_designs/kj66.php): 110 mm diameter, 240 mm length, 75 N, 117,000 rpm, 0.93 kg; compressor KKK5326 2018/2019 and cast Inconel 713 turbine. GTBA states its plans are no longer available. Substituting an independently designed impeller loses the reported engine performance and requires a new matched compressor/turbine design.

## Bob Englar PDF audit

[BUILD YOUR OWN RC TURBINE ENGINE, Bob Englar](https://www.jmaireland.com/build%20your%20own%20turbine.pdf), 16 physical PDF pages, printed from an older site on 16 December 2010. Useful build notes and pictures refer repeatedly to separate AutoCAD drawings and templates. All 16 pages were subsequently inspected visually through remote PDF rendering: overview cross-sections, photographs, notes and parts lists are present, but the referenced full component drawing/template package is absent. The PDF has no embedded attachments; hyperlink metadata has no CAD/drawing download link. See `turbojet_visual_audit.md` for retrieval evidence and scope.

Verified numeric facts, by physical PDF page (one-based):

| Item | Stated value | Page | Limitation |
|---|---:|---:|---|
| Diffuser wedge/front mating-face slope | 6° | 2 | A machining-face slope, not complete vane angles or a diffuser design |
| Reported prototype thrust | 6 kgf (approximately 58.8 N) | 2 | Reported case pressure 0.9 bar, EGT about 500 °C, engine mass 1.2 kg; not a 600 s endurance result |
| Maximum shaft dimensional tolerance in prose | 0.005 mm | 2 | Missing nominal stepped diameters and complete fit specification |
| Typical case inside diameters | 107.4 or 108 mm | 2 | Brand-dependent; author requires actual case measurement |
| Rear case opening | diameter 68 mm | 3 | Depends on this specific NGV/shroud design |
| Updated vaporizer length | 64 mm | 12 | Original drawing must be brought to the same revision |
| Compressor/shroud clearance target in prose | no more than 0.1 mm | 12 | Do not transfer to a different rotor; hot clearance and geometry still required |
| D608 ceramic bearing nominal geometry in old price list | 8 × 22 × 7 mm | 16 | Geometry alone does not establish speed rating, clearance, preload or lubrication |

Internal conflicts: opening prose specifies a 4140 shaft and cast Inconel 713 KJ66 turbine; appended materials table instead lists class-12.9 screw steel and ready-made Inconel 601 turbine. Six vaporizer sticks in the parts table conflict with inserted build commentary discussing twelve sticks. Compressor part numbers differ between prose and table. Treat this as mixed revision/variant evidence; do not silently combine it into a manufacturing BOM. Its historic US dollar price lists are not current procurement evidence.

The author explicitly rejects hand balancing for high-performance operation and points to specialist rotor balancing. Do not convert its ambiguous historical balancing units into a new acceptance limit without checking the original and the balancing provider's specification.

## Load implications, explicitly hypothetical

For total mass 30 kg, still air, rho=1.225 kg/m³, v=15 m/s: T_hold=Crr*m*g+0.5*rho*CdA*v². With Crr=0.01 and CdA=0.10 m², T_hold=16.72 N. Thus a historical 22–24 N class FD3 is not ruled out by force balance for a sufficiently low-drag cart, but moving net thrust and 600 s operation are unproven. With Crr=0.02 and CdA=0.30 m², T_hold=47.23 N, already above the FD3 reported maximum. Reducing cart drag is a condition, not a demonstrated result.

Uniform acceleration adds m*15/t_a N at the end of the ramp: 45 N for 10 s or 15 N for 30 s. Nominal 47.23 N holding case therefore needs 92.23 N or 62.23 N respectively at 15 m/s. 600 s at 15 m/s travels 9 km. Do not promise that any documented historical engine design meets speed, endurance and KRW 500,000 together; machining/rotor materials, specialist balancing, instrumentation, fuel and failed iterations remain unpriced.

NASA primary equation sources: [drag](https://www1.grc.nasa.gov/beginners-guide-to-aeronautics/drag-equation/), [thrust and F=ma](https://www1.grc.nasa.gov/beginners-guide-to-aeronautics/thrust-force/), [TSFC definition](https://www.grc.nasa.gov/www/k-12/airplane/sfc.html).
