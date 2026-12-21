#!/usr/bin/env python3
"""Check rendered PDF text, page bounds and actual image drawing operations."""
import hashlib
import json
from pathlib import Path
import fitz

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "08_integration/pdf_check"
OUT.mkdir(exist_ok=True)
doc = fitz.open(ROOT / "DESIGN_REVIEW_KO.pdf")
full_text = "\n".join(page.get_text() for page in doc)
(OUT / "extracted_text.txt").write_text(full_text)
issues, selected = [], [0]
for i, page in enumerate(doc):
    if "명목 hot 탐색" in page.get_text():
        selected.append(i)
    for block in page.get_text("dict")["blocks"]:
        if "lines" not in block:
            continue
        x0, y0, x1, y1 = block["bbox"]
        if x0 < -1 or y0 < -1 or x1 > page.rect.width + 1 or y1 > page.rect.height + 1:
            issues.append({"page": i + 1, "bbox": list(block["bbox"])})
for i in sorted(set(selected)):
    doc[i].get_pixmap(matrix=fitz.Matrix(1.5, 1.5)).save(OUT / f"page_{i+1:02}.png")
revision = json.loads((ROOT / "shared/parameters.json").read_text())["revision"]
required = {s: s in full_text for s in (revision, "13/27", "INSUFFICIENT", "17.591", "4.486")}
result = {"status": "PASS" if not issues and all(required.values()) else "FAIL", "pages": len(doc), "text_characters": len(full_text), "out_of_page_text_blocks": issues, "required_text": required, "images_drawn": sum(len(p.get_image_info()) for p in doc), "pdf_sha256": hashlib.sha256((ROOT / "DESIGN_REVIEW_KO.pdf").read_bytes()).hexdigest(), "scope": "Text/bounds/images plus separately recorded visual page inspection; no new scientific validation"}
(OUT / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
print(json.dumps(result, ensure_ascii=False))
raise SystemExit(0 if result["status"] == "PASS" else 1)
