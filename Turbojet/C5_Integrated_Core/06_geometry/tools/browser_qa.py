"""Offline Chromium/WebGL interaction and screenshots of self-contained HTML."""
from pathlib import Path
import json
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1];url='http://127.0.0.1:8767/index.html';out=ROOT/'qa';checks=[];errors=[];external=[]
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
    context=browser.new_context(viewport={'width':1440,'height':960},device_scale_factor=1)
    page=context.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda req: external.append(req.url) if not req.url.startswith(('http://127.0.0.1:8767/','data:','blob:')) else None)
    page.goto(url,wait_until='load',timeout=120000);context.set_offline(True);page.wait_for_function("window.__C5_QA?.ready===true",timeout=90000)
    for variant,roles in [('performance_candidate',['cutaway','physical','fluid']),('minimal_change',['cutaway','physical','fluid']),('baseline',['cutaway'])]:
        page.locator('[data-variant="'+variant+'"]').click()
        page.wait_for_function("(v)=>window.__C5_QA?.ready&&window.__C5_QA.variant===v",arg=variant)
        for role in roles:
            page.locator('#role').select_option(role);page.wait_for_function("window.__C5_QA?.ready&&window.__C5_QA.variant===v&&window.__C5_QA.role===r",arg={'v':variant,'r':role}) if False else None
            page.wait_for_function("([v,r])=>window.__C5_QA?.ready&&window.__C5_QA.variant===v&&window.__C5_QA.role===r",arg=[variant,role],timeout=90000)
            page.wait_for_timeout(350);state=page.evaluate('window.__C5_QA');checks.append(state)
    page.locator('[data-variant="performance_candidate"]').click();page.wait_for_function("window.__C5_QA?.variant==='performance_candidate'")
    page.locator('#role').select_option('cutaway');page.wait_for_function("window.__C5_QA?.role==='cutaway'");page.wait_for_timeout(500);page.screenshot(path=str(out/'viewer_desktop.png'))
    page.locator('#hide-case').check();page.locator('#explode').check();page.wait_for_timeout(250);checks.append({'exploded_state':page.evaluate('window.__C5_QA')});page.locator('#reset').click()
    page.locator('#role').select_option('fluid');page.wait_for_function("window.__C5_QA?.role==='fluid'");page.wait_for_timeout(400);page.screenshot(path=str(out/'viewer_actual_fluid.png'))
    context.close();mobile=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,device_scale_factor=1);page=mobile.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.goto(url,timeout=120000);mobile.set_offline(True);page.wait_for_function("window.__C5_QA?.ready",timeout=90000);page.wait_for_timeout(400);page.screenshot(path=str(out/'viewer_mobile.png'),full_page=True);checks.append({'mobile_state':page.evaluate('window.__C5_QA'),'horizontal_overflow':page.evaluate('document.documentElement.scrollWidth>innerWidth')});mobile.close();browser.close()
report={'url':url,'offline':True,'external_requests':external,'page_errors':errors,'checks':checks,'passed':not errors and not external and not checks[-1]['horizontal_overflow']};(out/'browser_qa.json').write_text(json.dumps(report,indent=2)+'\n');assert report['passed'];print('C5_BROWSER_QA_PASS',len(checks))
