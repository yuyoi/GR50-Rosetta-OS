"""Does the OS store every long message right, also while it is busy sending its screen or the string meter?   python tools/emu/midi_in_test.py NOTESFOLDER rom.bin ...
Eight 128-byte blocks of real tones (many zeros) per round (a lost 0 is the bad case: the checksum still fits and the rest lands one place off), then everything is read back. METER=1: every block comes right behind an F9. RING=1: strings are being picked."""
import json, os, random, subprocess, sys, tempfile; H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, os.path.join(H, "..")]; import budget as B, gr50_net as g; from concurrent.futures import ThreadPoolExecutor
def tones():                                                   # real tones, first 128 bytes: she clips numbers a setting cannot have
    M = {}; T0 = g.num(bytes((8, 0, 0))); [M.update({a + i: v for i, v in enumerate(d)}) for a, d in g.places(os.path.join(H, "..", "..", "patches", "gr50_rosetta.syx"))]; return [bytes(M[T0 + 256 * k + i] for i in range(128)) for k in range(64) if all(T0 + 256 * k + i in M for i in range(128))]
TONES = tones()
def one(a):
    rom, D, V, seed = a; r = random.Random(seed); W = []; L = list(B.INI[:-2]) + ["midi fd", "run 500"]; T0 = g.num(bytes((8, 0, 0)))
    for i in range(8):
        d = r.choice(TONES); at = T0 + 256 * (30 + i); W.append((at, d))
        if "RING" in os.environ: st = r.randint(1, 6); q = r.choice(V[st]); L += ["string %d %s %.2f 48000" % (st, D + "/" + q["file"], r.choice((.6, .4))), "run %.2f" % r.uniform(20, 90)]
        L += (["midi f9"] if "METER" in os.environ else []) + ["run %.2f" % r.uniform(0, 3), "midi " + g.frame(0x12, g.tri(at) + d).hex(" "), "run 260"]
    L += ["run 2500", "tx"]
    for at, d in W: L += ["midi " + g.frame(0x11, g.tri(at) + g.tri(128)).hex(" "), "run 330"]
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f: f.write("\n".join(L + ["tx"]) + "\n")
    p = subprocess.run([B.EMU, rom, f.name], capture_output=True, text=True); os.unlink(f.name); t = [bytes(int(x, 16) for x in l.split(":")[1].split()) for l in p.stdout.splitlines() if l.startswith("TX ")]
    if p.returncode or len(t) < 2: return None
    M = {}; [M.update({x[0] + i: v for i, v in enumerate(x[1])}) for x in map(g.dt1, g.split(t[-1])) if x]; o = [0, 0, 0, 0]
    for at, d in W: got = [M.get(at + i) for i in range(128)]; o[0 if bytes(v if v is not None else 255 for v in got) == d else 1 if None in got else 2 if got[:64] == list(d[:64]) or any(got[k:] == list(d[k + 1:]) + got[127:] for k in range(127)) else 3] += 1
    return o
if __name__ == "__main__":
    D = sys.argv[1].replace("\\", "/"); L = json.load(open(D + "/list.json")); V = {k: [q for q in L if k in q["strings"]] for k in range(1, 7)}; n = int(os.environ.get("SEEDS", 25))
    with ThreadPoolExecutor(int(os.environ.get("JOBS", 5))) as ex: X = list(ex.map(one, [(rom, D, V, s) for rom in sys.argv[2:] for s in range(n)]))
    for i, rom in enumerate(sys.argv[2:]):
        r = X[i * n:i * n + n]; ok = [x for x in r if x]; s = [sum(x[k] for x in ok) for k in range(4)]; print("%-62s %d blocks: right %d | not read back %d | shifted %d | not stored or other %d | emulator stopped %d" % (rom, sum(s), *s, n - len(ok)))
