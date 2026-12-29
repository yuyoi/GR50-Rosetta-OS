"""JSW's idea: a hex pickup is six coils next to each other, so every coil hears the neighbours too. One string is picked, the other five are silent: does the bleed start ghost notes on them, and does the picked string still work?
  python -I tools/emu/bleed.py NOTESFOLDER rom.bin ...      levels = neighbour string, two strings away is 12 dB less. The real figure for a GK is not known."""
import json, os, subprocess, sys, tempfile; H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); import numpy as np
from concurrent.futures import ThreadPoolExecutor
EMU = os.path.join(H, "gr50emu_t.exe"); DB = (None, -30, -24, -20, -16, -12, -8); SENS = open(os.path.join(H, "..", "..", "backups", "from_unit", "his_string_sens.syx"), "rb").read().hex(" ")
def one(a):
    rom, D, Q, st, db, g = a; b = 10 ** (db / 20) if db else 0; L = ["key 0 0 1", "key 0 2 1", "key 1 4 1", "run 900", "key 0 0 0", "key 0 2 0", "key 1 4 0", "run 2500", "midi " + SENS, "run 200", "bleed %g %g" % (b, b / 4), "watch 1"]
    for q in Q: L += ["string %d %s %g 48000" % (st, D + "/" + q["file"], g), "run 500"]
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f: f.write("\n".join(L) + "\n")
    p = subprocess.run([EMU, rom, f.name], capture_output=True, text=True); os.unlink(f.name); r = []
    if p.returncode: sys.exit("emulator stopped: " + p.stdout[-200:])
    for l in p.stdout.splitlines():
        w = l.split()
        if w and w[0] == "START": r.append([set(), None, float(w[2]) + 60])
        elif w and w[0] == "ON" and r:
            if int(w[1]) == st: r[-1][1] = r[-1][1] or float(w[2]) - r[-1][2]
            else: r[-1][0].add(int(w[1]))
    return r
if __name__ == "__main__":
    D = sys.argv[1].replace("\\", "/"); V = [q for q in json.load(open(D + "/list.json")) if q["kind"] == "Vibrato"]; roms = sys.argv[2:]; n = int(os.environ.get("N", 10)); J = []
    for rom in roms:
        for db in DB:
            for st in range(1, 7):
                A = [q for q in V if st in q["strings"]]; A = A[::max(1, len(A) // n)][:n]; J += [(rom, D, A, st, db, g) for g in (.75, .4)]
    with ThreadPoolExecutor(int(os.environ.get("JOBS", 12))) as ex: X = list(ex.map(one, J))
    for rom in roms:
        print("\n" + rom + "\n  bleed to the neighbour     picks   picks with a ghost note: hard / softer     picked string sounds    pick to note, middle")
        for db in DB:
            R = [(j[5], z) for j, x in zip(J, X) if j[0] == rom and j[4] == db for z in x]; gh = [100 * np.mean([bool(z[0]) for g, z in R if g == q]) for q in (.75, .4)]; t = [z[1] for _, z in R if z[1] is not None]
            print("  %-12s (%3.0f %%)         %4d              %5.1f %% / %4.1f %%                      %5.1f %%               %.1f ms" % ("none" if db is None else "%d dB" % db, 100 * 10 ** (db / 20) if db else 0, len(R), *gh, 100 * len(t) / len(R), np.median(t)))
