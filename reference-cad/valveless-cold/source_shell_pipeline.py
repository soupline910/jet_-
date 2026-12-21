#!/usr/bin/env python3
"""Source-driven cylinder/frustum shell CAD and geometric flat development.

Usage: python source_shell_pipeline.py input.json --out output_directory

The JSON is a nonempty part array, or {"parts": [...]}. Each part requires
part_id, type (cylinder/frustum), length_mm, wall_thickness_mm, source_url,
source_figure_or_page, and explicit seam_allowance_mm=0. Cylinders require
outer_diameter_mm; frustums require start_outer_diameter_mm and
end_outer_diameter_mm. No dimensions, sources, or seam allowances are inferred.

This computes nominal geometric shells and neutral mid-surface developments.
It does not verify cited documents or validate a material, forming/joining
process, trim allowance, load rating, or assembly. PNG files are previews;
DXF and SVG use exact analytic boundaries in millimetres.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re
import sys
from typing import Any
from urllib.parse import urlsplit
from xml.sax.saxutils import escape


class InputError(ValueError):
    """A cited part cannot be interpreted without inventing missing information."""


@dataclass(frozen=True)
class PartSpec:
    inputs: dict[str, Any]
    part_id: str
    part_type: str
    length: float
    thickness: float
    outer_r0: float
    outer_r1: float
    radial_offset: float

    @property
    def inner_r0(self) -> float:
        return self.outer_r0 - self.radial_offset

    @property
    def inner_r1(self) -> float:
        return self.outer_r1 - self.radial_offset

    @property
    def neutral_r0(self) -> float:
        return self.outer_r0 - self.radial_offset / 2

    @property
    def neutral_r1(self) -> float:
        return self.outer_r1 - self.radial_offset / 2


def _number(raw: dict[str, Any], key: str, *, zero_allowed: bool = False) -> float:
    value = raw.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise InputError(f"{key} must be an explicit finite numeric value")
    try:
        number = float(value)
    except (OverflowError, ValueError) as exc:
        raise InputError(f"{key} must be finite") from exc
    if not math.isfinite(number) or number < 0 or (number == 0 and not zero_allowed):
        comparison = ">= 0" if zero_allowed else "> 0"
        raise InputError(f"{key} must be finite and {comparison}")
    return number


def validate_part(raw: Any) -> PartSpec:
    if not isinstance(raw, dict):
        raise InputError("Each part must be a JSON object")
    part_id = raw.get("part_id")
    if not isinstance(part_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", part_id):
        raise InputError("part_id must be 1–64 filename-safe letters, digits, underscores or hyphens")
    part_type = raw.get("type")
    if part_type not in ("cylinder", "frustum"):
        raise InputError(f"{part_id}: type must be 'cylinder' or 'frustum'")
    url = raw.get("source_url")
    if not isinstance(url, str) or not url.strip():
        raise InputError(f"{part_id}: source_url is required")
    try:
        parsed = urlsplit(url)
    except ValueError as exc:
        raise InputError(f"{part_id}: source_url must be an HTTP(S) URL") from exc
    if parsed.scheme not in ("http", "https") or not parsed.netloc or any(c.isspace() for c in url):
        raise InputError(f"{part_id}: source_url must be an HTTP(S) URL")
    figure = raw.get("source_figure_or_page")
    if not isinstance(figure, str) or not figure.strip():
        raise InputError(f"{part_id}: source_figure_or_page is required as nonempty text")
    seam = _number(raw, "seam_allowance_mm", zero_allowed=True)
    if seam != 0:
        raise InputError(f"{part_id}: nonzero seam_allowance_mm is not implemented; do not substitute zero")
    # Optional explicit edge allowance is supported only as a recorded zero.
    if "edge_allowance_mm" in raw and _number(raw, "edge_allowance_mm", zero_allowed=True) != 0:
        raise InputError(f"{part_id}: nonzero edge_allowance_mm is not implemented")
    length = _number(raw, "length_mm")
    thickness = _number(raw, "wall_thickness_mm")
    if part_type == "cylinder":
        if "start_outer_diameter_mm" in raw or "end_outer_diameter_mm" in raw:
            raise InputError(f"{part_id}: cylinder takes outer_diameter_mm, not frustum diameter fields")
        r0 = r1 = _number(raw, "outer_diameter_mm") / 2
    else:
        if "outer_diameter_mm" in raw:
            raise InputError(f"{part_id}: frustum takes start/end outer diameter fields")
        r0 = _number(raw, "start_outer_diameter_mm") / 2
        r1 = _number(raw, "end_outer_diameter_mm") / 2
    slope = (r1 - r0) / length
    radial_offset = thickness * math.hypot(1.0, slope)
    if not math.isfinite(radial_offset):
        raise InputError(f"{part_id}: dimensions produce a nonfinite normal wall offset")
    if min(r0, r1) - radial_offset <= 0:
        raise InputError(f"{part_id}: wall_thickness_mm leaves a nonpositive inner radius")
    return PartSpec(dict(raw), part_id, part_type, length, thickness, r0, r1, radial_offset)


def load_parts(path: Path) -> list[PartSpec]:
    def reject_constant(value: str) -> None:
        raise InputError(f"JSON contains nonfinite value {value}")
    data = json.loads(path.read_text(encoding="utf-8"), parse_constant=reject_constant)
    raw_parts = data.get("parts") if isinstance(data, dict) else data
    if not isinstance(raw_parts, list) or not raw_parts:
        raise InputError("Input must be a nonempty part array or an object containing a nonempty 'parts' array")
    parts = [validate_part(raw) for raw in raw_parts]
    seen: set[str] = set()
    for part in parts:
        key = part.part_id.casefold()
        if key in seen:
            raise InputError(f"Duplicate part_id: {part.part_id}")
        seen.add(key)
    return parts


def calculate_development(part: PartSpec) -> dict[str, Any]:
    r0, r1 = part.neutral_r0, part.neutral_r1
    dr = abs(part.outer_r1 - part.outer_r0)
    slant = math.hypot(part.length, dr)
    calc: dict[str, Any] = {
        "neutral_surface_assumption": "mid-thickness; neutral offset = 0.5 * normal wall thickness",
        "outer_start_radius_mm": part.outer_r0,
        "outer_end_radius_mm": part.outer_r1,
        "inner_start_radius_mm": part.inner_r0,
        "inner_end_radius_mm": part.inner_r1,
        "normal_wall_thickness_mm": part.thickness,
        "radial_wall_offset_mm": part.radial_offset,
        "wall_offset_formula": "t * sqrt(1 + ((r_outer_end - r_outer_start) / L)^2)",
        "neutral_start_radius_mm": r0,
        "neutral_end_radius_mm": r1,
        "axial_length_mm": part.length,
        "slant_length_mm": slant,
        "seam_allowance_mm": part.inputs["seam_allowance_mm"],
        "edge_allowance_mm": part.inputs.get("edge_allowance_mm"),
        "edge_allowance_status": "explicit zero" if "edge_allowance_mm" in part.inputs else "unspecified; geometric boundary only",
    }
    if dr == 0:
        width = 2 * math.pi * r0
        calc.update(pattern_type="rectangle", neutral_diameter_mm=2 * r0,
                    circumference_mm=width, flat_width_mm=width, flat_height_mm=part.length,
                    flat_area_mm2=width * part.length,
                    rectangle_formula="width = pi * (OD - t); height = L",
                    flat_coordinate_description="X circumferential, Y axial; start/end at Y=0/L")
    else:
        inner_sector = min(r0, r1) * slant / dr
        outer_sector = max(r0, r1) * slant / dr
        angle = 2 * math.pi * dr / slant
        if not all(math.isfinite(n) for n in (inner_sector, outer_sector, angle)):
            raise InputError(f"{part.part_id}: nonfinite sector development")
        if math.ulp(outer_sector) > 1e-5:
            raise InputError(f"{part.part_id}: taper is too small for reliable double-precision sector export")
        calc.update(pattern_type="annular_sector", sector_inner_radius_mm=inner_sector,
                    sector_outer_radius_mm=outer_sector, sector_angle_rad=angle,
                    sector_angle_deg=math.degrees(angle),
                    radius_difference_mm=dr, flat_area_mm2=math.pi * (r0 + r1) * slant,
                    sector_formula="S=hypot(L, abs(r1-r0)); R_i=r_i*S/abs(r1-r0); angle=2*pi*abs(r1-r0)/S",
                    start_end_mapping={"X=0": "outer_arc" if r0 > r1 else "inner_arc",
                                       "X=L": "outer_arc" if r1 > r0 else "inner_arc"},
                    flat_coordinate_description="Annular sector symmetric about +X; translated to nonnegative bounding box")
    return calc


def build_solid(part: PartSpec):
    import cadquery as cq
    shape = (cq.Workplane("XY")
             .polyline([(0, part.outer_r0), (part.length, part.outer_r1),
                        (part.length, part.inner_r1), (0, part.inner_r0)])
             .close().revolve(360, (0, 0), (1, 0)).val())
    if not shape.isValid() or len(shape.Solids()) != 1 or shape.Volume() <= 0:
        raise InputError(f"{part.part_id}: CAD kernel could not construct one valid positive-volume shell")
    return shape


def _flat_geometry(calc: dict[str, Any]) -> dict[str, Any]:
    if calc["pattern_type"] == "rectangle":
        w, h = calc["flat_width_mm"], calc["flat_height_mm"]
        return {"kind": "rectangle", "width": w, "height": h,
                "points": [(0.0, 0.0), (w, 0.0), (w, h), (0.0, h)]}
    ri, ro = calc["sector_inner_radius_mm"], calc["sector_outer_radius_mm"]
    half = calc["sector_angle_rad"] / 2
    start, end = -half, half
    angles = [start, end]
    for k in range(-2, 3):
        a = k * math.pi / 2
        if start <= a <= end:
            angles.append(a)
    samples = [(r * math.cos(a), r * math.sin(a)) for r in (ri, ro) for a in angles]
    xmin, xmax = min(x for x, _ in samples), max(x for x, _ in samples)
    ymin, ymax = min(y for _, y in samples), max(y for _, y in samples)
    center = (-xmin, -ymin)
    def point(radius: float, angle: float) -> tuple[float, float]:
        return (radius * math.cos(angle) + center[0], radius * math.sin(angle) + center[1])
    return {"kind": "annular_sector", "width": xmax - xmin, "height": ymax - ymin,
            "center": center, "inner_radius": ri, "outer_radius": ro,
            "start_rad": start, "end_rad": end,
            "outer_start": point(ro, start), "outer_end": point(ro, end),
            "inner_start": point(ri, start), "inner_end": point(ri, end)}


def export_flat(folder: Path, part_id: str, flat: dict[str, Any], calc: dict[str, Any]) -> None:
    import ezdxf
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    doc = ezdxf.new("R2010")
    doc.units = 4  # millimetres
    doc.header["$MEASUREMENT"] = 1
    doc.layers.new("CUT", dxfattribs={"color": 7})
    model = doc.modelspace()
    attr = {"layer": "CUT"}
    if flat["kind"] == "rectangle":
        points = flat["points"]
        model.add_lwpolyline(points, close=True, dxfattribs=attr)
        path = "M " + " L ".join(f"{x:.17g},{y:.17g}" for x, y in points) + " Z"
        preview = np.asarray(points + [points[0]])
    else:
        c = flat["center"]
        start = math.degrees(flat["start_rad"]) % 360
        end = math.degrees(flat["end_rad"]) % 360
        for radius in (flat["inner_radius"], flat["outer_radius"]):
            model.add_arc(c, radius, start_angle=start, end_angle=end, dxfattribs=attr)
        model.add_line(flat["inner_start"], flat["outer_start"], dxfattribs=attr)
        model.add_line(flat["inner_end"], flat["outer_end"], dxfattribs=attr)
        os, oe, ie, ins = (flat[key] for key in ("outer_start", "outer_end", "inner_end", "inner_start"))
        ro, ri = flat["outer_radius"], flat["inner_radius"]
        large = int(calc["sector_angle_rad"] > math.pi)
        path = (f"M {os[0]:.17g},{os[1]:.17g} "
                f"A {ro:.17g},{ro:.17g} 0 {large} 1 {oe[0]:.17g},{oe[1]:.17g} "
                f"L {ie[0]:.17g},{ie[1]:.17g} "
                f"A {ri:.17g},{ri:.17g} 0 {large} 0 {ins[0]:.17g},{ins[1]:.17g} Z")
        a = np.linspace(flat["start_rad"], flat["end_rad"], 721)
        outer = np.column_stack((ro * np.cos(a) + c[0], ro * np.sin(a) + c[1]))
        inner = np.column_stack((ri * np.cos(a[::-1]) + c[0], ri * np.sin(a[::-1]) + c[1]))
        preview = np.vstack((outer, inner, outer[:1]))
    doc.saveas(folder / f"{part_id}_flat.dxf")
    margin = 1.0
    width, height = flat["width"] + 2 * margin, flat["height"] + 2 * margin
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.17g}mm" '
           f'height="{height:.17g}mm" viewBox="{-margin} {-margin} {width:.17g} {height:.17g}">\n'
           f"<title>{escape(part_id)} — geometric neutral mid-surface development</title>\n"
           "<desc>One SVG unit equals one millimetre. Seam allowance is explicitly zero. "
           "Material and manufacturing process have not been validated.</desc>\n"
           f'<path d="{path}" fill="none" stroke="black" stroke-width="0.18"/>\n</svg>\n')
    (folder / f"{part_id}_flat.svg").write_text(svg, encoding="utf-8")
    fig, ax = plt.subplots(figsize=(8, 5), dpi=150)
    ax.plot(preview[:, 0], preview[:, 1], color="#15364a", linewidth=1.3)
    ax.set_aspect("equal", adjustable="datalim")
    ax.set_xlabel("Flat X (mm)")
    ax.set_ylabel("Flat Y (mm)")
    ax.set_title(f"{part_id}: geometric flat development\nPNG preview; DXF/SVG contain exact boundaries")
    ax.grid(True, linewidth=0.4, alpha=0.3)
    fig.tight_layout()
    fig.savefig(folder / f"{part_id}_flat.png")
    plt.close(fig)


def generate_parts(parts: list[PartSpec], output: Path) -> list[dict[str, Any]]:
    import cadquery as cq
    from source_part_sheet import export_part_sheet
    # Validate calculations and CAD for every input before creating output files.
    prepared = [(part, calculate_development(part), build_solid(part)) for part in parts]
    manifests = []
    for part, calc, solid in prepared:
        flat = _flat_geometry(calc)
        if flat["width"] <= 0 or flat["height"] <= 0:
            raise InputError(f"{part.part_id}: flat development has nonpositive bounds")
        folder = output / part.part_id
        folder.mkdir(parents=True, exist_ok=True)
        cq.exporters.export(solid, str(folder / f"{part.part_id}.step"))
        export_flat(folder, part.part_id, flat, calc)
        export_part_sheet(folder, part, calc, flat)
        box = solid.BoundingBox()
        metadata = {
            "schema_version": 1,
            "part_id": part.part_id,
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "units": "mm",
            "inputs": part.inputs,
            "source_citation_status": "supplied by caller; document and quoted dimensions not independently verified",
            "source_flat_pattern_applied": False,
            "source_flat_pattern_status": "retained separately in inputs; does not override calculated neutral development",
            "manufacture_validated": False,
            "limitations": [
                "Neutral mid-thickness is an explicit geometric assumption, not a material/process neutral-axis validation.",
                "Only explicitly zero seam allowance is accepted; nonzero offsets are not implemented.",
                "Edge/trim allowance is unresolved unless explicit edge_allowance_mm=0 is supplied.",
                "Forming, joining, kerf, shrinkage, tolerance and material requirements require separate validation.",
                "No holes, flanges, mounting interfaces or additional components are generated.",
                "PNG is a scaled preview; analytic DXF/SVG boundaries are in millimetres.",
            ],
            "local_coordinate_system": {"axis": "X", "start_x_mm": 0, "end_x_mm": part.length,
                                        "section_center_y_mm": 0, "section_center_z_mm": 0},
            "bounding_box_mm": {"xmin": box.xmin, "xmax": box.xmax, "ymin": box.ymin, "ymax": box.ymax,
                                "zmin": box.zmin, "zmax": box.zmax,
                                "x_length": box.xlen, "y_length": box.ylen, "z_length": box.zlen},
            "solid_volume_mm3": solid.Volume(),
            "calculation": calc,
            "flat_bounding_box_mm": {"xmin": 0, "ymin": 0, "xmax": flat["width"], "ymax": flat["height"]},
            "svg_paper_margin_mm": 1.0,
            "files": {"step": f"{part.part_id}.step", "dxf": f"{part.part_id}_flat.dxf",
                      "svg": f"{part.part_id}_flat.svg", "png": f"{part.part_id}_flat.png",
                      "sheet_pdf": f"{part.part_id}_sheet.pdf", "sheet_svg": f"{part.part_id}_sheet.svg",
                      "sheet_png": f"{part.part_id}_sheet.png"},
        }
        (folder / "metadata.json").write_text(json.dumps(metadata, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        manifests.append({"part_id": part.part_id, "directory": str(folder), "manufacture_validated": False})
    return manifests


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("input_json", type=Path)
    parser.add_argument("--out", "--output-dir", dest="output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        parts = load_parts(args.input_json)
        result = generate_parts(parts, args.output)
    except (InputError, OSError, json.JSONDecodeError) as exc:
        print(f"Input/export error: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"CAD/export error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 3
    print(json.dumps({"parts": result, "manufacture_validated": False}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
