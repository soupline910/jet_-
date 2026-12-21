# C3 actual-mesh air connectivity

The unchanged C3 saved mesh has continuous air-space routes from the intake, between the swept symbolic impeller blades, around the solid backplate circumference, through the diffuser return, and into the annular combustor through actual dome or liner openings. No topology change is required to establish those connections.

The yellow backplate is solid at x142..150mm and r<=approximately70mm. It blocks a straight axial line behind the impeller. The demonstrated route turns radially outward at x138mm, reaches r80mm before the x142mm backplate face, and then turns axially. The front shroud ends at x134mm, leaving approximately8mm axial height before that face. Near x145..150, the intended outer return corridor runs between r78 and84mm, approximately6mm radially. These are geometric gaps, not flow-capacity validation.

There are20 independently checked full intake-origin route polylines: dome, outer primary, outer dilution, inner primary and inner dilution routes at each of the four retained-side port centers (-75,-30,+15,+60deg). Every segment has zero actual physical-mesh surface intersections. Dense points at intervals no longer than0.25mm classify outside all materials in all three independent odd/even ray directions. All49 physical meshes are closed after the1e-4mm analysis-only weld. The smallest sampled distance from a full route to any actual triangle is1.4934mm; subtracting half the sample spacing gives a1.3684mm conservative lower bound between samples.

Every full route stays in y>0, r<=80mm, x15..370mm. The casing inner facet apothem is at least86.970mm. Thus neither the absent visual half, exterior, seam nor fuel-feed casing opening supplies an artificial bypass. Inner-liner routes turn into the inner plenum through the existing unsealed x220..228mm gap ahead of the dome, avoiding the injector with a short angular detour. This gap provides connection but does not establish a validated air split or sealing design.

Four fixed-azimuth1mm occupancy grids were also examined, requiring0.75mm clearance at nodes. Planes -27 and+63deg find a route; planes -72 and+18deg do not. These failures arise because a swept blade cuts a fixed-angle plane. They do not establish3D disconnection: the four curved full routes traverse between blades and pass. The successful grid paths enter through dilution openings, so the explicit full routes supply the dome-entry evidence.

The wall controls demonstrate actual occlusion: axial lines atr25/50/65/69mm hit the backplate atx142; between-port lines hit the dome and liners. A separate r85mm axial probe has no surface crossing while being inside the outer return wall, exposing why an empty ray alone is insufficient evidence of free air space.

Use `full_routes_20_mm.json` for the overlay. Original Blender coordinates are millimetres, the engine axis isX, center(y0,z90), retained sidey>0. `connectivity_summary.json` contains aggregate results; `connectivity_result.json` and `radial_and_axial_wall_probes.json` contain detailed samples and controls.

Reproduce with Blender4.3.2 (binary here `/usr/bin/blender`):

```bash
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 /usr/bin/blender -b -t 2 --factory-startup \
  --python probe_connectivity.py -- \
  --blend /path/to/C3_local_fuel_clearance.blend --out /path/to/output
```

The source SHA256 is `bdf6aa250309b77f3f68e3e2fbf6dc84f057f31976bced4c83e860defb4cb900`; the fresh run verified the same hash before and after. No save operation occurs. Numerical tolerances are1e-4mm analysis weld,1e-3mm ray advance, and Blender floating-point BVH. These results prove finite-clearance geometric connectivity of the saved concept, not adequate mass flow, pressure recovery, blade aerodynamics, combustion, or engine performance.
