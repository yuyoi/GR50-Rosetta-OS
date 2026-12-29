"""When does a note sound, and when does it sound RIGHT? Like note_speed.py, but a restart is counted fairly (a wrong start that is ended and started again is not "100 ms").
  EMU=gr50emu_t.exe JOBS=12 python -I tools/emu/right.py NOTESFOLDER rom.bin[#65] ...      EVERY=3 takes every third note
right = from here on 40 ms of the right pitch (60 cents) in one go. wrong = ms sounding at a wrong pitch in the first 60 ms after the pick. wrong shown = middle of the notes that have any."""
import json, os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import numpy as np, note_speed as N
from concurrent.futures import ThreadPoolExecutor
def judge(r):
    true, pick = r["q"]["period"] * 1500, r["q"]["pick"]; ev = [e for e in r["ev"]]; g = np.arange(pick - 3, pick + 150, .25); on = np.zeros(len(g), bool); per = np.zeros(len(g)); s = False; p = 0; i = 0
    for k, t in enumerate(g):
        while i < len(ev) and ev[i][1] <= t: e, _, v = ev[i]; i += 1; s = True if e == "ON" else False if e == "OFF" else s; p = v or p
        on[k] = s; per[k] = p
    if not on[:-160].any(): return None
    ok = on & (abs(1200 * np.log2(np.maximum(per, 1) / true)) < 60); run = np.convolve(ok, np.ones(160), "full")[159:]; rt = np.flatnonzero(run >= 160); m = (g < pick + 60) & on & ~ok
    return dict(st=r["st"], on=g[on.argmax()] - pick, right=g[rt[0]] - pick if len(rt) else 150, wrong=m.sum() * .25, first=ok[on.argmax() + 1], ons=sum(e == "ON" and pick - 3 < t < pick + 150 for e, t, _ in ev))
if __name__ == "__main__":
    D = sys.argv[1]; L = json.load(open(D + "/list.json"))[::int(os.environ.get("EVERY", 1))]; names = sys.argv[2:]; roms = [N.patched(x) for x in names]; J = []
    for k in range(len(roms)):
        for st in range(1, 7):
            Q = [q for q in L if st in q["strings"]]
            for g in N.GAINS: J += [(k, (roms[k], D, Q[a:a + 13], st, g)) for a in range(0, len(Q), 13)]
    with ThreadPoolExecutor(int(os.environ.get("JOBS", 12))) as ex: X = list(ex.map(lambda j: [judge(r) for r in N.work(j[1])], J))
    for k, rom in enumerate(names):
        A = [x for j, xs in zip(J, X) if j[0] == k for x in xs]; print("\n" + rom.replace("build_rom/", "")); print("  string  notes silent   sounds, ms (slow 10 %)    sounds RIGHT, ms (slow 10 %)   first pitch right   longer than 5 ms wrong   starts")
        for st in (1, 2, 3, 4, 5, 6, 0):
            B = [x for x, y in zip(A, [r for j in J if j[0] == k for r in [j[1][3]] * len(j[1][2])]) if not st or y == st]; G = [x for x in B if x]; c = lambda n: np.array([x[n] for x in G]); print("   %-4s  %5d %5d      %5.1f (%5.1f)              %5.1f (%5.1f)                  %3.0f %%                  %3.0f %%             %.2f" % (st or "all", len(B), len(B) - len(G), np.median(c("on")), np.percentile(c("on"), 90), np.median(c("right")), np.percentile(c("right"), 90), 100 * c("first").mean(), 100 * (c("wrong") > 5).mean(), c("ons").mean()))
