# C7 exact CAD interface proposal

Status: implementation contract for frozen root master C7-VL-MC-S15-R1, SHA256
`8ca402aa73bad6076f3a043d9ae8d182d15407c93b94ac2c8b6397743f480146`.
The master file owns all
physical dimensions, material and process choices. C1–C6 and ThreeJS are read-only.

## Construction and units

Create separate OpenCascade B-rep solids for physical parts; do not fuse the
assembly in a way that conceals fabrication interfaces. Cylinders and cones use
analytic surfaces; the 180° return uses an exact torus. Preserve C5's nominal
internal gas path unless the master explicitly changes it. STEP coordinates are
millimetres. Tessellated Blender and GLB coordinates are metres (multiply STEP mm
by 0.001), Blender `scale_length=1`, displayed length unit millimetres. GLB uses
the standard Y-up export transform and must be read back into assembly Z-up for
comparison.

Each physical part has a local datum, a local-to-assembly homogeneous transform
and both local and assembled STEP exports. Local exports can be manufactured and
assembled from their explicit transform; assembled exports are convenience files.
Named assembly exports preserve one solid per part. Weld beads and root gaps
must not be silently invented or replaced with a fused nominal wall.

## Frozen IDs and nominal datums

IDs match the frozen master. Coordinates in this table are the existing C5
minimum-change geometry in mm, retained by the new master.

| ID | Part | Local datum in assembly XYZ mm | Local principal direction |
|---|---|---|---|
| P001 | Chamber | (170, -90, 200) | +X, axial length 300 |
| P002 | Rear transition | (125, -90, 200) | +X, axial length 45 |
| P003 | Return bend | (125, 0, 200) | XY centreline, left half, CLR 90 |
| P004 | Tail straight | (125, +90, 200) | +X, axial length 1275 |
| P005 | Intake transition | (470, -90, 200) | +X, axial length 70 |
| P006 | Intake straight | (540, -90, 200) | +X, axial length 180 |
| P007 | Capped service stub | (245, -90, 254) at internal tip | +Z |
| P008 | Physical service cap | (245, -90, 280) | +Z, thickness 1 |

The master specifies one continuous 180° mandrel return; P003 is one part. No
segmented elbow or half-shell substitution is modeled. A physical CAD stand is
not generated because the master supplies an interface concept without complete
fixture dimensions or loads.

## Frozen thickness and service conventions

For a cone with inner-radius slope k=dr/dx, true normal sheet thickness t has
radial offset `t*sqrt(1+k*k)`. At frozen t=1.5 mm this is 1.7407693063 mm for the rear cone
and 1.6916700178 mm for the intake cone. The radial increments exceed the
straight-wall1.5 mm by0.2407693063 mm and0.1916700178 mm respectively. The master selects true normal thickness, X-normal end trims and retained
outer-rim steps. These are stated in the feature catalog.

C5's service stub has OD 6, ID 3, internal tip Z=254, end Z=280 and a 1 mm cap.
The frozen master retains those absolute stub and cap positions, with a new
22.5 mm exterior stand-off from chamber outer Z=257.5. P007 OD6/ID3 gives its own
1.5 mm wall; P008 is a 1 mm disk. The master distinguishes the capped cold-service
feature from any future working fuel or ignition interface. No atomizer is
inferred from this geometry.

## Output contract

`part_catalog.json` is the machine-readable source for drawings and downstream
validation. It records:

- schema, master path and SHA256, generator and source-baseline SHA256;
- units, global datum and view axes;
- part ID/name/role, quantity, master reference and procurement/process status;
- local-to-assembly 4×4 transform and part-local axes;
- analytic feature definitions, feature points and section profiles;
- overall and local bounds, volume, area, solid count and B-rep validity;
- inner/outer diameters, nominal normal thickness and actual radial thickness;
- physical joints with IDs, nominal station planes and adjoining part IDs;
- required assembly positions, local and assembled STEP file paths;
- optional fixture dimensions without implying test or hot-run validation.

`drawing_features.json` is a reduced contract containing named datums, planes,
points, section radii, dimension values and references, and part bounds. All
dimensions are pulled from the master or calculated from its analytic geometry.
Every section plane and weld-interface ID is stable across regeneration.

`mesh_payload.json` records tessellated physical geometry in SI, per-part names,
topology and transform provenance. The Blender importer creates physical full360,
a separately tagged presentation cutaway, and a distinct gas/boundary role. The
cutaway never substitutes for the physical geometry or STEP source.

The gas path consists of a closed mathematical volume plus its extracted wall
shell and separate inlet/tail mouth-cap faces. Mouth caps close the calculation
domain, not the metal assembly. They are named `F002` and `F003` and have
outward normals +X. The cap-free fluid wall has its own shell role and is not
described as a valid closed solid.

## Verification contract

1. Analytic profile continuity, section areas, lengths, return radius, volumes
   and bounding boxes are compared with the exact B-rep.
2. Physical parts have positive volume, valid B-rep and their declared solid
   count. Assembly parts remain separate. Intentional touching surfaces and
   process allowances are explicitly distinguished.
3. Fresh STEP import checks B-rep validity, solid count, volume and bounds.
4. Tessellated volumes, bounds and surface-distance deviations are compared
   with exact B-rep, with declared absolute and relative tolerances.
5. Fresh Blender reopen and GLB readback compare saved physical part geometry,
   roles, units, body/mesh counts and transforms with the source payload.
6. Every output has the frozen-master SHA. Failed attempts and diagnostic logs
   are retained under this directory. Passing geometry checks does not approve
   fabrication, material, welds, combustion, performance or hot operation.
