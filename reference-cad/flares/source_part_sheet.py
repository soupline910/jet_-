"""Dimensioned A3 sheets for cited geometric shell primitives, not fabrication release."""
from __future__ import annotations

import json
import math
from pathlib import Path
import textwrap
import xml.etree.ElementTree as ET


def _fmt(value: float) -> str:
    return f"{value:.10g}"


def _dimension(ax, p0, p1, label, offset=(0, 0), rotation=0):
    q0 = (p0[0] + offset[0], p0[1] + offset[1])
    q1 = (p1[0] + offset[0], p1[1] + offset[1])
    for p, q in ((p0, q0), (p1, q1)):
        ax.plot([p[0], q[0]], [p[1], q[1]], color="#66747e", linewidth=0.5)
    ax.annotate("", xy=q0, xytext=q1,
                arrowprops={"arrowstyle": "<->", "lw": 0.7, "mutation_scale": 7})
    ax.text((q0[0] + q1[0]) / 2, (q0[1] + q1[1]) / 2, label,
            fontsize=8, rotation=rotation, ha="center", va="center", parse_math=False,
            bbox={"facecolor": "white", "edgecolor": "none", "pad": 1.5})


def _wrapped(text: str, width: int = 92) -> str:
    return "\n".join(textwrap.fill(line, width=width, replace_whitespace=False)
                     if line else "" for line in text.splitlines())


def export_part_sheet(folder: Path, part, calc: dict, flat: dict) -> None:
    """Use the already validated spec/calculation; infer no dimensions or positions."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon, Rectangle
    import numpy as np

    with matplotlib.rc_context({"svg.fonttype": "none", "font.family": "DejaVu Sans"}):
        fig = plt.figure(figsize=(420 / 25.4, 297 / 25.4), dpi=150)
        page = fig.add_axes([0, 0, 1, 1])
        page.set(xlim=(0, 420), ylim=(0, 297))
        page.axis("off")
        page.add_patch(Rectangle((5, 5), 410, 287, facecolor="none", edgecolor="#253949", linewidth=0.8))
        page.text(12, 282, f"{part.part_id}  |  DIMENSIONED GEOMETRIC PART SHEET", fontsize=15,
                  weight="bold", color="#15364a", parse_math=False)
        page.text(12, 270, "CALCULATED NEUTRAL MID-SURFACE  |  GEOMETRIC DEVELOPMENT  |  FABRICATION RELEASE PENDING", fontsize=10,
                  weight="bold", color="#963d12", parse_math=False)
        page.text(12, 260, "Dimensions in mm. Diagrams scaled to fit; dimensions govern. Local shell axis X=0 to L.",
                  fontsize=8.5, parse_math=False)
        page.plot([12, 408], [254, 254], color="#aab7be", linewidth=0.5)
        page.text(12, 247, "SECTION ALONG LOCAL X", fontsize=10, weight="bold")
        page.text(214, 247, "CALCULATED NEUTRAL FLAT DEVELOPMENT", fontsize=10, weight="bold")

        section = fig.add_axes([16 / 420, 132 / 297, 189 / 420, 105 / 297])
        section.axis("off")
        length, r0, r1 = part.length, part.outer_r0, part.outer_r1
        i0, i1 = part.inner_r0, part.inner_r1
        for sign in (1, -1):
            coords = [(0, sign * r0), (length, sign * r1),
                      (length, sign * i1), (0, sign * i0)]
            section.add_patch(Polygon(coords, closed=True, facecolor="#dce6eb", edgecolor="#15364a",
                                      linewidth=0.8, hatch="///"))
        extent = max(length, 2 * max(r0, r1))
        padding = extent * 0.17
        section.plot([-padding * 0.4, length + padding * 0.4], [0, 0],
                     color="#718897", linewidth=0.5, linestyle="-.")
        _dimension(section, (0, -max(r0, r1)), (length, -max(r0, r1)),
                   f"L = {_fmt(length)} mm", offset=(0, -padding))
        _dimension(section, (0, -r0), (0, r0), f"Start OD = {_fmt(2 * r0)} mm",
                   offset=(-padding, 0), rotation=90)
        _dimension(section, (length, -r1), (length, r1), f"End OD = {_fmt(2 * r1)} mm",
                   offset=(padding, 0), rotation=90)
        slope = (r1 - r0) / length
        factor = math.hypot(1, slope)
        outer = (length / 2, (r0 + r1) / 2)
        inner = (outer[0] + part.thickness * slope / factor,
                 outer[1] - part.thickness / factor)
        _dimension(section, outer, inner, "")
        section.annotate(f"Normal wall t = {_fmt(part.thickness)} mm",
                         xy=((outer[0] + inner[0]) / 2, (outer[1] + inner[1]) / 2),
                         xytext=(length * 0.12, max(r0, r1) + padding * 0.72),
                         fontsize=8, ha="left", parse_math=False,
                         arrowprops={"arrowstyle": "->", "lw": 0.7, "mutation_scale": 7})
        section.text(0, -padding * 0.13, "X=0", fontsize=7, ha="left")
        section.text(length, -padding * 0.13, "X=L", fontsize=7, ha="right")
        section.set_xlim(-padding * 1.65, length + padding * 1.7)
        section.set_ylim(-max(r0, r1) - padding * 1.7, max(r0, r1) + padding * 1.7)
        section.set_aspect("equal", adjustable="box")

        developed = fig.add_axes([215 / 420, 132 / 297, 188 / 420, 105 / 297])
        developed.axis("off")
        width, height = flat["width"], flat["height"]
        span = max(width, height)
        pad = span * 0.12
        if flat["kind"] == "rectangle":
            developed.add_patch(Polygon(flat["points"], closed=True, facecolor="#eef3f5",
                                        edgecolor="#15364a", linewidth=0.9))
            _dimension(developed, (0, 0), (width, 0), f"W = {_fmt(width)} mm", offset=(0, -pad))
            _dimension(developed, (width, 0), (width, height), f"L = {_fmt(height)} mm",
                       offset=(pad, 0), rotation=90)
            developed.text(width / 2, height / 2,
                           f"Neutral diameter = {_fmt(calc['neutral_diameter_mm'])} mm\nW = pi * (OD - t)",
                           fontsize=8, ha="center", va="center", parse_math=False)
        else:
            ri, ro, c = flat["inner_radius"], flat["outer_radius"], flat["center"]
            a = np.linspace(flat["start_rad"], flat["end_rad"], 721)
            outer_arc = np.column_stack((ro * np.cos(a) + c[0], ro * np.sin(a) + c[1]))
            inner_arc = np.column_stack((ri * np.cos(a[::-1]) + c[0], ri * np.sin(a[::-1]) + c[1]))
            developed.add_patch(Polygon(np.vstack((outer_arc, inner_arc)), closed=True,
                                        facecolor="#eef3f5", edgecolor="#15364a", linewidth=0.9))
            callouts = [
                (f"Outer radius R_o = {_fmt(ro)} mm", (ro + c[0], c[1]),
                 (width * 0.50, height + pad * 0.72)),
                (f"Inner radius R_i = {_fmt(ri)} mm", (ri + c[0], c[1]),
                 (width * 0.45, -pad * 0.90)),
                (f"Angle = {_fmt(calc['sector_angle_deg'])} deg", flat["outer_end"],
                 (width * 0.58, height * 0.75)),
            ]
            for label, anchor, label_at in callouts:
                developed.annotate(label, xy=anchor, xytext=label_at,
                                   fontsize=8, ha="center", parse_math=False,
                                   arrowprops={"arrowstyle": "->", "lw": 0.7, "mutation_scale": 7},
                                   bbox={"facecolor": "white", "edgecolor": "none", "pad": 1.5})
            developed.text(width * 0.55, height * 0.40,
                           f"Slant S = {_fmt(calc['slant_length_mm'])} mm\n"
                           f"X=0: {calc['start_end_mapping']['X=0']}\nX=L: {calc['start_end_mapping']['X=L']}",
                           fontsize=7.5, ha="center", parse_math=False,
                           bbox={"facecolor": "white", "edgecolor": "none", "pad": 1.5})
        developed.set_xlim(-pad * 1.4, width + pad * 1.65)
        developed.set_ylim(-pad * 1.8, height + pad * 1.8)
        developed.set_aspect("equal", adjustable="box")

        page.plot([12, 408], [125, 125], color="#aab7be", linewidth=0.5)
        page.text(12, 117, "SOURCE AND RELEASE NOTES", fontsize=9, weight="bold")
        page.text(214, 117, "EXACT SUPPLIED INPUTS (JSON)", fontsize=9, weight="bold")
        material = part.inputs.get("material", "UNSPECIFIED")
        if not isinstance(material, str):
            material = json.dumps(material, ensure_ascii=False)
        seam_note = "No seam allowance: explicitly supplied 0 mm."
        edge_note = ("No edge allowance: explicitly supplied 0 mm." if "edge_allowance_mm" in part.inputs
                     else "Edge/trim allowance: UNSPECIFIED; geometric boundary only.")
        source_flat_note = (
            "Source flat-pattern annotation is retained separately; it does not override this calculated neutral development. "
            "Resolve source/calculated differences before cutting.\n"
            if "source_flat_pattern" in part.inputs else ""
        )
        notes = (
            f"Source URL: {part.inputs['source_url']}\n"
            f"Source figure/page: {part.inputs['source_figure_or_page']}\n"
            f"Material: {material}\n\n"
            "Citation supplied by caller; source dimensions require independent review.\n"
            "Neutral surface is assumed at half the normal wall thickness.\n"
            f"{seam_note}\n{edge_note}\n"
            f"{source_flat_note}"
            "Forming/joining process, neutral-axis behaviour, tolerances, kerf and shrinkage are unvalidated.\n"
            "FABRICATION RELEASE PENDING. This sheet describes geometry only.\n"
            "STEP uses local X=0..L; flat DXF/SVG use analytic millimetre boundaries."
        )
        notes = _wrapped(notes, 92)
        page.text(12, 109, notes, fontsize=7.7, va="top", linespacing=1.3, parse_math=False)
        supplied = _wrapped(json.dumps(part.inputs, indent=2, ensure_ascii=False), 86)
        line_count = len(supplied.splitlines())
        font_size = min(7.3, 210 / (1.15 * max(line_count, 1)))
        page.text(214, 109, supplied, fontsize=font_size, fontfamily="DejaVu Sans Mono",
                  va="top", linespacing=1.15, parse_math=False)
        page.text(12, 10, "A3 420 x 297 mm  |  GEOMETRIC DEVELOPMENT  |  manufacture_validated = false",
                  fontsize=7.5, parse_math=False)
        for suffix in ("pdf", "svg", "png"):
            fig.savefig(folder / f"{part.part_id}_sheet.{suffix}", dpi=150,
                        metadata={"Title": f"{part.part_id} geometric part sheet"})
        plt.close(fig)
        # Matplotlib emits point-based SVG dimensions. Preserve its viewBox and
        # declare the physical A3 paper size explicitly in millimetres.
        svg_path = folder / f"{part.part_id}_sheet.svg"
        tree = ET.parse(svg_path)
        root = tree.getroot()
        root.set("width", "420mm")
        root.set("height", "297mm")
        ET.register_namespace("", "http://www.w3.org/2000/svg")
        tree.write(svg_path, encoding="utf-8", xml_declaration=True)
