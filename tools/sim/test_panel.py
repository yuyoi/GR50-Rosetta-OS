"""Does the new panel firmware change exactly what it should, and nothing else? The real ESP code + the real GR-50 OS in the CPU emulator, PC only.
  python tools/sim/test_panel.py [0.6 | 0.7 | 0.8] [name ...]        about a minute, 5 processes. Every line must say ok
"All of the memory" = the GR-50's 64 KB battery memory, read straight out of the emulator before and after."""
import json, os, random, shutil, sys, tempfile, time; HERE = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path.insert(0, HERE)
from gr50_sim import *
PL, BK, TON = num(0x50, 0, 0), num(0x51, 0, 0), num(8, 0, 0); ROM = "0.6"; so = lambda s, k: 22 + 20 * s + 9 * k
class Bench:
    def __init__(s, patch=63, rom=None, keep=False, tab=3):      # tab 3 = the Effect page: no long lists are read there, so our own questions do not collide with the panel's
        s.u = Unit(rom or ROM); s.u.midi(bytes((0xC0, patch))); s.u.run(300); s.dir = os.path.join(TMP, "t%d_%d" % (os.getpid(), random.randrange(1 << 30))); s.p = Panel(s.u, s.dir); s.tab = tab; s.v = 0; s.all = []; s.run(3500)
    def st(s, v=0): c, b = s.p.req("/st", t=s.tab, v=v); assert c == 200; return json.loads(b)
    def run(s, ms, phone=True):
        while ms > 0:
            s.p.run(min(ms, 100)); ms -= 100
            if phone: s.st(1 << 30)
    def post(me, path_, ok=True, **a): c, b = me.p.req(path_, 1, **a); assert (c == 200) == ok, (path_, a, c, b); return b.decode()
    def set(s, l, tag=0, ok=True): return s.post("/set", ok, w="".join("%02x%02x" % x for x in l), tag=tag)
    def msgs(s): m, r = s.p.out(); s.all += m; return m, r
    def ask(s, at, n):                                                  # the panel may be asking something itself at that moment
        for _ in range(8):
            if d := s.u.ask(at, n): return d
            s.p.run(700)
        raise AssertionError("no answer")
    def temp(s): return s.ask(PL, 188)
    def bat(s): return s.u.mem()[0x4000:]
    def settle(s):                                                     # until the panel has said everything and the GR-50 listens again
        for _ in range(200):
            s.run(50)
            if not s.st()["out"]: break
        s.run(500)
    def cur(s): return bytes.fromhex(s.st()["p"])
    def ring(s, k, n=None, g=.4, secs=3.0): s.u.string(k, pluck(hz(n if n is not None else OPEN[k]), secs), g)
    def end(s): shutil.rmtree(s.dir, ignore_errors=True)
def differ(a, b): return [i for i in range(len(a)) if a[i] != b[i]]
def limit(o):
    if o < 16: return 32, 126
    if o < 19: return 0, 7
    if o == 19: return 0, 3
    if o < 140: v = [5, 3, 3, 63, 100, 14, 48, 100, 1, None, 1, 3, 63, 100, 14, 48, 100, 1, None, 1][(o - 20) % 20]; return None if v is None else (0, v)
    i = (o - 140) % 24
    if i < 6: v = [15, 1, 100, 24, None, None][i]; return None if v is None else (0, v)
    return (0, 127) if i % 3 == 0 else (0, 48) if i % 3 == 1 else (0, 65)
def t_every_place():
    "every one of the places the page may write: only that byte changes, everything else in the patch and all of the memory stays"
    b = Bench(); n = 0; mem = b.bat(); base = b.temp(); b.msgs()
    for o in range(188):
        l = limit(o)
        if l is None: assert "not possible" in b.set([(o, 1)], ok=False); continue
        track = o >= 146 and (o - 140) % 24 >= 6 and (o - 140) % 24 % 3 == 2; tone = 20 <= o < 140 and (o - 20) % 20 in (2, 3, 11, 12)
        v = (3 if base[o] != 3 else 65) if track else l[1] if base[o] != l[1] else l[1] - 1
        if tone and (o - 20) % 20 in (3, 12): v = (base[o] + 1) & 63
        if tone and (o - 20) % 20 in (2, 11): v = 0 if base[o] else 1
        for bad in (l[1] + 1, 127 if l[1] < 127 else 200): b.set([(o, bad)], ok=False)
        b.set([(o, v)]); b.settle(); want = bytearray(base); want[o] = v; got = b.temp(); assert got == bytes(want), (o, v, differ(got, want)); m, r = b.msgs()
        m = [x for x in m if x[4] == 0x12]; k = [x for x in m if x[5] == 0x50]; assert not r and len(k) == 1 and k[0] == dt1(PL + o, [v]), (o, [x.hex() for x in m], r); assert len(m) == 1 + tone and all(x[5] in (0x50, 4) for x in m), (o, [x[:8].hex() for x in m])
        b.post("/act", do="undo"); b.settle(); assert b.temp() == base, o; b.msgs(); n += 1
    assert b.bat() == mem; b.end(); return "%d places, 1 message each" % n
def t_tone():
    "another tone, live: the sound memory is the same as after a normal save and patch change; undo brings the old tone back"
    b = Bench(13); base = b.temp(); r0 = b.u.mem(); n = 0
    for pick in ([(0, 53)], [(1, 54), (3, 58)], [(3, 0)], [(2, 63)], [(0, 14), (1, 0), (2, 3)]):
        l = []
        for i, (g, t) in enumerate(pick):
            for s in range(6): l += [(22 + 20 * s + 9 * (i & 1), g), (23 + 20 * s + 9 * (i & 1), t)]
        b.set(l); b.settle(); live = b.u.mem(); w = b.temp(); exp = bytearray(base)
        for o, v in l: exp[o] = v
        assert w == bytes(exp)
        # the normal way, on a second GR-50
        u = Unit(ROM); u.midi(b"\xc0\x0c"); u.run(500); u.midi(dt1(BK + 188 * 13, w)); u.run(300); u.midi(b"\xc0\x0d"); u.run(900); ref = u.mem()
        zone = lambda m: m[0xD200 - 0xC000:0xDE00 - 0xC000] ; tones = lambda m: b"".join(m[0x1200 + 0x200 * s + 0x100 * k + 0x10:][:0xE0] for s in range(6) for k in range(2)); d = differ(tones(live), tones(ref)); assert not d, (pick, len(d)); n += 1
        b.post("/act", do="back"); b.settle(); assert b.temp() == base; assert tones(b.u.mem()) == tones(r0), "undo of the tone"
    b.end(); return "%d choices" % n
def t_history():
    "undo, redo, compare, back to the original, one finger movement = one undo, changes kept when he leaves the patch"
    b = Bench(); base = b.temp(); mem = b.bat(); R = random.Random(5); states = [base]; b.st()
    for i in range(30):
        l = [(o, R.randint(*limit(o))) for o in R.sample([o for o in range(20, 140) if limit(o) and (o - 20) % 20 not in (2, 3, 11, 12)] + [16, 17, 18], R.randint(1, 5))]; b.set(l); x = bytearray(states[-1])
        for o, v in l: x[o] = v
        states.append(bytes(x))
        if i % 3 == 0: b.run(400); assert b.temp() == states[-1]
    b.run(1500); assert b.temp() == states[-1]
    b.post("/act", do="ab"); b.run(1200); assert b.temp() == base and b.st()["ab"] == 1; b.set([(18, 1)], ok=False); b.post("/act", do="ab"); b.run(1200); assert b.temp() == states[-1]
    for k in range(29, -1, -1): b.post("/act", do="undo"); assert b.cur() == states[k], k
    b.post("/act", False, do="undo"); b.run(1500); assert b.temp() == base
    for k in range(1, 31): b.post("/act", do="redo"); assert b.cur() == states[k]
    b.post("/act", False, do="redo"); b.post("/act", do="back"); b.run(1500); assert b.temp() == base; b.post("/act", do="undo"); b.run(1500); assert b.temp() == states[-1]
    n = b.st()["un"]
    for v in range(0, 60, 5): b.set([(24, v)], tag=77); b.run(100)
    assert b.st()["un"] == n + 1 and b.cur()[24] == 55; b.post("/act", do="undo"); b.run(1200); assert b.temp() == states[-1]
    b.post("/go", n=5); b.run(1500); assert b.st()["pn"] == 5 and not b.st()["ch"]; b.post("/go", n=63); b.run(2500); s = b.st(); assert s["pn"] == 63 and s["dr"] == 1 and b.temp() == base; b.post("/act", do="draft"); b.run(1500); assert b.temp() == states[-1] and b.bat() == mem; b.end(); return "30 steps"
def t_save():
    "Save writes one patch and only that one, keeps the old one, checks it, and says so when it did not work"
    b = Bench(); mem0 = b.bat(); P0 = [b.ask(BK + 188 * n, 188) for n in range(64)]; b.set([(18, 2), (17, 5)] + [(i, ord(c)) for i, c in enumerate("Night Test 1    ")]); b.run(600); new = b.temp(); b.post("/save", n=20); b.run(1500); s = b.st(); assert s["note"] == "Saved to I-35", s["note"]
    P1 = [b.ask(BK + 188 * n, 188) for n in range(64)]; assert P1[20] == new and all(P0[i] == P1[i] for i in range(64) if i != 20); d = differ(mem0, b.bat()); assert d and max(d) - min(d) < 376, (min(d), max(d))      # in its memory a patch lies on every second byte
    assert b.temp() == new
    w = json.loads(b.p.req("/was")[1]); assert w and w[0][1] == 20 and w[0][2] == P0[20][:16].decode().strip(); b.post("/was", i=w[0][0]); b.run(3500); assert b.temp() == P0[20]; b.post("/save", n=20); b.run(1500); assert b.bat() == mem0, "put back by hand"
    b.post("/save", False, n=64); b.post("/save", False, n=-1); b.p.d.h_disk(0); b.set([(18, 5)]); b.run(300); m = b.bat(); b.post("/save", n=3); b.run(1500); assert "Not saved" in b.st()["note"] and b.bat() == m, "disk full"; b.p.d.h_disk(-1)
    if ROM != "stock":                                                  # Mem Protect on: what does she do?
        sy = b.ask(num(0x52, 0, 0), 19); prot = None
        for _ in range(1): b.u.key("SYSTEM")
        for _ in range(8):
            if "Protect" in b.u.lcd()[0] + b.u.lcd()[1]: prot = True; break
            b.u.key("BUP")
        if prot: b.u.key("VUP"); on = b.u.lcd(); b.u.key("PLAY"); b.run(1500); b.set([(18, 6)]); b.run(400); b.post("/save", n=4); b.run(1500); return b.end() or "Mem Protect page %r: %s" % (on[1].strip(), b.st()["note"])
    b.end(); return "1 patch"
def t_silent():
    "nothing goes to the GR-50 by itself: every page open for a while, strings played, patches chosen on the GR-50, no write and no patch change from us; questions only when it is quiet"
    b = Bench(tab=1); b.msgs(); b.p.log.clear(); mem = b.bat(); R = random.Random(3); heard = []
    for tab in (1, 2, 3, 4, 5, 6, 7, 2, 4):
        b.tab = tab
        for _ in range(3): b.ring(R.randint(1, 6), g=.4, secs=1.2); heard.append(b.p.clock.value); b.run(R.choice((300, 900, 2600)))
        b.u.key(R.choice(("VUP", "VDN", "ENTER")), ms=0, after=0) if tab == 5 else None; b.run(6000)
    m, r = b.msgs(); assert m and all(x[4] == 0x11 for x in m), [x.hex() for x in m if x[4] != 0x11][:3]; assert set(r) <= {0xF9, 0xFD}, r; assert b.bat() == mem
    near = 0
    for t, x in b.p.log:
        if x[:1] == b"\xf0": near += any(40 <= t - h < 1000 for h in heard)      # the first 40 ms: the note has not even been decided yet
    assert not near, near; b.end(); return "%d questions, 0 writes" % len(m)
def t_nophone():
    "no phone open: not even a question"
    b = Bench(); b.run(4000, False); b.msgs()
    for k in range(6): b.ring(k + 1); b.run(700, False)
    b.u.key("COM"); b.u.key("VUP"); b.run(20000, False); m, r = b.msgs(); assert not m and not r, (m, r); b.end(); return "25 s"
def t_ringing():
    "sliders moved while all six strings ring: nothing gets lost"
    n = 0
    for seed in range(8):
        R = random.Random(seed); b = Bench(R.choice((63, 13, 62, 0, 7))); b.run(1500); mem = b.bat(); exp = bytearray(b.temp()); P = [o for o in range(16, 140) if limit(o)]
        for k in range(1, 7): b.ring(k, OPEN[k] + R.randint(0, 5), .5, 8)
        b.run(300)
        for g in range(12):
            o = R.choice(P); tone = o >= 20 and (o - 20) % 20 in (2, 3, 11, 12); hi = limit(o)[1]
            for _ in range(1 if tone else R.randint(1, 12)): v = R.randint(0, min(hi, 2) if tone and hi == 3 else hi); b.set([(o, v)], tag=g + 1); exp[o] = v; b.p.run(R.randint(5, 60)); n += 1
            if R.random() < .3: b.ring(R.randint(1, 6), None, .6, 5)
        b.run(3500); got = b.temp(); assert got == bytes(exp), (seed, differ(got, exp)); assert b.bat() == mem; b.end()
    return "%d changes" % n
def t_soak():
    "the first change of a patch we have not read, while six strings ring: one question, then writes 40 ms apart. The GR-50 must not fall over (Roland's own OS does when it is flooded)"
    for seed in range(40):
        R = random.Random(100 + seed); u = Unit(ROM); u.midi(bytes((0xC0, R.randrange(64)))); u.run(300)
        for k in range(1, 7): u.string(k, pluck(hz(OPEN[k] + R.randint(0, 7)), 3), R.uniform(.2, .8))
        u.run(R.randint(100, 500))
        for _ in range(4):
            u.tx(); u.midi(frame(0x11, tri(PL) + tri(188))); u.run(300); d = b"".join(x[8:-2] for x in split(u.tx()) if x[4:8] == b"\x12\x50\0\0"); assert len(d) == 188, seed
            for _ in range(6): o = R.choice((16, 17, 18, 24, 26, 44)); u.midi(dt1(PL + o, [R.randint(0, 7)])); u.run(R.randint(4, 6) + 40)
            for _ in range(2): u.midi(dt1(num(4, 0, 0) + 246 * R.randrange(12), u.rom[0x10000 + 256 * R.randrange(64):][:246])); u.run(82 + 60)
            u.string(R.randint(1, 6), pluck(hz(OPEN[R.randint(1, 6)]), 2), .6)
    return "40 rounds, alive"
def t_backup():
    "the backup file holds every place, byte for byte, and Put back restores a changed GR-50"
    b = Bench(tab=7); mem = b.bat(); b.post("/backup", do="make", n="2026-12-28_0100")
    for _ in range(120):
        b.run(1000)
        if b.st()["bk"] < 0: break
    assert b.st()["note"] == "Backup made", b.st()["note"]; f = b.p.req("/backup", n="2026-12-28_0100")[1]; got = {num(*m[5:8]): m[8:-2] for m in split(f)}; assert len(got) == 137 and set(got) == set(own_bank()) and b.bat() == mem, len(got); bad = [tri(a).hex() for a, d in got.items() if b.ask(a, len(d)) != d]; assert not bad, bad[:8]
    L = json.loads(b.p.req("/backups")[1]); assert L == [["2026-12-28_0100", len(f)]], L; sz = len(f)
    for n in (0, 9, 63): b.u.midi(dt1(BK + 188 * n, b"X" * 16)); b.u.run(200)
    b.u.midi(dt1(TON + 256 * 5, b"Broken    ")); b.u.run(200); assert b.bat() != mem; b.post("/backup", do="put", n="2026-12-28_0100")
    for _ in range(90):
        b.run(1000)
        if b.st()["q"] == 100: break
    b.run(1500); d = differ(b.bat(), mem); assert not d, d[:9]; b.post("/backup", False, do="put", n="../x"); b.post("/backup", do="del", n="2026-12-28_0100"); assert json.loads(b.p.req("/backups")[1]) == []; b.end(); return "%d bytes, 137 places" % sz
def t_shift():
    "a file sent while the string meter runs: nothing is stored one place off (OS 0.7 loses a byte then, the panel must wait)"
    b = Bench(tab=7); mem = b.bat(); b.post("/backup", do="make", n="x")
    for _ in range(120):
        b.run(500)
        if b.st()["bk"] < 0: break
    R = random.Random(5)
    for i in range(6):
        b.run(R.randint(1500, 4000)); b.post("/backup", do="put", n="x")
        for _ in range(900):
            b.run(100)
            if b.st()["q"] == 100: break
        b.run(1500); d = differ(b.bat(), mem); assert not d, (i, d[:9])
    b.end(); return "6 times the whole memory"
def t_file():
    "a small file sent at any moment, also while the panel asks the GR-50 something: every patch in it arrives, and the list on the phone knows"
    b = Bench(tab=2); R = random.Random(3); wait = 0
    for i in range(25):
        b.tab = R.choice((2, 2, 4, 7)); b.run(R.choice((0, 0, 3000, 6000)) + R.randint(0, 900)); a, c = R.sample(range(60), 2); t = b"File %-11d" % i; f = dt1(BK + 188 * a, t) + dt1(BK + 188 * c, t[::-1])
        for _ in range(12):
            r = b.p.req("/midi", 1, ("x.syx", f), gap=60)
            if r[0] == 200: break
            assert b"Still" in r[1], r; wait += 1; b.run(350)
        assert r[0] == 200, r; b.run(6000); assert b.ask(BK + 188 * a, 16) == t and b.ask(BK + 188 * c, 16) == t[::-1], (i, b.tab, b.ask(BK + 188 * a, 16))
    b.tab = 3; b.run(9000); m = b.bat(); r = b.p.req("/midi", 1, ("x.syx", f * 1400), gap=60); assert r[0] == 409 and b"Too big" in r[1], r; b.run(2000); assert b.bat() == m; r = b.p.req("/midi", 1, ("x.syx", b"")); assert r[0] == 409, r; r = b.p.req("/midi", 1, ("x.syx", f), head=False); assert r[0] == 409 and b.bat() == m; b.set([(18, 3)]); b.run(600); assert b.temp()[18] == 3
    b.tab = 2; b.run(60000); assert b.st()["nb"] == 64; J = json.loads(b.p.req("/bank")[1]); names = json.dumps(J); assert t.decode().strip() in names; b.end(); return "25 files, asked again %d times" % wait
def t_effects():
    "every one of the 512 effect settings has exactly one name, for all chips"
    b = Bench(tab=3); J = json.loads(b.p.req("/fx")[1]); assert J["chip"] == 1
    for c in J["chips"]:
        for t in range(8):
            for k in range(64): assert sum(f["type"] == t and f["lo"] <= k <= f["hi"] for f in c["fx"]) == 1, (c["name"], t, k)
        for f in c["fx"]: assert f["lo"] <= f["def"] <= f["hi"] and len((f["bs"] or "1|2|3|4").split("|")) in ((4,) if f["how"] == 0 else (3,) if f["how"] == 2 else (4, 8)), f; assert f["a"] or f["hi"] - f["lo"] == 3, f; assert f["how"] or not f["as"] or len(f["as"].split("|")) == (f["hi"] - f["lo"] + 1) // 4, f
    b.end(); return ", ".join("%s: %d" % (c["name"], len(c["fx"])) for c in J["chips"])
def t_tuner():
    "the tuner reads every string within 3 cents, one at a time and all six at once; the patch is put back afterwards"
    b = Bench(tab=6); mem = b.bat(); base = b.temp(); worst = 0
    for k in range(1, 7):
        for c in (0, 17, -34):
            b.run(1500); b.ring(k, OPEN[k] + c / 100, .5, 2); b.run(1200); s = b.st(); assert s["tw"] == k - 1, (k, c, s["tn"]); e = s["tn"][k - 1][0] / 10 - c; worst = max(worst, abs(e)); assert abs(e) <= 3.5, (k, c, e); b.u.string(k, [0.] * 48, .1)
    b.run(2500); b.post("/act", do="strum"); b.run(600); t = b.temp(); assert differ(t, base) == [141] and t[141] == 1, differ(t, base)
    c = {1: 5, 2: -20, 3: 11, 4: -8, 5: 30, 6: -14}
    for k in c: b.ring(k, OPEN[k] + c[k] / 100, .5, 3)
    b.run(1800); s = b.st(); e = {k: round(s["tn"][k - 1][0] / 10 - c[k], 1) if s["tn"][k - 1] else None for k in c}; assert all(v is not None and abs(v) <= 4 for v in e.values()), e
    b.tab = 1; b.run(800); assert b.temp() == base; b.tab = 6; b.run(300); b.post("/act", do="strum"); b.run(500); assert b.temp()[141] == 1; b.run(5000, False); assert b.temp() == base and b.bat() == mem, "phone gone"; b.end(); return "worst %.1f cents, six at once %s" % (worst, list(e.values()))
def t_panel():
    "the GR-50's own buttons: the page follows, changes made there are never overwritten, and a write that hits the next patch is put right"
    b = Bench(62); b.set([(24, 60)]); b.run(400); b.u.key("COM", "AUP", "VUP"); b.run(2500); t = b.temp(); s = b.st(); assert bytes.fromhex(s["p"]) == t and t[24] == 60, (s["a"], s["b"], differ(bytes.fromhex(s["p"]), t))
    b.u.key("INT", "BUP", "VUP"); b.run(2500); t = b.temp(); assert b.cur() == t; b.set([(44, 33)]); b.run(400); w = bytearray(t); w[44] = 33; assert b.temp() == bytes(w); b.u.key("PLAY"); b.run(300)
    b.tab = 2; b.run(22000); assert b.st()["nb"] == 64; b.tab = 1; hit = 0
    for i in range(12):
        n = b.st()["pn"]; orig = b.ask(BK + 188 * ((n + 1) & 63), 188); [b.set([(o, (3 * i + o) % 7)]) for o in (24, 33, 44, 53, 64, 73, 84)]; b.p.run(3 * i + 1); b.u.d.e_key(*Unit.KEYS["VUP"], 1); b.p.run(40); b.u.d.e_key(*Unit.KEYS["VUP"], 0); b.p.run(400); b.run(2500); s = b.st()
        got = b.temp(); ref = b.ask(BK + 188 * s["pn"], 188); assert got == ref, (i, s["a"], differ(got, ref)); assert s["pn"] != n and not s["ch"], (i, s["pn"], n, s["ch"])
    b.end(); return "12 patch changes in the middle of writing"
def t_lists():
    "stars, set list, settings survive a restart; Next song walks the list; the old page and the old /midi way still work"
    b = Bench(); b.tab = 2; b.run(24000); b.post("/list", fav=5); b.post("/list", fav=63); b.post("/list", set="3f0d05"); b.post("/list", False, set="ff"); b.post("/cfg", view=1); b.post("/cfg", tuning=3); b.post("/cfg", chip=0); s = json.loads(b.p.req("/bank")[1]); assert s["fav"] == [5, 63] and s["set"] == [63, 13, 5] and s["n"][63][0] == "RS Desert Octave", s["set"]
    for want in (13, 5, 63): b.post("/go", d=1); b.run(900); assert b.st()["pn"] == want, (want, b.st()["pn"])
    b.post("/go", d=-1); b.run(900); assert b.st()["pn"] == 5; b.post("/go", s=1); b.run(900); assert b.st()["pn"] == 13; b.run(9000)
    q = Panel(b.u, b.dir); q.run(1500); s = json.loads(q.req("/bank")[1]); assert s["fav"] == [5, 63] and s["set"] == [63, 13, 5] and s["view"] == 1 and s["tuning"] == 3 and s["chip"] == 0 and s["n"][5], s; assert json.loads(q.req("/st", t=1, v=0)[1])["have"] == 1, "known from the disk"
    assert b"GR-50 Rosetta" in q.req("/old")[1]; c, x = q.req("/midi", 1, ("a.syx", dt1(BK + 188 * 40, b"Sent the old way") + dt1(PL + 18, [1]))); assert c == 200, x; q.run(700); assert b.ask(BK + 188 * 40, 16) == b"Sent the old way" and b.ask(PL + 18, 1) == b"\1"; assert q.req("/pc", 1, n=7)[0] == 200; q.run(500); assert b.u.lcd()[0].endswith("I-18"); assert q.req("/set", 1, head=False, w="1201")[0] == 403 and q.req("/save", 1, head=False, n=1)[0] == 403; b.end(); return "3 songs"
def t_sens():
    "string sensitivity: six bytes of the system memory, nothing else"
    b = Bench(tab=7); b.run(3000); s = b.st(); assert s["sens"] == "070403030707" * 2, s["sens"]; mem = b.bat(); b.post("/sens", s=2, v=5); b.run(3000); assert b.ask(num(0x52, 0, 0x0D), 6) == bytes((7, 4, 5, 3, 7, 7)); d = differ(mem, b.bat()); assert len(d) == 1, d; b.post("/sens", False, s=6, v=1); b.post("/sens", False, s=1, v=8); b.post("/sens", s=2, v=3); b.run(3000); assert b.bat() == mem
    b.ring(3, None, .5); b.run(3000); s = b.st(); assert (s["rn"] > 0) == (ROM in ("0.7", "0.8")), s["rn"]; b.end(); return "bars from the string meter: %s" % ("yes" if s["rn"] else "no, not in this OS")
def t_lost():
    "one message in six gets lost on the wire: the panel notices when he stops playing and sends it again"
    b = Bench(13); R = random.Random(9); mem = b.bat(); base = b.temp(); n = [0, 0]; send = b.u.midi; buf = bytearray()
    def bad(x):                                                        # only what the panel sends, whole messages
        buf.extend(x)
        while (e := buf.find(b"\xf7")) >= 0 or (buf and buf[0] != 0xF0):
            if buf[0] != 0xF0: send(buf[:1]); del buf[:1]; continue
            m = bytes(buf[:e + 1]); del buf[:e + 1]; n[0] += 1; drop = m[4] == 0x12 and R.random() < 1 / 6; n[1] += drop
            if not drop: send(m)
    tx = b.p.tx
    b.u.midi = bad; exp = bytearray(base)
    for i in range(30):
        o = R.choice([o for o in range(16, 140) if limit(o)]); v = R.randint(0, min(limit(o)[1], 2) if (o - 20) % 20 in (2, 11) and o >= 20 else limit(o)[1]); b.set([(o, v)]); exp[o] = v; b.run(R.choice((100, 400, 2500)))
    b.run(9000); b.u.midi = send; got = b.temp(); assert got == bytes(exp) and b.cur() == got, differ(got, exp); assert n[1] > 3 and b.bat() == mem
    u = Unit(ROM); u.midi(b"\xc0\x0c"); u.run(500); u.midi(dt1(BK + 188 * 13, got)); u.run(300); u.midi(b"\xc0\x0d"); u.run(900); tones = lambda m: b"".join(m[0x1210 + 0x100 * k:][:0xE0] for k in range(12)); assert tones(b.u.mem()) == tones(u.mem()), "tones"; b.end(); return "%d of %d messages lost, nothing missing at the end" % (n[1], n[0])
def t_meter():
    "string meter on (OS 0.7): settings changed meanwhile still arrive"
    b = Bench(tab=7); b.run(4000); w = [7, 4, 3, 3, 7, 7]; R = random.Random(4); assert b.st()["sens"][:12] == bytes(w).hex()
    for i in range(20): s, v = R.randrange(6), R.randrange(8); w[s] = v; b.post("/sens", s=s, v=v); b.run(R.randint(20, 900))
    b.run(3500); assert b.u.peek(0xE22D, 6) == bytes(w), (b.u.peek(0xE22D, 6), w); base = b.temp(); b.set([(18, 1), (so(0, 0) + 2, 44)]); b.run(4000); x = bytearray(base); x[18] = 1; x[so(0, 0) + 2] = 44; assert b.temp() == bytes(x); b.post("/go", n=3); b.run(4000); assert b.st()["pn"] == 3; b.end(); return "20 changes"
def t_dead():
    "no GR-50, or one with Roland's own chips: plain words, no crash"
    u = Unit("stock"); d = os.path.join(TMP, "dead%d" % os.getpid()); p = Panel(u, d); p.run(4000); s = json.loads(p.req("/st", t=1, v=0)[1]); assert "stock ROMs" in s["m"] and not s["have"], s; assert p.req("/set", 1, w="1201")[0] == 409 and p.req("/save", 1, n=1)[0] == 409; x = u.midi; u.midi = lambda b: 0; p.u = type("Off", (), dict(run=lambda *a: 0, tx=lambda *a: b"", midi=lambda *a: 0))(); p.run(4000); s = json.loads(p.req("/st", t=1, v=0)[1]); assert "Waiting" in s["m"]; assert p.req("/backup", 1, do="make", n="x")[0] == 409; shutil.rmtree(d, ignore_errors=True); return "ok"
TESTS = {k[2:]: v for k, v in list(globals().items()) if k.startswith("t_")}
def one(a):
    global ROM; name, ROM = a; t = time.time()
    try: return name, True, TESTS[name](), time.time() - t
    except BaseException as e:
        import traceback; return name, False, "%s: %s   [%s]" % (type(e).__name__, str(e)[:600], " <- ".join("%s:%d" % (f.name, f.lineno) for f in traceback.extract_tb(e.__traceback__)[::-1][:3])), time.time() - t
if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor, as_completed
    a = sys.argv[1:]; ROM = a.pop(0) if a and a[0] in ROMS else "0.6"; names = a or list(TESTS); t = time.time(); tidy(); build(); Unit(ROM); print("OS %s in the emulator" % ROM, flush=True); bad = 0
    with ProcessPoolExecutor(5) as ex:
        for f in as_completed([ex.submit(one, (n, ROM)) for n in names]): n, ok, w, s = f.result(); bad += not ok; print("%-4s %-12s %-70s %s  (%.0f s)" % ("ok" if ok else "BAD", n, w, "" if ok else TESTS[n].__doc__, s), flush=True)
    tidy(); print("%d of %d ok, %.0f s" % (len(names) - bad, len(names), time.time() - t)); sys.exit(bad > 0)
