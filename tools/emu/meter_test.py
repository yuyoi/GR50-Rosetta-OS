"""Does the string meter of OS 0.7 read back the bleed we put in?   python -I tools/emu/meter_test.py NOTESFOLDER rom.bin"""
import json, os, subprocess, sys, tempfile; H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, os.path.join(H, "..")]; import numpy as np, meter_lib as ML
from concurrent.futures import ThreadPoolExecutor
EMU = os.path.join(H, "gr50emu_t.exe"); SENS = open(os.path.join(H, "..", "..", "backups", "from_unit", "his_string_sens.syx"), "rb").read().hex(" ")
def one(a):
    rom, D, q, st, db, ask = a; b = 10 ** (db / 20) if db else 0
    L = ["key 0 0 1", "key 0 2 1", "key 1 4 1", "run 900", "key 0 0 0", "key 0 2 0", "key 1 4 0", "run 2500", "midi " + SENS, "run 200", "bleed %g %g" % (b, b / 4)] + (["midi fd", "run 400"] if ask != "nofd" else []) + ["tx", "midi f9", "run 100", "string %d %s 0.6 48000" % (st, D + "/" + q["file"]), "run 700", "tx", "run 2500", "tx", "run 1000", "tx", "lcd"]
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f: f.write("\n".join(L) + "\n")
    p = subprocess.run([EMU, rom, f.name], capture_output=True, text=True); os.unlink(f.name); T = [bytes(int(x, 16) for x in l.split(":")[1].split()) for l in p.stdout.splitlines() if l.startswith("TX ")]; return T, p.stdout[-300:]
if __name__ == "__main__":
    D = sys.argv[1].replace("\\", "/"); V = [q for q in json.load(open(D + "/list.json")) if q["kind"] == "Vibrato"]; rom = sys.argv[2]; J = []
    for db in (None, -30, -24, -18, -12):
        for st in range(1, 7): A = [q for q in V if st in q["strings"]]; J.append((rom, D, A[len(A) // 2], st, db, "")); J.append((rom, D, A[len(A) // 4], st, db, ""))
    J.append((rom, D, J[0][2], 3, -12, "nofd"))
    with ThreadPoolExecutor(int(os.environ.get("JOBS", 12))) as ex: X = list(ex.map(one, J))
    for db in (None, -30, -24, -18, -12):
        near, far, ok, n, pk = [], [], 0, [], []
        for j, (T, o) in zip(J, X):
            if j[4] != db or j[5]: continue
            M = ML.decode(T[1]); s, p, d = ML.bleed(M); ok += s == j[3]; n.append(len(M)); pk.append(p[s - 1])
            for k in range(6):
                if k + 1 != s: (near if abs(k + 1 - s) == 1 else far if abs(k + 1 - s) == 2 else []).append(d[k])
        f = lambda L: "%s of %d heard%s" % (sum(v is not None for v in L), len(L), "" if not any(v is not None for v in L) else ", middle %.1f dB (%.1f to %.1f)" % (np.median([v for v in L if v is not None]), min(v for v in L if v is not None), max(v for v in L if v is not None)))
        print("put in %-6s right string %2d/12  messages in 0.8 s %d-%d  picked string reads %d-%d | next string: %s | two away: %s" % ("none" if db is None else "%d dB" % db, ok, min(n), max(n), min(pk), max(pk), f(near), f(far)))
    print("stops by itself: messages in the last second:", {len(ML.decode(T[3])) for (T, o), j in zip(X, J) if not j[5]}, "| without FD first: messages", len(ML.decode(X[-1][0][1])))
