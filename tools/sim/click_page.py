"""Presses every button and moves every slider of the phone page in a real Chrome (no window), and looks in the simulated GR-50 what really arrived.
  python tools/sim/click_page.py [folder for the pictures] [part ...]        about a minute, 5 processes. PC only, 127.0.0.1"""
import os, shutil, sys, tempfile, time; HERE = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path.insert(0, HERE)
from gr50_sim import *; from chrome import Page
PL, BK = num(0x50, 0, 0), num(0x51, 0, 0); so = lambda s, k: 22 + 20 * s + 9 * k
class Run:
    def __init__(s, out, rom="0.7", port=8052, w=390, h=844):
        s.out = out; os.makedirs(out, exist_ok=True); s.dir = os.path.join(TMP, "click%d" % os.getpid()); shutil.rmtree(s.dir, ignore_errors=True); s.h, s.pan, s.lock = serve(port, rom, s.dir, speed=4); s.g = Page("http://127.0.0.1:%d/" % port, w, h, port + 1000); s.n = 0; s.used = set(); s.wait("P&&S.read", 20)
    def wait(s, js, sec=10):
        t = time.time()
        while time.time() - t < sec:
            if s.g.js("!!(%s)" % js): return
            time.sleep(.05)
        raise AssertionError("waited for " + js + " | " + str(s.g.js("JSON.stringify([S.a,S.b,S.note,$('m').textContent,S.out,W.size])")))
    def news(s): s.g.js("window.S0=S"); s.wait("S!==S0", 20)            # the page has asked the panel again
    def idle(s):
        s.wait("!W.size&&!sending", 20)
        for _ in range(2): s.news(); s.wait("!W.size&&!sending&&!S.out&&P&&S.read", 20)
    def ask(s, at, n):
        for _ in range(20):
            with s.lock:
                s.pan.run(400)
                if d := s.pan.u.ask(at, n): s.pan.run(300); return d        # it is deaf for a moment after an answer
        raise AssertionError("the GR-50 does not answer")
    def temp(s): return s.ask(PL, 188)
    def bat(s):
        with s.lock: return s.pan.u.mem()[0x4000:]
    def click(s, css, n=0, **k): s.n += 1; return s.g.click(css, n, **k)
    def tab(s, i): s.click("nav button", i - 1); s.wait("tab==%d" % i)
    def shot(s, name, full=False): s.g.shot(os.path.join(s.out, name + ".png"), full)
    def does(s, what, want, act):
        """act changes exactly the bytes want {place: value (None = anything else than before)}, Undo brings all of it back"""
        a = s.temp(); act(); s.idle(); b = s.temp(); d = {i: b[i] for i in range(188) if a[i] != b[i]}; assert set(d) == set(want) and all(v is None or d[i] == v for i, v in want.items()), (what, d, want); s.click("#un"); s.idle(); assert s.temp() == a, what + ": undo"
        return b
    def close(s): s.g.close(); s.h.stop_all(); shutil.rmtree(s.dir, ignore_errors=True)
S6 = range(6)
def p_effect(r, g, p0, mem):
    r.tab(3); r.does("DELAY", {16: 2, 17: 5, 18: 5}, lambda: r.click("[data-fx]", 2)); fx = g.js("FX.chips[FX.chip].fx.map(f=>[f.name,f.type,f.def])")
    for i, (n, t, c) in enumerate(fx):
        w = {o: v for o, v in ((16, t), (17, c & 7), (18, c >> 3)) if p0[o] != v}
        if n != "DRIVE": r.does(n, w, lambda: r.click("[data-fx]", i))
    r.click("[data-fx]", 2); r.idle(); r.does("echo +", {17: 1, 18: 6}, lambda: r.click("[data-nud=fa][data-d='1']")); r.does("echo -", {17: 1}, lambda: r.click("[data-nud=fa][data-d='-1']")); r.shot("fx_delay")
    r.does("repeats", {17: 7}, lambda: r.click("[data-fb='3']")); r.does("echo slider", {17: 1, 18: 0}, lambda: g.drag("#fa", .73, 0)); r.click("[data-act=back]") if g.js("!!document.querySelector('[data-act=back]')") else r.click("#un"); r.idle(); assert r.temp() == p0
    r.does("one string off", {so(5, 0) + 8: 0, so(5, 1) + 8: 0}, lambda: r.click("[data-fs]", 0)); r.does("effect off", {so(s, k) + 8: 0 for s in S6 for k in (0, 1)}, lambda: r.click("[data-f=fxAll]"))
    r.click("[data-f=fxAll]"); r.idle(); r.shot("fx_off"); r.click("[data-f=fxAll]"); r.idle(); assert r.temp() == p0; ok("Effect: %d effects, knobs, strings, on/off" % len(fx))
def p_v4(r, g, p0, mem):
    r.tab(7); r.wait("S.sens&&$('was').textContent&&$('bl').textContent!=null"); time.sleep(.5); r.click("[data-chip='2']"); r.wait("FX.chip==2"); r.tab(3); fx = g.js("FX.chips[2].fx.map(f=>[f.name,f.type,f.def,f.lo,f.hi])"); r.shot("v4", True)
    for i, (n, t, c, lo, hi) in enumerate(fx):
        w = {o: v for o, v in ((16, t), (17, c & 7), (18, c >> 3)) if p0[o] != v}
        if g.js("fxNow(P).name") != n: r.does(n, w, lambda: r.click("[data-fx]", i))
    r.click("[data-fx]", 3); r.idle(); b = r.temp(); r.does("the other half", {17: b[17] + 4}, lambda: r.click("[data-fa='1']")); r.does("variation", {17: 3}, lambda: r.click("[data-fb='3']")); r.shot("v4_amp"); r.tab(7); r.click("[data-chip='1']"); r.wait("FX.chip==1"); r.tab(3); r.shot("v3_same_patch"); ok("v4 chip names: %d effects" % len(fx))
def p_layers(r, g, p0, mem):
    r.tab(4); r.wait("T&&T[192+55]", 30); assert g.js("sel") == 63
    for m in (0, 1, 3, 4, 5): r.does("mode %d" % m, {20 + 20 * s: m for s in S6}, lambda: r.click("[data-mode='%d']" % m))
    r.click("[data-mode='3']"); r.idle(); r.does("how hard", {21 + 20 * s: 2 for s in S6}, lambda: r.click("[data-pt='2']")); r.shot("layers_switch", True); r.click("#un"); r.idle()
    r.click("[data-sels='48']"); r.does("two strings, sound 2 +1", {so(s, 1) + 4: p0[so(s, 1) + 4] + 1 for s in (4, 5)}, lambda: r.click("[data-ks='1'][data-d='1']")); r.click("[data-sels='15']"); r.does("four strings, sound 1 +oct", {so(s, 0) + 4: p0[so(s, 0) + 4] + 12 for s in range(4)}, lambda: r.click("[data-ks='0'][data-d='12']"))
    r.click("[data-sel='0']"); r.click("[data-sel='1']"); assert g.js("sel") == 12; r.does("-1", {so(s, 0) + 4: p0[so(s, 0) + 4] - 1 for s in (2, 3)}, lambda: r.click("[data-ks='0'][data-d='-1']")); r.does("-oct", {so(s, 1) + 4: p0[so(s, 1) + 4] - 12 for s in (2, 3)}, lambda: r.click("[data-ks='1'][data-d='-12']")); r.click("[data-sels='63']")
    for k in (0, 1):
        r.does("level", {so(s, k) + 2: 99 for s in S6}, lambda: r.click("[data-nud=lv%d][data-d='-1']" % k)); r.does("level slider", {so(s, k) + 2: None for s in S6}, lambda: g.drag("#lv%d" % k, 1, .4)); r.does("pan", {so(s, k) + 3: 8 for s in S6}, lambda: r.click("[data-nud=pa%d][data-d='1']" % k)); r.does("pan slider", {so(s, k) + 3: 0 for s in S6}, lambda: g.drag("#pa%d" % k, .5, 0)); r.does("fine", {so(s, k) + 5: 51 for s in S6}, lambda: r.click("[data-nud=fi%d][data-d='1']" % k)); r.does("fine slider", {so(s, k) + 5: 100 for s in S6}, lambda: g.drag("#fi%d" % k, .5, 1))
    lay = g.js("LAY.map(l=>l[0])")
    for i, n in enumerate(lay):
        a = r.temp(); r.click("[data-lay='%d']" % i); r.idle(); b = r.temp(); d = [x for x in range(188) if a[x] != b[x]]; assert d and all(20 <= x < 140 and ((x - 20) % 20 in (0, *range(11, 20)) or n == "Detune, wide" and (x - 20) % 20 == 5) for x in d), (n, d); r.click("#un"); r.idle(); assert r.temp() == a, n
    r.click("[data-pick='1']"); g.click("#tq"); g.type("flute"); r.shot("picker"); r.does("tone from the list", {**{so(s, 1): 0 for s in S6}, **{so(s, 1) + 1: 53 for s in S6}}, lambda: r.click("[data-tone='53']")); r.click("[data-pick='0']"); g.js("tq=''"); r.click("#over [data-tcat='Bass']"); r.shot("picker_bass"); assert g.js("document.querySelectorAll('[data-tone]').length") > 8; r.click("#over [data-f=shut]"); r.idle(); assert r.temp() == p0; ok("Layers: modes, string choice, sliders, %d quick layers, tone list" % len(lay))
def p_strings(r, g, p0, mem):
    r.tab(5)
    for d, x in ((-12, "-12"), (-1, "-1"), (1, "1"), (12, "12")): r.does("all pitch %d" % d, {so(s, k) + 4: p0[so(s, k) + 4] + d for s in S6 for k in (0, 1)}, lambda: r.click("[data-tr='%s']" % x))
    for v in (65, 3): r.does("tracking %d" % v, {148 + 3 * s: v for s in S6}, lambda: r.click("[data-tk='%d']:not([data-s])" % v)); r.does("tracking of string 6", {163: v}, lambda: r.click("[data-tk='%d'][data-s='5']" % v))
    r.does("oct up string 1", {so(0, 0) + 4: p0[so(0, 0) + 4] + 12, so(0, 1) + 4: p0[so(0, 1) + 4] + 12}, lambda: r.click("[data-so='0'][data-d='12']")); r.does("mute string 6", {so(5, 0) + 2: 0, so(5, 1) + 2: 0}, lambda: r.click("[data-mu='5']")); r.click("[data-mu='5']"); r.idle(); r.shot("strings_mute"); r.click("[data-mu='5']"); r.idle(); assert r.temp() == p0
    r.does("effect of string 2", {so(1, 0) + 8: 0, so(1, 1) + 8: 0}, lambda: r.click("[data-fs='1']")); r.does("level string 4", {so(3, 0) + 2: 99, so(3, 1) + 2: 99}, lambda: r.click("[data-nud=vo3][data-d='-1']")); b = r.does("level slider", {so(3, 0) + 2: None, so(3, 1) + 2: None}, lambda: g.drag("#vo3", 1, .5)); assert abs(b[so(3, 0) + 2] - 50) < 6 and b[so(3, 0) + 2] == b[so(3, 1) + 2]; ok("Strings: pitch, tracking, mute, effect, level")
def p_compare(r, g, p0, mem):
    r.tab(5)
    r.click("[data-tr='1']"); r.idle(); x = r.temp(); r.click("#ab"); r.idle(); assert r.temp() == p0 and g.js("$('ab').textContent") == "My version"; r.shot("compare"); r.click("#ab"); r.idle(); assert r.temp() == x; r.click("#un"); r.idle(); r.click("#re"); r.idle(); assert r.temp() == x
    for _ in range(3): r.click("[data-tr='12']")
    assert "as far as" in g.js("$('m').textContent"); r.idle(); 
    while g.js("S.un"): r.click("#un"); r.idle()
    assert r.temp() == p0 and r.bat() == mem; ok("Original / My version, Undo, Redo, the end of the pitch range; patch memory untouched so far")
def p_save(r, g, p0, mem):
    r.tab(5)
    r.click("[data-tr='1']"); r.idle(); x = r.temp(); r.click("#save"); r.shot("save"); g.js("$('sn').select()"); g.type("Night & <Day> 1"); r.click("[data-to='20']"); r.shot("save_to"); r.click("#ds"); r.wait("S.note=='Saved to I-35'"); r.idle()
    q = r.ask(BK + 188 * 20, 188)
    assert q[:16] == b"Night & <Day> 1 " and q[16:] == x[16:], q[:16]; assert g.js("$('nm').textContent").endswith("Night & <Day> 1"); ok("Save: name, place, one patch written")
def p_sounds(r, g, p0, mem):
    r.tab(2); r.wait("S.nb==64", 60); r.click("[data-pc='13']"); r.wait("S.pn==13"); r.idle(); g.click("#q"); g.type("desert"); assert g.js("document.querySelectorAll('.li').length") == 2; r.shot("search"); g.js("$('q').value='';q='';show()")
    for c in g.js("['All','Stars','Set list',...CATS.slice(1)]"): r.click("[data-cat='%s']" % c); r.used.add(c)
    r.click("[data-cat='Guitar']"); r.shot("kind_guitar"); r.click("[data-cat='All']"); r.click("[data-fav='5']"); r.wait("B.fav.includes(5)"); r.click("[data-fav='62']"); r.wait("B.fav.includes(62)"); r.click("[data-fav='5']"); r.wait("!B.fav.includes(5)")
    for i, n in enumerate((63, 13, 62)): r.click("[data-add='%d']" % n); r.wait("B.set.length==%d" % (i + 1))
    r.click("[data-cat='Set list']"); r.click("[data-up='2']"); r.wait("B.set.join()=='63,62,13'"); r.shot("setlist"); r.click("[data-del='0']"); r.wait("B.set.join()=='62,13'"); r.click("[data-song='0']"); r.wait("S.pn==62"); r.click("[data-cat='All']"); ok("Sounds: play, search, kinds, stars, set list")
def p_play(r, g, p0, mem):
    r.tab(2); r.wait("S.nb==64", 60); r.click("[data-pc='62']"); r.wait("S.pn==62")
    for i, n in enumerate((62, 13)): r.click("[data-add='%d']" % n); r.wait("B.set.length==%d" % (i + 1))
    r.tab(1); r.idle(); r.wait("document.querySelector('[data-song]')"); r.click("[data-step='1']"); r.wait("S.pn==13"); r.wait("document.querySelector('[data-song=\"1\"].on')"); r.click("[data-step='-1']"); r.wait("S.pn==62"); r.click("[data-song='1']"); r.wait("S.pn==13"); r.click("header [data-go='1']"); r.wait("S.pn==14"); r.click("header [data-go='-1']"); r.wait("S.pn==13"); r.idle()
    with r.lock: [r.pan.u.string(k, pluck(hz(OPEN[k]), 6), .5) for k in (6, 4, 3)]
    time.sleep(.25); r.shot("play_set"); r.click("#nm"); r.wait("tab==2"); r.tab(1); r.click("[data-f=fxAll]"); r.idle(); r.click("header [data-go='1']"); r.wait("S.pn==14"); r.idle(); r.click("header [data-go='-1']"); r.wait("S.pn==13"); r.idle(); r.wait("document.querySelector('[data-act=draft]')", 15); r.shot("draft"); r.click("[data-act=draft]"); r.idle(); assert g.js("fxOnN()") == 0; r.click("#un"); r.idle(); ok("Play: songs, next / before, arrows, effect, changes brought back")
def p_tune(r, g, p0, mem):
    r.tab(6); time.sleep(1); r.shot("tune_empty")
    with r.lock: r.pan.run(2500); r.pan.u.string(5, pluck(hz(42.21), 6), .5)
    time.sleep(.4); r.wait("S.tw==4&&S.tn[4]"); assert abs(g.js("S.tn[4][0]") / 10 - 21) < 4; r.shot("tune_high"); g.js("$('tuning').value=3;$('tuning').dispatchEvent(new Event('change',{bubbles:true}))"); r.wait("B.tuning==3"); g.js("$('tuning').value=0;$('tuning').dispatchEvent(new Event('change',{bubbles:true}))"); r.wait("B.tuning==0")
    with r.lock: r.pan.run(7000); 
    r.click("#st"); r.wait("S.strum==1"); r.idle(); t = r.temp(); assert t[141] == 1
    with r.lock: [r.pan.u.string(k, pluck(hz(OPEN[k] + c / 100), 6), .5) for k, c in ((1, 1), (2, -20), (3, 0), (4, 2), (5, 30), (6, -1))]
    time.sleep(.5); r.wait("S.tn&&S.tn.every(x=>x)"); r.wait("document.querySelectorAll('.ts.ok').length==4", 5); r.shot("tune_six"); r.tab(5); r.idle(); assert r.temp()[141] == 0; ok("Tune: one string, tunings, all six at once and back")
def p_more(r, g, p0, mem):
    r.tab(5); r.click("[data-tr='1']"); r.idle(); r.click("#save"); r.click("[data-to='20']"); r.click("#ds"); r.wait("S.note=='Saved to I-35'"); r.click("#un"); r.idle()
    r.tab(7); r.wait("S.sens", 30); m0 = r.bat(); r.click("[data-se='3'][data-d='1']"); r.wait("S.sens.slice(0,12)=='070403040707'"); time.sleep(.3)
    assert r.ask(num(0x52, 0, 0x0D), 6) == bytes((7, 4, 3, 4, 7, 7))
    r.click("[data-se='3'][data-d='-1']"); r.wait("S.sens.slice(0,12)=='070403030707'"); r.click("[data-se='0'][data-d='-1']"); r.wait("S.sens.slice(0,2)=='06'"); r.click("[data-f=sensBack]"); r.wait("S.sens.slice(0,12)==S.sens.slice(12)"); time.sleep(.4); assert r.bat() == m0
    with r.lock: [r.pan.u.string(k, pluck(hz(OPEN[k]), 20), g) for k, g in ((6, .9), (4, .5), (1, .3))]
    r.wait("S.raw[5]>40"); g.js("scrollTo(0,0)"); r.shot("more_meter"); assert g.js("S.raw[5]>S.raw[3]&&S.raw[3]>S.raw[2]"), g.js("S.raw"); r.click("[data-f=mkBackup]"); r.wait("S.bk>3"); r.shot("backup_runs"); r.wait("S.bk<0&&S.note=='Backup made'", 40); r.wait("document.querySelector('[data-put]')"); r.shot("more", True)
    r.click("[data-put]"); r.shot("sure"); r.click("#over [data-f=shut]"); r.click("[data-put]"); r.click("#over [data-f=yes]"); r.wait("S.q<100"); r.wait("S.q==100", 60); time.sleep(1); m1 = r.bat(); assert m1 == m0, [(hex(i), m0[i], m1[i]) for i in range(len(m0)) if m0[i] != m1[i]][:12]; r.click("[data-bdel]"); r.click("#over [data-f=yes]"); r.wait("!document.querySelector('[data-put]')")
    for q in ("[data-cfg='view=1']", "[data-cfg='view=0']", "[data-cfg='tuner=0']", "[data-cfg='tuner=1']", "[data-chip='0']", "[data-chip='2']", "[data-chip='1']"): r.click(q, wait=.7)
    assert g.js("B.view==0&&B.tuner==1&&FX.chip==1"); r.wait("document.querySelector('[data-was]')"); r.click("[data-was]"); r.idle(); assert r.temp()[:15] == b"RockinHarmonics"; r.click("#un"); r.idle()
    f = os.path.join(r.dir, "two.syx"); open(f, "wb").write(dt1(BK + 188 * 30, b"From a file     ") + dt1(BK + 188 * 31, b"From a file 2   ")); d = g.cmd("DOM.getDocument"); n = g.cmd("DOM.querySelector", nodeId=d["root"]["nodeId"], selector="#file")["nodeId"]; g.cmd("DOM.setFileInputFiles", nodeId=n, files=[f]); time.sleep(.4); r.shot("file"); assert "patches" in g.js("$('over').textContent"); r.click("#over [data-f=yes]"); time.sleep(1); r.wait("S.q==100", 20); time.sleep(.5)
    assert r.ask(BK + 188 * 30, 16) == b"From a file     " and r.ask(BK + 188 * 31, 16) == b"From a file 2   "
    ok("More: sensitivity, backup, put back, delete, old patches, a file, settings"); links = g.js("[...document.querySelectorAll('main a')].map(a=>a.getAttribute('href'))"); assert set(links) >= {"/home", "/update", "/old"}
def p_widths(r, g, p0, mem):
    for w in (320, 360, 430, 844):
        g.size(w, 700)
        for t in range(1, 8): r.tab(t); time.sleep(.15); over = g.js("document.documentElement.scrollWidth-innerWidth"); assert over <= 0, (w, t, over); small = g.js("[...document.querySelectorAll('button')].filter(b=>b.offsetParent&&b.getBoundingClientRect().height<36).map(b=>b.textContent)"); assert not small, (w, t, small)
        if w == 320: r.tab(5); r.shot("w320_strings"); r.tab(4); r.shot("w320_layers")
    ok("four widths")
PARTS = [k[2:] for k in list(globals()) if k.startswith("p_")]; ok = lambda t: SAID.append(t); SAID = []
def one(a):
    k, out, port = a; r = None; t = time.time()
    try: r = Run(out, port=port); globals()["p_" + k](r, r.g, r.temp(), r.bat()); assert not r.g.errors, r.g.errors; return k, True, "%s   (%d clicks, %.0f s)" % ("; ".join(SAID[-1:]), r.n, time.time() - t)
    except BaseException as e:
        import traceback
        try: r.shot("FAILED_" + k)
        except BaseException: pass
        return k, False, "".join(traceback.format_exc()[-900:]) + str(r and r.g.errors)
    finally:
        if r: r.close()
if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor, as_completed
    tidy(); build(); Unit("0.7"); a = sys.argv[1:]; out = a.pop(0) if a and a[0] not in PARTS else os.path.join(TMP, "pictures"); bad = 0; t = time.time(); print("pictures go to", out)
    with ProcessPoolExecutor(5) as ex:
        for f in as_completed([ex.submit(one, (k, out, 8060 + i)) for i, k in enumerate(a or PARTS)]): k, good, w = f.result(); bad += not good; print("ok  " if good else "BAD ", k, "-", w, flush=True)
    tidy(); print("%s, %.0f s" % ("all ok" if not bad else "%d BAD" % bad, time.time() - t)); sys.exit(bad > 0)
