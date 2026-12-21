#!/usr/bin/env python3
"""Independently open saved local viewer and compare an actual downloaded GLB."""
import argparse
import hashlib
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ap = argparse.ArgumentParser()
ap.add_argument("--url", default="http://127.0.0.1:8767/index.html")
args = ap.parse_args()
out = ROOT / "08_integration/viewer_check"
out.mkdir(exist_ok=True)
sha = hashlib.sha256((ROOT / "shared/parameters.json").read_bytes()).hexdigest()
errors, external, checks = [], [], []
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path="/usr/bin/chromium", headless=True, args=["--no-sandbox", "--disable-dev-shm-usage", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
    ctx = browser.new_context(viewport={"width": 1440, "height": 960}, accept_downloads=True)
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: external.append(r.url) if r.url.startswith(("https://", "http://")) and not r.url.startswith("http://127.0.0.1:") else None)
    page.goto(args.url, wait_until="networkidle", timeout=60000)
    page.wait_for_function("window.__C5_QA?.ready===true", timeout=30000)
    ctx.set_offline(True)
    for variant, expected_count in (("minimal_change", 43), ("performance_candidate", 54)):
        page.locator(f'button[data-variant="{variant}"]').click()
        for role in ("physical", "cutaway", "fluid"):
            page.locator("#role").select_option(role)
            page.wait_for_function("([v,r])=>window.__C5_QA?.variant===v&&window.__C5_QA?.role===r&&window.__C5_QA?.ready", arg=[variant, role])
            state = page.evaluate("window.__C5_QA")
            assert state["parametersSHA"] == sha
            if role == "physical":
                assert state["meshCount"] == expected_count
            checks.append(state)
    page.locator("#role").select_option("physical")
    page.wait_for_function("window.__C5_QA?.role==='physical'")
    with page.expect_download() as event:
        page.locator("#download").click()
    download = event.value
    target = out / download.suggested_filename
    download.save_as(target)
    original = ROOT / "06_geometry/candidate/performance_candidate" / download.suggested_filename
    assert original.exists()
    assert target.read_bytes() == original.read_bytes()
    download_check = {"filename": target.name, "bytes": target.stat().st_size, "sha256": hashlib.sha256(target.read_bytes()).hexdigest(), "matches_original_GLB": True}
    page.locator("#role").select_option("cutaway")
    page.wait_for_function("window.__C5_QA?.role==='cutaway'")
    page.screenshot(path=str(out / "desktop.png"))
    page.set_viewport_size({"width": 390, "height": 844})
    page.wait_for_timeout(250)
    mobile = page.evaluate("({inner:innerWidth,scroll:document.documentElement.scrollWidth,canvas:document.querySelector('canvas').getBoundingClientRect().toJSON()})")
    assert mobile["scroll"] <= mobile["inner"] + 1
    page.screenshot(path=str(out / "mobile.png"), full_page=True)
    browser.close()
result = {"status": "PASS" if not errors and not external else "FAIL", "url": args.url, "after_load_offline": True, "shared_sha256": sha, "page_errors": errors, "external_requests": external, "states": checks, "download": download_check, "mobile": mobile, "scope": "Saved HTML, WebGL, role switching, unit bounds and real GLB download; no fluid/engine physics validation"}
(out / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
print(json.dumps({"status": result["status"], "states": len(checks), "download_matches": True, "errors": errors, "external_requests": external}))
raise SystemExit(0 if result["status"] == "PASS" else 1)
