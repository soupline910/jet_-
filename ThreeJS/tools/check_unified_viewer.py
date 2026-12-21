#!/usr/bin/env python3
"""Exercise the built HTML in Chromium, including actual downloads and offline switching."""
import argparse,functools,hashlib,http.server,json,tempfile,threading
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[2]
VIEW=ROOT/'ThreeJS'
OUT=VIEW/'validation';OUT.mkdir(exist_ok=True)
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*args):pass

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--chromium',default='/usr/bin/chromium');args=ap.parse_args()
    checks=[];errors=[];external=[];downloads=[]
    catalog=json.loads((VIEW/'assets/engine_catalog.json').read_text())
    with tempfile.TemporaryDirectory(prefix='engine-viewer-') as temp:
        # Serve only local files; after initial load, all interaction is run offline.
        server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=str(VIEW/'dist')))
        threading.Thread(target=server.serve_forever,daemon=True).start();base=f'http://127.0.0.1:{server.server_port}'
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=args.chromium,headless=True,args=['--no-sandbox','--disable-dev-shm-usage','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
            ctx=browser.new_context(viewport={'width':1440,'height':1000},accept_downloads=True)
            page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
            page.on('request',lambda r:external.append(r.url) if r.url.startswith(('http:','https:')) and not r.url.startswith(base+'/') else None)
            page.goto(base+'/index.html',wait_until='networkidle',timeout=120000)
            page.wait_for_function('window.__ENGINES_QA?.ready',timeout=60000)
            ctx.set_offline(True)
            def read_check(label,count=None):
                page.wait_for_function('window.__ENGINES_QA?.ready',timeout=60000)
                page.evaluate('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))')
                q=page.evaluate('window.__ENGINES_QA');assert not q['errors'],q
                if count is not None:assert len(q['models'])==count,q
                assert q['projected']['maxAbsX']<.92 and q['projected']['maxAbsY']<.80 and q['projected']['maxZ']<1,(label,q['projected'])
                for m in q['models']:
                    original=catalog['models'][m['modelID']]
                    assert m['meshCount']==original['meshCount']
                    assert m['scale']==[1,1,1]
                    assert all(abs(a-b)<max(.0001,abs(b)*.001) for a,b in zip(m['boundsSizeM'],original['boundsSizeM']))
                q['check_label']=label;checks.append(q);return q
            read_check('initial three-engine comparison',3)
            page.screenshot(path=str(OUT/'unified_desktop.png'))
            # Every native state/variant/role combination, including C3 fallback.
            seen=set()
            for e in catalog['engines']:
                page.locator('[data-engine="'+e['id']+'"]').click()
                for v in e['variants']:
                    page.locator('#variant-'+e['id']).select_option(v['id'])
                    for state in v['states']:
                        if e['id']=='valved':page.locator('#reed-state').select_option(state)
                        for role,model_id in v['models'][state].items():
                            page.locator('#role').select_option(role)
                            page.wait_for_function('id=>window.__ENGINES_QA?.ready&&window.__ENGINES_QA.models.length===1&&window.__ENGINES_QA.models[0].modelID===id',arg=model_id)
                            read_check(model_id,1);seen.add(model_id)
                page.locator('#role').select_option('cutaway')
                page.wait_for_function("window.__ENGINES_QA?.ready&&window.__ENGINES_QA.requestedRole==='cutaway'")
                if e['id']!='turbojet':page.screenshot(path=str(OUT/('unified_'+e['id']+'.png')))
                # Actual selected GLB bytes must equal the original saved source.
                q=page.evaluate('window.__ENGINES_QA');m=q['models'][0]
                with page.expect_download() as ev:page.locator('#download-glb').click()
                d=ev.value;p=Path(temp)/d.suggested_filename;d.save_as(p)
                h=hashlib.sha256(p.read_bytes()).hexdigest()
                assert h==m['sha256'] and p.read_bytes()==(ROOT/m['path']).read_bytes()
                downloads.append({'engine':e['id'],'filename':p.name,'sha256':h,'matches_saved_GLB':True})
            assert seen==set(catalog['models']),(len(seen),len(catalog['models']))
            page.locator('[data-engine="all"]').click()
            page.locator('#variant-turbojet').select_option('c3');page.locator('#role').select_option('fluid')
            page.wait_for_function("window.__ENGINES_QA?.ready&&window.__ENGINES_QA.models.length===3&&window.__ENGINES_QA.models[0].variant==='c3'&&window.__ENGINES_QA.requestedRole==='fluid'")
            q=read_check('C3 fluid fallback is explicit',3);assert q['models'][0]['role']=='cutaway'
            assert 'C3에는' in page.locator('#status-details').inner_text()
            page.locator('#variant-turbojet').select_option('performance_candidate')
            for role in ['physical','fluid','cutaway']:
                page.locator('#role').select_option(role)
                page.wait_for_function('r=>window.__ENGINES_QA?.ready&&window.__ENGINES_QA.requestedRole===r&&window.__ENGINES_QA.models.every(m=>m.role===r)',arg=role)
                read_check('all-three '+role,3)
            page.locator('#wireframe').check();assert page.evaluate('window.__ENGINES_QA.wireframe')
            page.locator('#wireframe').uncheck()
            for viewport in [{'width':1440,'height':1000},{'width':390,'height':844},{'width':768,'height':1024}]:
                page.set_viewport_size(viewport)
                page.evaluate('new Promise(r=>setTimeout(r,150))')
                for button in ['reset','top','front']:
                    page.locator('#'+button).click();read_check('viewport '+str(viewport)+' '+button,3)
                overflow=page.evaluate('({inner:innerWidth,scroll:document.documentElement.scrollWidth})');assert overflow['scroll']<=overflow['inner']+1,overflow
                if viewport['width']==390:
                    page.locator('#reset').click();page.evaluate('scrollTo(0,0)');page.screenshot(path=str(OUT/'unified_mobile.png'),full_page=True)
            page.set_viewport_size({'width':1440,'height':1000});page.locator('[data-engine="all"]').click();page.locator('#reset').click();read_check('final comparison',3)
            # Probe an actual visible part using real pointer picking.
            hit=False
            for target in page.evaluate('window.__ENGINES_QA.pickTargets()'):
                if target['depth']>=1:continue
                page.mouse.click(target['x'],target['y'])
                if page.evaluate('Boolean(window.__ENGINES_QA.selectedPart)'):hit=True;break
            assert hit,'No part could be picked'
            # Save the actual HTML download and load that file through a separate local server.
            with page.expect_download() as ev:page.locator('#download-html').click()
            d=ev.value;html=Path(temp)/d.suggested_filename;d.save_as(html)
            assert html.stat().st_size>50_000_000
            restored=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=temp))
            threading.Thread(target=restored.serve_forever,daemon=True).start()
            offline=browser.new_context();p2=offline.new_page();p2.on('pageerror',lambda e:errors.append(str(e)))
            p2.goto(f'http://127.0.0.1:{restored.server_port}/'+html.name,wait_until='networkidle',timeout=120000)
            p2.wait_for_function('window.__ENGINES_QA?.ready',timeout=60000);offline.set_offline(True)
            p2.locator('[data-engine="valveless"]').click();p2.wait_for_function("window.__ENGINES_QA?.ready&&window.__ENGINES_QA.active==='valveless'")
            assert p2.evaluate('window.__ENGINES_QA.models[0].engine')=='valveless';offline.close();restored.shutdown()
            downloads.append({'filename':html.name,'bytes':html.stat().st_size,'downloaded_HTML_reopened':True,'engine_switch_after_offline':True})
            # Original C3 air-path functionality remains in its own generated page.
            ctx.set_offline(False);page.goto(base+'/turbojet-c3.html?view=airpath',wait_until='networkidle',timeout=60000)
            page.wait_for_function('window.__viewer?.ready');legacy=page.evaluate('({ready:__viewer.ready,meshCount:__viewer.meshCount,state:__viewer.getState()})')
            assert legacy['meshCount']==61 and legacy['state']['airpaths'] and legacy['state']['view']=='airpath',legacy
            browser.close()
        server.shutdown()
    result={'status':'PASS' if not(errors or external) else 'FAIL','scope':'WebGL scene, source hashes/size/count, comparison, offline interaction and actual downloads; no engine-performance validation','model_states_exercised':len(seen),'checks':checks,'downloads':downloads,'legacy_C3':legacy,'page_errors':errors,'external_runtime_requests':external,'file_scheme_test':'Not run: managed Chromium administrator policy blocks file://; downloaded HTML actually reopened over loopback and interacted with offline','chromium':args.chromium}
    (OUT/'unified_browser_qa.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');print(json.dumps({'status':result['status'],'model_states':len(seen),'checks':len(checks),'downloads':len(downloads),'page_errors':errors,'external_runtime_requests':external}))
    raise SystemExit(result['status']!='PASS')
if __name__=='__main__':main()
