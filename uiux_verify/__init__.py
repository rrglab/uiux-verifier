from __future__ import annotations
import hashlib, html, json, shutil
from pathlib import Path

def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def write_json(p, x): p.write_text(json.dumps(x, indent=2, ensure_ascii=False)+"\n",encoding="utf-8")

def validate(brief):
    if not isinstance(brief,dict): raise ValueError("brief must be an object")
    for key in ("product","audience","outcome"):
        if not isinstance(brief.get(key),str) or not brief[key].strip(): raise ValueError("missing "+key)
    checks=brief.get("checks")
    if not isinstance(checks,list) or not checks: raise ValueError("nonempty checks required")
    for c in checks:
        if not isinstance(c,dict): raise ValueError("check must be an object")
        if not isinstance(c.get("selector"),str) or not c["selector"].strip(): raise ValueError("selector required")
        if c.get("kind") not in ("visible","click_visible","fill_visible","keyboard_visible"): raise ValueError("unknown check")
        if c["kind"]!="visible" and (not isinstance(c.get("expect"),str) or not c["expect"].strip()): raise ValueError("expect selector required")
        if c["kind"]=="fill_visible" and not isinstance(c.get("value"),str): raise ValueError("value required")
        if c["kind"]=="keyboard_visible" and c.get("key") not in ("Enter","Space","Escape","Tab"): raise ValueError("unsupported key")
    if not any(c["kind"]!="visible" for c in checks): raise ValueError("at least one interaction required")
    return brief

def artifact_digest(root):
    h=hashlib.sha256()
    for p in sorted(root.rglob("*")):
        if p.is_symlink(): raise ValueError("symlink candidate rejected")
        if not p.is_dir() and not p.is_file(): raise ValueError("non-regular candidate entry")
        if p.is_file():
            h.update(json.dumps([p.relative_to(root).as_posix(),digest(p)]).encode())
    return h.hexdigest()

def verify(brief, candidate, out, browser=None):
    validate(brief)
    candidate = Path(candidate)
    if candidate.is_symlink() or not candidate.is_dir():
        raise ValueError("candidate must be a regular directory")
    candidate = candidate.resolve()
    out = Path(out).resolve()
    if out.is_relative_to(candidate):
        raise ValueError("output must be outside candidate")
    before=artifact_digest(candidate)
    out.mkdir(parents=True,exist_ok=False)
    if not (candidate/"index.html").is_file(): raise ValueError("index.html missing")
    from .preflight import syntax_preflight
    preflight=syntax_preflight(candidate)
    if preflight["status"] in ("FAIL","VERIFIER_TIMEOUT"):
        receipt={"schema":"uiux.browser-receipt.v1","candidate_sha256":before,"brief_sha256":hashlib.sha256(json.dumps(brief,sort_keys=True).encode()).hexdigest(),"browser":None,"passed":False,"viewports":[],"syntax_preflight":preflight,"limitations":["No browser run; preflight failed"],"authority_effect":"none"}
        write_json(out/"receipt.json",receipt);return receipt
    from playwright.sync_api import sync_playwright
    from functools import partial
    from http.server import ThreadingHTTPServer
    from .static import StaticReviewHandler
    from threading import Thread
    server=ThreadingHTTPServer(("127.0.0.1",0),partial(StaticReviewHandler,directory=str(candidate)))
    thread=Thread(target=server.serve_forever,daemon=True);thread.start()
    origin=f"http://127.0.0.1:{server.server_port}"
    results=[]
    try:
        with sync_playwright() as p:
            b=p.chromium.launch(executable_path=browser or shutil.which("chromium") or shutil.which("google-chrome"))
            version=b.version
            for width,height in ((390,844),(768,1024),(1440,900)):
                context=b.new_context(viewport={"width":width,"height":height},service_workers="block",accept_downloads=False)
                errors=[]; blocked=[]
                def route(r):
                    if r.request.url.startswith(origin+"/") and r.request.method in ("GET","HEAD"): r.continue_()
                    else: blocked.append(r.request.url.split("?")[0]);r.abort()
                context.route("**/*",route)
                def websocket(ws):
                    blocked.append("websocket")
                    # A route is mocked unless connect_to_server() is called.
                    # Closing synchronously inside the callback can deadlock.
                    # Never open an upstream connection.
                context.route_web_socket("**/*",websocket)
                page=context.new_page();page.on("pageerror",lambda e: errors.append(str(e)))
                page.on("response",lambda r: errors.append("HTTP "+str(r.status)+" "+r.url.split("?")[0]) if r.status>=400 else None)
                checks=[]
                try:
                    page.goto(origin+"/index.html",wait_until="load",timeout=10000)
                    page.locator("body").wait_for()
                    shot=out/f"{width}.png"; screenshot_error=None
                    try:
                        page.screenshot(path=str(shot),full_page=True,animations="disabled",timeout=30000)
                    except Exception as e:
                        screenshot_error=str(e)[:500]
                    overflow=page.evaluate("document.documentElement.scrollWidth > innerWidth + 1")
                    basic=page.evaluate("""() => ({title: !!document.title.trim(), language: !!document.documentElement.lang, unnamedControls: [...document.querySelectorAll('button, input:not([type=hidden]), select, textarea, a[href]')].filter(e => e.getClientRects().length && !(e.getAttribute('aria-label') || e.getAttribute('aria-labelledby') || e.labels?.length || e.textContent.trim() || e.getAttribute('title') || e.getAttribute('alt'))).length})""")
                    for c in brief["checks"]:
                        try:
                            page.goto(origin+"/index.html",wait_until="load",timeout=10000)
                            target=page.locator(c["selector"])
                            target.wait_for(state="visible",timeout=3000)
                            if c["kind"]!="visible":
                                expected=page.locator(c["expect"])
                                if expected.is_visible(): raise AssertionError("expected result already visible before action")
                                if c["kind"]=="click_visible": target.click(timeout=3000)
                                elif c["kind"]=="fill_visible": target.fill(c["value"],timeout=3000)
                                else: target.focus();target.press(c["key"],timeout=3000)
                                expected.wait_for(state="visible",timeout=3000)
                            checks.append({"check":c,"passed":True})
                        except Exception as e: checks.append({"check":c,"passed":False,"error":str(e)[:400]})
                    passed=not screenshot_error and not overflow and basic["title"] and basic["language"] and basic["unnamedControls"]==0 and not errors and not blocked and all(c["passed"] for c in checks)
                    results.append({"width":width,"height":height,"passed":passed,"overflow":overflow,"basic_accessibility":basic,"page_errors":errors,"blocked_requests":blocked,"checks":checks,"screenshot":shot.name if shot.is_file() else None,"screenshot_sha256":digest(shot) if shot.is_file() else None,"error":screenshot_error or ""})
                except Exception as e: results.append({"width":width,"height":height,"passed":False,"error":str(e)[:500]})
                finally: context.close()
            b.close()
    finally: server.shutdown();server.server_close();thread.join()
    after=artifact_digest(candidate)
    receipt={"schema":"uiux.browser-receipt.v1","candidate_sha256":before,"brief_sha256":hashlib.sha256(json.dumps(brief,sort_keys=True).encode()).hexdigest(),"browser":version,"syntax_preflight":preflight,"passed":before==after and len(results)==3 and all(r["passed"] for r in results),"viewports":results,"limitations":["Basic accessibility heuristics, not WCAG or axe audit","No human usability or aesthetic assessment","Local prototype only; no production or commercial outcome measured","Request routing is not a security sandbox; use only trusted local prototypes"],"authority_effect":"none"}
    write_json(out/"receipt.json",receipt);return receipt

def reference(brief,out):
    # Explicitly a deterministic control candidate, not a model-generated design.
    product=html.escape(brief["product"]); outcome=html.escape(brief["outcome"])
    (out/"index.html").write_text("""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>"""+product+"""</title><style>
*{box-sizing:border-box}body{margin:0;background:#f4f6fa;color:#15243a;font:16px system-ui,sans-serif}main{max-width:800px;margin:auto;padding:clamp(20px,5vw,64px)}.eyebrow{font-size:13px;font-weight:700;letter-spacing:.08em;color:#475569}h1{font-size:clamp(28px,5vw,48px);line-height:1.12;margin:12px 0}section{background:white;border:1px solid #d7e0eb;border-radius:16px;padding:24px;margin-top:32px}button{background:#1644a1;color:#fff;border:0;border-radius:8px;font:inherit;font-weight:600;min-height:48px;padding:12px 20px;cursor:pointer}button:focus-visible{outline:3px solid #bd5500;outline-offset:3px}p{line-height:1.5;max-width:65ch}.status{padding:12px;background:#e7f5e9;color:#174e2a;border-radius:8px}footer{margin-top:32px;color:#475569;font-size:14px}</style></head><body><main><div class="eyebrow">UI/UX VERIFIER</div><h1>"""+product+"""</h1><p>"""+outcome+"""</p><section aria-labelledby="task"><h2 id="task">Review the next item</h2><p>One example task is ready. Mark it reviewed to confirm the interaction.</p><button id="review" type="button">Mark reviewed</button><p id="done" role="status" hidden class="status">Review completed</p></section><footer>Local demonstration · no real records changed</footer></main><script>document.querySelector('#review').addEventListener('click',()=>{document.querySelector('#done').hidden=false;});</script></body></html>""",encoding="utf-8")
