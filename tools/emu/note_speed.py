"""How long from pick to note, and is the first pitch right? Real guitar notes (cut_notes.py) through the emulator's model of the pitch circuit.
  python -I tools/emu/note_speed.py NOTESFOLDER rom.bin [rom2.bin ...]      a rom may carry changes: rom.bin@a6b9=ff@a6c4=30   (bank 3 addresses, hex), and a note start setting: rom.bin#65 (1 fast, 65 safe, 3 wild)
GUESS="0.003 0 0" in the environment = other guesses about the pitch circuit (see gr50emu.cpp).
Times are from the emulator, not from the real box: good for comparing two versions, not as absolute numbers."""
import json, os, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); EMU = os.path.join(H, os.environ.get("EMU", "gr50emu.exe")); GAINS = (0.75, 0.45, 0.25)      # volts peak to peak from the pickup: hard, normal, soft (0.75 V nearly fills the level meter)
def work(job):
    rom, folder, notes, st, g = job; rom, _, speed = rom.partition("#"); L = ["run 1500"] + ["poke %04x %02x" % (0xE022 + 8 * i, int(speed or 1)) for i in range(6)] + (["guess " + os.environ["GUESS"]] if "GUESS" in os.environ else []) + ["watch 1"]
    for q in notes: L += ["string %d %s %g 48000" % (st, os.path.join(folder, q["file"]).replace("\\", "/"), g), "run 760", "note END", "run 60"]
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f: f.write("\n".join(L) + "\n")
    p = subprocess.run([EMU, rom, f.name], capture_output=True, text=True); os.unlink(f.name); out, k, r = p.stdout.splitlines(), -1, []
    if p.returncode: sys.exit("emulator stopped: " + "\n".join(out[-3:]))
    for l in out:
        w = l.split()
        if w[0] == "START": k += 1; t0 = float(w[2]); r.append(dict(q=notes[k], st=st, g=g, ev=[]))
        elif w[0] in ("ON", "OFF", "PER") and k >= 0 and int(w[1]) == st: r[-1]["ev"].append((w[0], float(w[2]) - t0, int(w[3]))); r[-1].setdefault("vel", int(w[4]) if w[0] == "ON" and float(w[2]) - t0 > 57 else None) if w[0] == "ON" and float(w[2]) - t0 > 57 else None
    return r
def judge(r):
    """early = started before the pick; ms = pick to note; cents = first pitch against the true one; fix = ms from note on until the pitch is right (within 60 cents) and stays so for 40 ms"""
    true, pick = r["q"]["period"] * 1500, r["q"]["pick"]; on = [t for e, t, p in r["ev"] if e == "ON"]; first = next((t for t in on if t > pick - 3), None)
    if first is None: return None
    per = [(t, 1200 * np.log2(true / p)) for e, t, p in r["ev"] if e == "PER" and t >= first and p]
    if not per: return None
    off = next((t for e, t, p in r["ev"] if e == "OFF" and t > first), 1e9); per = [x for x in per if x[0] < off + 1]; per = per or [(first, 9999)]; bad = [i for i, (t, c) in enumerate(per) if abs(c) > 60 and t < first + 60]
    fix = 0 if not bad else per[bad[-1] + 1][0] - first if bad[-1] + 1 < len(per) else 99
    return dict(ms=per[0][0] - pick, cents=per[0][1], fix=fix, vel=r.get("vel"), early=sum(t < pick - 3 for t in on), ons=sum(pick - 3 < t < pick + 150 for t in on), note=r["q"]["note"], st=r["st"], g=r["g"], kind=r["q"]["kind"], file=r["q"]["file"])
def patched(spec):
    if "#" in spec: a, b = spec.split("#"); return patched(a) + "#" + b
    f, *ch = spec.split("@")
    if not ch: return f
    m = bytearray(open(f, "rb").read())
    for c in ch: a, v = c.split("="); a = int(a, 16) - 0x8000 + 0xC000; v = bytes.fromhex(v); m[a:a + len(v)] = v
    o = tempfile.NamedTemporaryFile(suffix=".bin", delete=False); o.write(m); o.close(); return o.name
def table(folder, roms):
    L = json.load(open(os.path.join(folder, "list.json"))); res = {}; jobs = []
    for i, rom in enumerate(roms):
        for st in range(1, 7):
            N = [q for q in L if st in q["strings"]]
            for g in GAINS: jobs += [(i, (rom, folder, N[a:a + 25], st, g)) for a in range(0, len(N), 25)]
    with ThreadPoolExecutor(int(os.environ.get("JOBS", 12))) as ex:
        for (i, j), r in zip(jobs, ex.map(lambda j: work(j[1]), jobs)): res.setdefault(i, []).extend((x, judge(x)) for x in r)
    return res
if __name__ == "__main__":
    specs = sys.argv[2:]; res = table(sys.argv[1], [patched(s) for s in specs])
    for i, s in enumerate(specs):
        R = res[i]; print("\n" + os.path.basename(s)); print("  string  notes  none  pick to note, middle / slow 10 %    off by >60c  >150c  >600c   pitch right from, middle / slow 10 %   note ons   early")
        for st in (1, 2, 3, 4, 5, 6, 0):
            A = [j for r, j in R if (r["st"] == st or not st)]; J = [j for j in A if j]; ms = np.array([j["ms"] for j in J])
            c = np.abs([j["cents"] for j in J]); ok = [j["ms"] + j["fix"] for j in J]
            print("  %s  %5d %5d        %5.1f / %5.1f ms              %5.1f  %5.1f  %5.1f %%         %5.1f / %5.1f ms                       %.2f      %d" % ("  all " if not st else "   %d  " % st, len(A), len(A) - len(J), np.median(ms), np.percentile(ms, 90), *(100 * np.mean(c > x) for x in (60, 150, 600)), np.median(ok), np.percentile(ok, 90), np.mean([j["ons"] for j in J]), sum(j["early"] for j in J)))
    json.dump([[j for r, j in res[i]] for i in range(len(specs))], open(os.path.join(sys.argv[1], "last.json"), "w"))
