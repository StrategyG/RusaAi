"""Run the actual APK HTML assets offline in desktop Chromium. Bridge stub only."""
from playwright.sync_api import sync_playwright
import zipfile, tempfile, pathlib, sys
from pathlib import Path
with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(sys.argv[1]) as z, sync_playwright() as pw:
    for n in ['index.html','app.js','style.css']:
        (Path(tmp)/n).write_bytes(z.read('assets/rusaai-ui/'+n))
    b=pw.chromium.launch(executable_path=sys.argv[2],headless=True)
    for w,h in [(320,640),(360,740),(412,915),(800,1100)]:
        p=b.new_page(viewport=dict(width=w,height=h),is_mobile=True,has_touch=True)
        p.set_default_timeout(6000)
        issues=[]
        p.on('pageerror',lambda e:issues.append(str(e)))
        p.on('request',lambda r:issues.append(r.url) if r.url.startswith('http') else None)
        p.add_init_script("window.structuredClone=undefined; String.prototype.replaceAll=undefined; Array.prototype.at=undefined;window.calls=[]; window.AndroidBridge={manage(){calls.push('manage')},openMain(){calls.push('openMain')}}")
        p.goto((Path(tmp)/'index.html').as_uri())
        p.evaluate("document.getElementById('modelSettings').hidden=false")
        assert p.locator('#quickGrid button').count()>0
        for sel in ['#modelSettings','#chatModel']:
            p.locator(sel).tap()
        assert p.evaluate('window.calls')==['manage','openMain']
        for t in ['project','cloud','setelan','chat']:
            p.locator('[data-tab='+t+']').tap()
            p.locator('#panel-'+t).wait_for(state="visible")
            assert p.evaluate("document.documentElement.scrollWidth<=window.innerWidth"),(w,h,t)
        assert not issues,issues
        print("PASS legacy-API simulation embedded HTML",w,h,"tabs, bridge dispatch (stub), no overflow or outbound requests")
        p.close()
    b.close()
