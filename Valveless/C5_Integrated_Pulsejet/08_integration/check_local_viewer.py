#!/usr/bin/env python3
"""Open the actual self-contained local viewer, switch every state and download."""
import hashlib,json,http.server,threading,functools
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'08_integration/viewer_check';OUT.mkdir(exist_ok=True)
sha=hashlib.sha256((ROOT/'shared/parameters.json').read_bytes()).hexdigest()
engine=json.loads((ROOT/'shared/parameters.json').read_text())['engine_kind']
errors=[];requests=[];checks=[]
class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
handler=functools.partial(QuietHandler,directory=str(ROOT/'06_geometry/viewer/dist'))
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{server.server_port}/index.html'
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox','--disable-dev-shm-usage','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
    ctx=browser.new_context(viewport={'width':1440,'height':960},accept_downloads=True)
    page=ctx.new_page()
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('request',lambda r:requests.append(r.url) if r.url.startswith(('http://','https://')) and not r.url.startswith(f'http://127.0.0.1:{server.server_port}/') else None)
    page.goto(url,wait_until='networkidle',timeout=60000)
    page.wait_for_function('window.__C5_QA?.ready===true',timeout=30000)
    ctx.set_offline(True)
    for variant in ['minimum_change','acoustic_layout']:
        page.locator(f'button[data-variant="{variant}"]').click()
        for state in (['closed','lifted'] if engine=='valved' else ['open']):
            if engine=='valved':page.locator('#state').select_option(state)
            for role in ['physical','cutaway','fluid']:
                page.locator('#role').select_option(role)
                page.wait_for_function('([v,s,r])=>window.__C5_QA?.ready&&window.__C5_QA.variant===v&&window.__C5_QA.state===s&&window.__C5_QA.role===r',arg=[variant,state,role])
                q=page.evaluate('window.__C5_QA')
                assert q['parametersSHA']==sha and q['meshCount']>0
                assert all(0<v<5 for v in q['boundsSizeM'])
                checks.append(q)
    page.locator('button[data-variant="baseline"]').click()
    page.wait_for_function("window.__C5_QA?.ready&&window.__C5_QA.variant==='baseline'")
    checks.append(page.evaluate('window.__C5_QA'))
    page.locator('button[data-variant="acoustic_layout"]').click()
    if engine=='valved':page.locator('#state').select_option('lifted')
    page.locator('#role').select_option('physical')
    page.wait_for_function("window.__C5_QA?.ready&&window.__C5_QA.variant==='acoustic_layout'&&window.__C5_QA.role==='physical'")
    with page.expect_download() as event:page.locator('#download').click()
    d=event.value;dst=OUT/d.suggested_filename;d.save_as(dst)
    src=ROOT/'06_geometry/candidate/acoustic_layout'/d.suggested_filename
    assert src.exists() and dst.read_bytes()==src.read_bytes()
    download=dict(filename=dst.name,bytes=dst.stat().st_size,sha256=hashlib.sha256(dst.read_bytes()).hexdigest(),matches_original=True)
    page.locator('#role').select_option('cutaway')
    page.wait_for_function("window.__C5_QA?.ready&&window.__C5_QA.role==='cutaway'")
    page.screenshot(path=str(OUT/'desktop.png'))
    page.set_viewport_size({'width':390,'height':844});page.wait_for_timeout(350)
    mobile=page.evaluate('({inner:innerWidth,scroll:document.documentElement.scrollWidth})')
    assert mobile['scroll']<=mobile['inner']+1
    page.screenshot(path=str(OUT/'mobile.png'),full_page=True)
    browser.close()
server.shutdown();server.server_close()
result=dict(status='PASS' if not(errors or requests) else 'FAIL',shared_sha256=sha,engine=engine,initial_local_HTTP=True,offline_after_load=True,
            page_errors=errors,external_requests=requests,states=checks,download=download,mobile=mobile,
            scope='Actual saved HTML/WebGL/roles/reedstates/GLBdownload/mobile navigation; no physics validation')
(OUT/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(dict(status=result['status'],states=len(checks),errors=errors,external_requests=requests)))
raise SystemExit(result['status']!='PASS')
