"""Render authored HTML with installed Chromium, without local-file navigation."""
from pathlib import Path
import json
from playwright.sync_api import sync_playwright

HERE=Path(__file__).resolve().parent


def main():
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path='/usr/bin/chromium',headless=True,
                                   args=['--no-sandbox'],timeout=15000)
        try:
            page=browser.new_page(viewport={'width':1480,'height':1080},device_scale_factor=1)
            page.set_content((HERE/'architecture_preview.html').read_text(),
                             wait_until='domcontentloaded',timeout=10000)
            page.wait_for_function("document.getElementById('bbox-audit') !== null",timeout=10000)
            audit=json.loads(page.locator('#bbox-audit').text_content())
            page.screenshot(path=str(HERE/'architecture_KO.png'),full_page=False)
        finally:
            browser.close()
    audit.update({'renderer':'installed Playwright + system Chromium; set_content',
                  'PNG_exists':True,'image':'architecture_KO.png'})
    (HERE/'diagram_visual_check.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(audit,ensure_ascii=False))
    return 0 if audit['overflow_count']==0 else 1


if __name__=='__main__':raise SystemExit(main())
