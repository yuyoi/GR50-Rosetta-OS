"""Do notes keep sounding, and does a new pick on a ringing string work? (note_speed.py only looks at the start.)
  python -I tools/emu/hold.py NOTESFOLDER rom.bin [rom2.bin ...]
Real notes that ring (no palm mutes): 1. alone, 2. picked again on the ringing string at another fret. 3. calculated GK-like notes (pickup at the bridge: strong harmonics), standard and drop B open strings. Emulator, guessed pitch circuit."""
import json, os, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from scipy.signal import lfilter
H = os.path.dirname(os.path.abspath(__file__)); EMU = os.path.join(H, "gr50emu.exe"); FS = 48000; PRE = int(.06 * FS); hz = lambda n: 440 * 2 ** ((n - 69) / 12); rng = np.random.default_rng(3)
def gk(n, p, st):
    t = np.arange(int(.7 * FS)) / FS; f = hz(n); y = np.zeros(len(t))
    for h in range(1, 60):
        fh = f * h * np.sqrt(1 + 6e-5 * h * h)
        if fh < 9000: y += np.sin(np.pi * h * p) * np.exp(-t * (.6 + .25 * h)) * np.sin(2 * np.pi * fh * t)
    y *= 1 - np.exp(-t / .0007); y += rng.normal(size=len(t)) * np.exp(-t / .003) * .05 * abs(y).max(); z = y.copy(); k = 1 - np.exp(-2 * np.pi * 3.3 * hz((64, 59, 55, 50, 45, 40)[st - 1]) / FS)
    for _ in range(2): z = lfilter([k], [1, k - 1], z)                          # strength is set after the string's low pass: that is what the level meter sees
    y /= np.ptp(z[:FS // 5]); return np.concatenate([np.zeros(PRE), y]).astype(np.float32)
def run(a):
    rom, st, f, g, picks = a; ln = os.path.getsize(f) / 4 / FS * 1000
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as q: q.write("run 1500\nwatch 1\nstring %d %s %g %d\nrun %d\n" % (st, f.replace("\\", "/"), g, FS, ln + 20))
    o = subprocess.run([EMU, rom, q.name], capture_output=True, text=True); os.unlink(q.name); ev = []; t0 = None
    if o.returncode: sys.exit("emulator stopped: " + o.stdout[-300:])
    for l in o.stdout.splitlines():
        w = l.split()
        if w and w[0] == "START": t0 = float(w[2])
        elif w and w[0] in ("ON", "OFF", "PER") and t0 is not None and int(w[1]) == st: ev.append((w[0], float(w[2]) - t0, int(w[3])))
    r = []
    for k, (at, per) in enumerate(picks):                                    # per pick: ms until it sounds at the right pitch and stays, share of the next 250 ms with sound / with the right pitch, number of starts
        grid = np.arange(at, at + 250, .5); on = np.zeros(len(grid), bool); pit = np.zeros(len(grid)); s = False; p = 0; i = 0
        for j, t in enumerate(grid):
            while i < len(ev) and ev[i][1] <= t:
                e, _, v = ev[i]; i += 1
                if e == "ON": s = True
                elif e == "OFF": s = False
                p = v or p
            on[j] = s; pit[j] = p
        c = np.abs(1200 * np.log2(np.maximum(pit, 1) / (per * 1500))); ok = on & (c < 60); octave = on & (abs(c - 1200) < 200); good = np.flatnonzero(~ok); r.append(dict(started=bool(on[8:].any()), sound=on[80:].mean(), right=ok[80:].mean(), octave=octave[80:].mean(), end=bool(on[-20:].all()), starts=sum(e == "ON" and at <= t < at + 250 for e, t, _ in ev)))
    return r
def main():
    N, roms = sys.argv[1], sys.argv[2:]; L = [q for q in json.load(open(os.path.join(N, "list.json"))) if q["kind"] in ("Vibrato", "Bendings", "Single", "Slides") or "Vib" in q["kind"]]; D = tempfile.mkdtemp(); jobs = []; print("ringing notes:", len(L), sorted({q["kind"] for q in L}))
    for st in range(1, 7):
        A = [q for q in L if st in q["strings"] and q["kind"] != "Bendings"][:16]; X = [np.fromfile(os.path.join(N, q["file"]), np.float32) for q in A]
        for i, q in enumerate(A):
            for g in (.75, .3): jobs.append(("1 alone", st, os.path.join(N, q["file"]), g, [(q["pick"], q["period"])]))
            j = (i + 3) % len(A); n = PRE + int(.32 * FS)
            if A[j]["note"] == q["note"]: continue
            y = X[i][:n].copy(); y[-96:] *= np.linspace(1, 0, 96); s = int(A[j]["pick"] / 1000 * FS); y = np.concatenate([y, X[j][s - 48:]]); f = os.path.join(D, "re_%d_%d.f32" % (st, i)); y.astype(np.float32).tofile(f)
            for g in (.75, .3): jobs.append(("2 picked again while it rings", st, f, g, [(n / FS * 1000 + 1, A[j]["period"])]))
        for name, n in (("3 GK-like, standard open", (64, 59, 55, 50, 45, 40)[st - 1]), ("4 GK-like, drop B open", (61, 56, 52, 47, 42, 35)[st - 1])) + ((("5 GK-like, drop B low string fret 1-4", None),) if st == 6 else ()):
            for m in ([n] if n else [36, 37, 38, 39]):
                for p in (.07, .12, .18, .25):
                    f = os.path.join(D, "gk_%d_%d_%g.f32" % (st, m, p)); gk(m, p, st).tofile(f)
                    for g in (.75, .45, .25): jobs.append((name, st, f, g, [(60, 1000 / hz(m))]))
    jobs = [j for j in jobs if j[0][0] in os.environ.get("ONLY", "12345")]
    with ThreadPoolExecutor(int(os.environ.get("JOBS", 12))) as ex: R = list(ex.map(run, [(r, *j[1:]) for r in roms for j in jobs]))
    for k, r in enumerate(roms):
        print("\n" + r + "\n  %-40s string  tries  silent  still on after 250 ms   sound / right pitch / octave up, part of 40-250 ms   starts" % ""); Q = R[k * len(jobs):(k + 1) * len(jobs)]
        for name in sorted({j[0] for j in jobs}):
            for st in range(1, 7):
                B = [x[-1] for j, x in zip(jobs, Q) if j[0] == name and j[1] == st]
                if B: print("  %-40s   %d     %3d    %3d        %3.0f %%                   %3.0f / %3.0f / %3.0f %%                               %.2f" % (name, st, len(B), sum(not b["started"] for b in B), *(100 * np.mean([b[z] for b in B]) for z in ("end", "sound", "right", "octave")), np.mean([b["starts"] for b in B])))
if __name__ == "__main__": main()
