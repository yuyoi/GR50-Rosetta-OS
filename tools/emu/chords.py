"""Stress: six strings picked at random for 3 s in a random patch, then silence. Is every string quiet, every voice let go, every MIDI note ended?   python -I tools/emu/chords.py NOTESFOLDER rom.bin ...   SEEDS=36   SYX=bank.syx loads his bank first, PROGS=56-63 picks from those patches only   BLEED=-20 = dB of the neighbour strings in every coil"""
import json, os, random, subprocess, sys, tempfile; H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); import budget as B, test_rosetta as T
from concurrent.futures import ThreadPoolExecutor
def syx(v): return [y for x in open(os.environ[v], "rb").read().split(b"\xf0")[1:] for y in ("midi f0 " + x.split(b"\xf7")[0].hex(" ") + " f7", "run %g" % (len(x) * .32 + 60))] if v in os.environ else []
LOAD, AFTER = syx("SYX"), syx("SYX_AFTER")                              # AFTER = into the playing patch, after the patch change
def one(a):
    rom, D, V, seed = a; r = random.Random(seed); lo, hi = map(int, os.environ.get("PROGS", "0-63").split("-")); prog = r.randint(lo, hi); L = list(B.INI[:-2]) + LOAD + ["midi c0 %02x" % prog, "run 400"] + AFTER + (["bleed %g %g" % (10 ** (float(os.environ["BLEED"]) / 20), 10 ** (float(os.environ["BLEED"]) / 20) / 4)] if "BLEED" in os.environ else []) + ["tx", "watch 1"]; ev = []
    for st in range(1, 7):
        t = r.uniform(0, 200)
        while t < 3000: ev.append((t, st)); t += r.choice((90, 150, 300, 700)) * r.uniform(.7, 1.3)
    ev.sort(); now = 0; n = 0
    for t, st in ev: q = r.choice(V[st]); L += ["run %.2f" % max(.01, t - now), "string %d %s %.2f 48000" % (st, D + "/" + q["file"], r.choice((.75, .5, .3)))]; now = t
    if "METER" in os.environ: L = [y for i, x in enumerate(L) for y in ((x, "midi f9") if i > L.index("watch 1") and i % 12 == 0 else (x,))]; L.insert(L.index("watch 1"), "midi fd")      # the string meter of 0.7 runs all the time
    L += ["run 1500", "tx", "peek c320 c325", "peek c340 c345", "peek c500 c55f", "peek c590 c5cf", "peek c790 c7cf", "lcd"]
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f: f.write("\n".join(L) + "\n")
    p = subprocess.run([B.EMU, rom, f.name], capture_output=True, text=True); os.unlink(f.name); o = p.stdout.splitlines(); P = [[int(x, 16) for x in l.split(":")[1].split()] for l in o if l.startswith("PEEK")]; bad = []
    if p.returncode or len(P) != 5: return ["emulator stopped: " + " ".join(o[-2:])], len(ev), 0, 0, 0, 0
    w = lambda m, i: m[i] | m[i + 1] << 8
    if any(P[0]) or any(P[1]): bad.append("string still on")
    hang = 0
    for k in range(6):
        v = w(P[2], 6 + 16 * k); c = 0
        while v != 0xFFFF and v < 0x40 and c < 40: hang += not P[4][v] & 0x40; v = w(P[3], v); c += 1
    if hang: bad.append("%d voices not let go" % hang)
    m = T.Midi(); on = {}; ons = 0
    for b in [bytes(int(x, 16) for x in l.split(":")[1].split()) for l in o if l.startswith("TX ")][-1:]:
        for e in m.feed(b):
            x = e[1] if len(e) > 1 and isinstance(e[1], (bytes, bytearray, list, tuple)) else e
            if len(x) == 3 and isinstance(x[0], int) and x[0] & 0xF0 in (0x80, 0x90):
                k = (x[0] & 15, x[1]); d = 1 if x[0] & 0xF0 == 0x90 and x[2] else -1; on[k] = on.get(k, 0) + d; ons += d > 0
    if any(v > 0 for v in on.values()): bad.append("MIDI notes left on: %s" % {k: v for k, v in on.items() if v > 0})
    PK = []; E = {k: [] for k in range(1, 7)}
    for l in o:
        x = l.split()
        if x and x[0] == "START": PK.append((float(x[2]) + 60, int(x[1])))
        elif x and x[0] in ("ON", "OFF"): E[int(x[1])].append((float(x[2]), x[0] == "ON"))
    ans = []; starts = sum(z for k in E for _, z in E[k]); short = 0
    for k in E: short += sum(1 for (t, z), (u, y) in zip(E[k], E[k][1:]) if z and not y and u - t < 12)
    for t, st in PK:                                                     # is the string sounding 25 to 60 ms after the pick (at least half of that time)?
        e = E[st]; g = [t + 25 + i for i in range(36)]; ans.append(sum(([z for u, z in e if u <= x] or [False])[-1] for x in g) >= 18)
    return bad, len(ev), ons, sum(ans), starts, short, [l for l in o if l.startswith("LCD")][-1][5:40]
if __name__ == "__main__":
    D = sys.argv[1].replace("\\", "/"); L = json.load(open(D + "/list.json")); V = {k: [q for q in L if k in q["strings"]] for k in range(1, 7)}; n = int(os.environ.get("SEEDS", 36)); J = [(r, D, V, s) for r in sys.argv[2:] for s in range(n)]
    with ThreadPoolExecutor(int(os.environ.get("JOBS", 12))) as ex: X = list(ex.map(one, J))
    for i, r in enumerate(sys.argv[2:]):
        Y = X[i * n:(i + 1) * n]; print("%s: %d rounds, %d picks, %d sound 25-60 ms later, %d note starts (%d of them shorter than 12 ms), %d MIDI notes, rounds with a fault: %d" % (r, n, *(sum(y[i] for y in Y) for i in (1, 3, 4, 5, 2)), sum(bool(y[0]) for y in Y)))
        for s, y in enumerate(Y):
            if y[0]: print("   round", s, y[0])
    if LOAD or AFTER: print("last screens:", sorted({y[6] for y in X if len(y) > 6}))
