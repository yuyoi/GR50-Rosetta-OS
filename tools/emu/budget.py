"""Where do the milliseconds go, from the pick to the sound chip? Real guitar notes in the emulator with real clock counts (gr50emu_t.exe), alone and while the other five strings ring.
  python -I tools/emu/budget.py NOTESFOLDER rom.bin [rom2.bin ...]      PROG=patch number (0 = I-11), N=notes per string
seen = pick noticed | wave = the half wave that settles it | ON = the OS starts the note | first / all = volume of the first / last voice of the note written to the sound chip"""
import json, os, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); EMU = os.path.join(H, "gr50emu_t.exe"); PROG = int(os.environ.get("PROG", 0)); N = int(os.environ.get("N", 10))
INI = ["key 0 0 1", "key 0 2 1", "key 1 4 1", "run 900", "key 0 0 0", "key 0 2 0", "key 1 4 0", "run 2500", *([y for x in open(os.environ["SYX"], "rb").read().split(b"\xf0")[1:] for y in ("midi f0 " + x.split(b"\xf7")[0].hex(" ") + " f7", "run %g" % (len(x) * .32 + 60))] if "SYX" in os.environ else []), "midi c0 %02x" % PROG, "run 300"]      # without SYX the patch change does nothing: always I-11 (the control channel comes with the bank)
def work(a):
    rom, D, st, q, g, ring, wait = a; L = list(INI)
    for i, (k, f) in enumerate(ring): L += ["string %d %s 0.5 48000" % (k, f), "run %g" % (17 + 7 * i)]
    L += ["run %g" % (90 + wait), "watch 4", "string %d %s %g 48000" % (st, D + "/" + q["file"], g), "run 125", "watch 0"]
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f: f.write("\n".join(L) + "\n")
    p = subprocess.run([EMU, rom, f.name], capture_output=True, text=True); os.unlink(f.name); t0 = None; r = dict(st=st, busy=bool(ring), loops=[]); hw = None
    if p.returncode: sys.exit("emulator stopped: " + p.stdout[-300:])
    for l in p.stdout.splitlines():
        w = l.split()
        if not w: continue
        if w[0] == "START": t0 = float(w[2]) + q["pick"] if int(w[1]) == st and "watching" in r else t0; continue
        if w[0] == "LOOP": r["loops"].append(float(w[1]))
    for l in p.stdout.splitlines():                              # the START of our string is the last one
        w = l.split()
        if w and w[0] == "START": t0 = float(w[2]) + q["pick"]
    for l in p.stdout.splitlines():
        w = l.split()
        if not w: continue
        if w[0] in ("HW", "LV", "PICK", "ON") and int(w[1]) == st:
            t = float(w[2]) - t0
            if t < -1: continue
            if w[0] == "HW" and "on" not in r: hw = t
            elif w[0] == "PICK" and "seen" not in r: r["seen"] = t
            elif w[0] == "ON" and "on" not in r: r["on"] = t; r["wave"] = hw
        elif w[0] == "CHIP" and "on" in r and w[2][:3] in ("058", "059", "05a", "05b", "05c", "05d", "05e", "05f") and w[5] == "6274":
            t = float(w[1]) - t0
            if t < r["on"] + 8 and int(w[2], 16) % 4 == 0: r.setdefault("first", t); r["all"] = t
    d = np.diff([x for x in r["loops"]]); r["loop"] = d.tolist(); return r
def main():
    import hold; RD = tempfile.mkdtemp().replace("\\", "/"); RF = {}                # ringing strings = calculated notes that start exactly once: released voices never die in this emulator, so double starts would leave extra ones behind
    for k in range(1, 7): RF[k] = "%s/r%d.f32" % (RD, k); x = hold.gk((64, 59, 55, 50, 45, 40)[k - 1] + k % 3, .15, k); x.tofile(RF[k])
    D = sys.argv[1].replace("\\", "/"); L = json.load(open(D + "/list.json")); V = [q for q in L if q["kind"] == "Vibrato"]; jobs = []; roms = sys.argv[2:]
    for rom in roms:
        for st in range(1, 7):
            A = [q for q in V if st in q["strings"]]; A = A[::max(1, len(A) // N)][:N]
            for i, q in enumerate(A):
                ring = [(k, RF[k]) for k in range(1, 7) if k != st]
                for b in ((), ring): jobs.append((rom, D, st, q, (.75, .45)[i % 2], b, i * .37))
    with ThreadPoolExecutor(int(os.environ.get("JOBS", 12))) as ex: R = list(ex.map(work, jobs))
    for rom in roms:
        print("\n" + rom)
        for busy in (False, True):
            print("  %s     string  notes   pick>seen  >wave   >ON   >first voice  >all voices  = TOTAL (slow 10%%)" % ("other strings ringing" if busy else "one string alone     "))
            for st in (1, 2, 3, 4, 5, 6, 0):
                J = [r for j, r in zip(jobs, R) if j[0] == rom and r["busy"] == busy and (r["st"] == st or not st)]; G = [r for r in J if "all" in r and "seen" in r]
                if not G: print("                               %s  none of %d" % (st or "all", len(J))); continue
                m = lambda f: np.mean([f(r) for r in G]); print("                               %-3s  %2d/%-3d     %4.1f     %4.1f    %4.2f      %4.2f         %4.2f        %5.1f (%.1f)" % (st or "all", len(G), len(J), m(lambda r: r["seen"]), m(lambda r: r["wave"] - r["seen"]), m(lambda r: r["on"] - r["wave"]), m(lambda r: r["first"] - r["on"]), m(lambda r: r["all"] - r["first"]), m(lambda r: r["all"]), np.percentile([r["all"] for r in G], 90)))
            lo = np.concatenate([r["loop"] for j, r in zip(jobs, R) if j[0] == rom and r["busy"] == busy]); print("       main loop, ms: middle %.2f, slow 10%% %.2f, longest %.2f" % (np.median(lo), np.percentile(lo, 90), lo.max()))
if __name__ == "__main__": main()
