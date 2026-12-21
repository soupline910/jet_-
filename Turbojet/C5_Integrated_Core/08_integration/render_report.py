#!/usr/bin/env python3
"""Render the same Korean Markdown report as local HTML and a printable PDF."""
import importlib
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
extra = Path(os.environ.get("C5_REPORT_PYTHONPATH", "/workspace/work/report_deps"))
if extra.is_dir():
    sys.path.insert(0, str(extra))
markdown = importlib.import_module("markdown")
weasyprint = importlib.import_module("weasyprint")

for name in ("dimensions_and_sections.png", "performance_candidate_exploded.png", "air_distribution.png"):
    if not (ROOT / "06_geometry/images" / name).is_file():
        raise SystemExit(f"Required report image missing: {name}")

css = """
@page { size:A4; margin:17mm 15mm 18mm; @bottom-right {content:counter(page);font-size:8pt;color:#637082;} }
body {font-family:'Noto Sans CJK KR','Noto Sans CJK SC',sans-serif;color:#1d2939;line-height:1.65;font-size:9pt;margin:0 auto;max-width:1050px;}
h1 {font-size:22pt;line-height:1.35;color:#113c5a;border-bottom:3px solid #127a8a;padding-bottom:12px;}
h2 {font-size:14pt;line-height:1.4;color:#124b66;margin-top:25px;break-after:avoid;}
h3 {font-size:10.5pt;color:#124b66;break-after:avoid;}
p {margin:9px 0;} a {color:#005e82;text-decoration:none;} a:hover {text-decoration:underline;}
table {border-collapse:collapse;width:100%;table-layout:fixed;margin:14px 0;font-size:7.6pt;line-height:1.5;}
th {background:#e7f1f5;color:#103b52;text-align:left;} td,th {border:1px solid #c4d3dc;padding:5px;vertical-align:top;overflow-wrap:anywhere;word-break:normal;}
thead {display:table-header-group;} tr {break-inside:avoid;} img {display:block;max-width:100%;height:auto;margin:15px auto;break-inside:avoid;}
code,pre {font-family:'Noto Sans Mono CJK KR',monospace;font-size:8pt;overflow-wrap:anywhere;white-space:pre-wrap;}
code {background:#f1f4f7;padding:1px 3px;} pre {background:#f1f4f7;padding:12px;border-left:3px solid #168090;}
strong {color:#162c41;}
@media screen {body {padding:30px 25px;background:#fff;}html {background:#e8edf1;}}
"""
md = (ROOT / "DESIGN_REVIEW_KO.md").read_text()
body = markdown.markdown(md, extensions=["tables", "fenced_code", "sane_lists"])
html = '<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>C5 통합 설계·검토</title><style>' + css + '</style></head><body>' + body + '</body></html>'
(ROOT / "DESIGN_REVIEW_KO.html").write_text(html)
weasyprint.HTML(string=html, base_url=str(ROOT)).write_pdf(ROOT / "DESIGN_REVIEW_KO.pdf")
print({"html_bytes": (ROOT / "DESIGN_REVIEW_KO.html").stat().st_size, "pdf_bytes": (ROOT / "DESIGN_REVIEW_KO.pdf").stat().st_size, "markdown_version": markdown.__version__, "weasyprint_version": weasyprint.__version__})
