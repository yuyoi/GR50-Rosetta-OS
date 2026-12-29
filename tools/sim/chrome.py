"""A real Chrome without a window, driven by script (DevTools). Only used on 127.0.0.1. No downloads, its own empty profile in the temp folder."""
import base64, json, os, shutil, subprocess, tempfile, time, urllib.request
from websockets.sync.client import connect
EXE = next(p for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe") if os.path.exists(p))
class Page:
    def __init__(s, url, w=390, h=844, port=9333):
        assert url.startswith("http://127.0.0.1"); s.dir = tempfile.mkdtemp(prefix="gr50_chrome_"); s.p = subprocess.Popen([EXE, "--headless=new", "--remote-debugging-port=%d" % port, "--remote-allow-origins=*", "--user-data-dir=" + s.dir, "--no-first-run", "--no-default-browser-check", "--disable-background-networking", "--disable-sync", "--mute-audio", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        t = None
        for _ in range(300):
            try: t = [x for x in json.load(urllib.request.urlopen("http://127.0.0.1:%d/json" % port, timeout=1)) if x["type"] == "page"][0]; break
            except Exception: time.sleep(.1)
        if not t: s.kill(); raise RuntimeError("Chrome did not start")
        s.ws = connect(t["webSocketDebuggerUrl"], max_size=1 << 26); s.id = 0; s.errors = []; s.dialogs = []
        for m in ("Page.enable", "Runtime.enable", "Log.enable", "Network.enable"): s.cmd(m)
        s.size(w, h); s.cmd("Page.navigate", url=url); time.sleep(1)
    def cmd(s, m, **a):
        s.id += 1; s.ws.send(json.dumps(dict(id=s.id, method=m, params=a)))
        while True:
            r = json.loads(s.ws.recv(timeout=20))
            if r.get("id") == s.id:
                if "error" in r: raise RuntimeError(r["error"])
                return r["result"]
            s.event(r)
    def event(s, r):
        if r.get("method") == "Runtime.exceptionThrown": d = r["params"]["exceptionDetails"]; s.errors.append(d.get("exception", {}).get("description") or d["text"])
        elif r.get("method") == "Log.entryAdded" and r["params"]["entry"]["level"] == "error" and "409" not in r["params"]["entry"]["text"]: s.errors.append(r["params"]["entry"]["text"] + " " + r["params"]["entry"].get("url", ""))
    def size(s, w, h): s.cmd("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=2, mobile=True)
    def js(s, x):
        r = s.cmd("Runtime.evaluate", expression=x, awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in r: raise RuntimeError(r["exceptionDetails"].get("exception", {}).get("description", r["exceptionDetails"]["text"]))
        return r["result"].get("value")
    def where(s, css, n=0):                                             # the middle of the element, scrolled into view, and whether a finger would really hit it
        r = s.js("(()=>{const e=[...document.querySelectorAll(%s)].filter(e=>e.offsetParent!==null||getComputedStyle(e).position=='fixed')[%d];if(!e)return null;e.scrollIntoView({block:'center',inline:'center'});const b=e.getBoundingClientRect(),x=b.x+b.width/2,y=b.y+b.height/2,t=document.elementFromPoint(x,y);return{x,y,w:b.width,h:b.height,l:b.x,hit:!!t&&(t==e||e.contains(t)||t.contains(e)&&t.tagName=='LABEL'),off:!!e.disabled}})()" % (json.dumps(css), n)); assert r, "not there: " + css; return r
    def click(s, css, n=0, wait=.25):
        r = s.where(css, n); assert r["hit"], "covered: %s %s" % (css, r); assert not r["off"], "disabled: " + css
        for t in ("mousePressed", "mouseReleased"): s.cmd("Input.dispatchMouseEvent", type=t, x=r["x"], y=r["y"], button="left", clickCount=1)
        time.sleep(wait); return r
    def drag(s, css, a, b, n=0, steps=12, wait=.3):                     # a, b = 0-1 along a slider
        r = s.where(css, n); X = lambda f: r["l"] + 8 + f * (r["w"] - 16); s.cmd("Input.dispatchMouseEvent", type="mousePressed", x=X(a), y=r["y"], button="left", clickCount=1)
        for i in range(1, steps + 1): s.cmd("Input.dispatchMouseEvent", type="mouseMoved", x=X(a + (b - a) * i / steps), y=r["y"], button="left", buttons=1); time.sleep(.03)
        s.cmd("Input.dispatchMouseEvent", type="mouseReleased", x=X(b), y=r["y"], button="left", clickCount=1); time.sleep(wait)
    def type(s, text): s.cmd("Input.insertText", text=text); time.sleep(.15)
    def shot(s, f, full=False):
        a = {}
        if full: h = s.js("Math.max(document.documentElement.scrollHeight,innerHeight)"); w = s.js("innerWidth"); a = dict(captureBeyondViewport=True, clip=dict(x=0, y=0, width=w, height=h, scale=1))
        open(f, "wb").write(base64.b64decode(s.cmd("Page.captureScreenshot", format="png", **a)["data"]))
    def kill(s): s.p.kill(); s.p.wait(5); shutil.rmtree(s.dir, ignore_errors=True)
    def close(s):
        try: s.cmd("Browser.close")
        except Exception: pass
        try: s.p.wait(5)
        except Exception: s.p.kill()
        for _ in range(10):
            shutil.rmtree(s.dir, ignore_errors=True)
            if not os.path.exists(s.dir): break
            time.sleep(.3)
