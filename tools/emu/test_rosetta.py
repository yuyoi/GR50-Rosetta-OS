"""Boots stock and Rosetta in the emulator and compares them.  python -I tools/emu/test_rosetta.py   (run tools/build_rosetta.py first; strings, legacy or mirror behind it = only that part)"""
import os, random, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(H, "..", ".."); EMU = os.path.join(H, "gr50emu.exe")
STOCK, NEW = os.path.join(R, "dumps", "os_v1.10", "merged_v1.10.bin"), os.path.join(R, "build_rom", "gr50_rosetta_merged.bin")
def dt1(addr, data, cmd=0x12): b = list(addr) + list(data); return "midi " + " ".join("%02x" % x for x in [0xF0, 0x41, 0x10, 0x16, cmd] + b + [(128 - sum(b) % 128) % 128, 0xF7])
def press(r, b, ms=60): return ["key %d %d 1" % (r, b), "run %d" % ms, "key %d %d 0" % (r, b), "run 120"]
def run(rom, lines):
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f: f.write("\n".join(lines) + "\n")
    p = subprocess.run([EMU, rom, f.name], capture_output=True, text=True); os.unlink(f.name); out = p.stdout.splitlines()
    if p.returncode: print("\n".join(out[-3:])); sys.exit("emulator stopped")
    lcd = [l[5:21] + l[24:40] for l in out if l.startswith("LCD")]; tx = [bytes(int(x, 16) for x in l.split(":")[1].split()) for l in out if l.startswith("TX ")]; return lcd, tx, out
class Midi:
    """splits a byte stream into messages, running status included; anything odd comes back as ('BAD', ..)"""
    def __init__(s): s.st, s.d, s.sx = 0, [], None
    def feed(s, b):
        out = []
        for c in b:
            if c >= 0xF8: out.append(("RT", c)); continue
            if s.sx is not None:
                s.sx.append(c)
                if c == 0xF7: out.append(("SX", bytes(s.sx))); s.sx = None
                elif c & 0x80: out.append(("BAD", bytes(s.sx))); s.sx = None
                continue
            if c == 0xF0: s.sx = [c]; s.st = 0; continue
            if c & 0x80:
                if s.d: out.append(("BAD", bytes([s.st] + s.d)))
                s.st, s.d = c, []; continue
            if not s.st: out.append(("BAD", bytes([c]))); continue
            s.d.append(c)
            if len(s.d) == (1 if 0xC0 <= s.st < 0xE0 else 2): out.append(("CH", bytes([s.st] + s.d))); s.d = []
        return out
def midi(b): return Midi().feed(b)
ours = lambda m: m[0] == "SX" and m[1][:3] == b"\xF0\x7D\x50"
def walk(seed, n, fd):
    rnd = random.Random(seed); L = ["run 1500", dt1((0x50, 0, 0), b"JOSH HOMME FUZZ "), "run 200"] + (["midi fd", "run 200"] if fd else []) + ["lcd", "tx"]
    for k in range(n):
        if seed % 2 and k % 3 == 0: L += ["pluck %d %d %d" % (rnd.randrange(1, 7), rnd.randrange(60, 256), rnd.choice((60, 200, 500))), "run 20"]       # odd seeds also play guitar
        r, b = rnd.randrange(3), rnd.randrange(6); L += press(r, b, rnd.choice((40, 60, 300)))
        if k % 5 == 0: note = rnd.randrange(36, 90); L += ["midi 9%x %02x 64" % (rnd.randrange(16), note), "run 30"]
        if k % 9 == 0: L += [dt1((0x51, 0, 0), (0, 1, 0x3C), 0x11), "run 250"]
        if k % 7 == 0: L += ["midi c0 %02x" % rnd.randrange(64)]
        L += ["run 250", "lcd", "tx", "run 150", "lcd", "tx"]
    return L + ["gaps", "regs", "touched f700 f7ff"]
def session(job):
    kind, seed = job; fd = kind == "mirror"; L = walk(seed, 120, fd); a, b = run(STOCK, L), run(NEW, L); say = []
    ma = [m for m in midi(b"".join(a[1])) if m[0] != "RT"]; allm = midi(b"".join(b[1])); mb = [m for m in allm if m[0] != "RT" and not (fd and ours(m))]; broken = sum(m[0] == "BAD" for m in allm)
    same = a[0][::2] == b[0][::2]; ok = same and ma == mb and not broken       # every second look = finished screens; the first can be a photo of half a line
    gap = [next(l for l in o[2] if l.startswith("GAPS")) for o in (a, b)]; far = lambda g: (int(g.split("longest ")[1].split()[0]), int(g.split("in between: ")[1].split(",")[0])); clean = far(gap[1]) <= far(gap[0])      # real screen: nothing of ours between a character and its position (0.2 did that and lost letters)
    ok = ok and clean; say = [] if clean else ["   SCREEN TIMING: stock %s, ours %s" % tuple(gap)]
    if not fd: return ok, say + ["legacy  seed %d: %d screens %s, %d MIDI messages %s" % (seed, len(a[0]), "same" if same else "DIFFERENT", len(ma), "same" if ma == mb else "DIFFERENT"), "   stock, " + a[2][-1]][:2 if seed == 0 else 1]
    scr, wrong, late, n, rdr = [" "] * 32, 0, 0, 0, Midi()             # what the ESP would show, compared with the LCD after every step
    for i, t in enumerate(b[1]):
        for m in rdr.feed(t):
            if ours(m):
                n += 1; p = m[1][3]
                for c in m[1][4:-1]:
                    if p > 31: p += 1; continue
                    scr[p] = chr(c) if 32 <= c < 127 else "#" if c < 8 else "?"; p += 1
        want = b[0][i]
        if any(x != y and y != "?" for x, y in zip(scr, want)):
            if not i or b[0][i - 1] != want or i % 2: late += 1; continue       # the LCD changed just now: it must be right at the second look, 150 ms later
            wrong += 1
            if wrong < 4: say.append("   screen %d: ESP %r LCD %r" % (i, "".join(scr), want))
    say.append("mirror  seed %d: %d screens, %d wrong, %d still drawing, %d screen messages, other MIDI %s, LCD %s, broken messages %d" % (seed, len(b[0]), wrong, late, n, "same" if ma == mb else "DIFFERENT", "same" if same else "DIFFERENT", broken))
    return ok and not wrong and n > 8, say
MIDI_ON = ["poke %04x %02x" % x for base in (0xE010, 0xE110) for x in [(base, 0), (base + 1, 1)] + [(base + 16 + 8 * i + k, v) for i in range(6) for k, v in ((1, i), (2, 1))]]      # the emulator's patch is empty: MIDI OUT on, a channel per string
def play(seed, strums, fd):
    """strums of 1 to 6 strings, 3 to 12 ms apart, with a look at the engine's levels every few ms"""
    rnd = random.Random(seed); look = ["txt", "peek c340 c345"]; L = ["run 1500"] + MIDI_ON + (["midi fd"] if fd else []) + ["run 300"] + look
    for _ in range(strums):
        for k in rnd.sample(range(1, 7), rnd.randrange(1, 7)): L += ["pluck %d %d %d 40" % (k, rnd.randrange(70, 256), rnd.choice((80, 200, 400))), *(["run 1"] + look) * rnd.randrange(3, 13)]
        L += (["run 1"] + look) * 25 + (["run 5"] + look) * rnd.randrange(4, 55)
    return L + ["run 5", *look] * 60 + ["run 9000"] + look
def strings(seed):
    """the meters against the engine's own levels, and the moment every note leaves MIDI OUT against stock"""
    a, b = (run(rom, play(seed, 30, fd))[2] for rom, fd in ((STOCK, False), (NEW, True)))
    def read(out):
        r, lv, notes, sent, looks = Midi(), [0] * 6, [], 0, []; now = 0
        for l in out:
            if l.startswith("TXT"):
                for t, c in (x.split(":") for x in l.split()[1:]):
                    now = float(t)
                    for m in r.feed([int(c, 16)]):
                        if ours(m):
                            sent += len(m[1]); q = m[1][3]
                            for v in m[1][4:-1]:
                                if q > 31: lv[q - 32] = v
                                q += 1
                        elif m[0] == "CH" and m[1][0] >> 4 == 9 and m[1][2]: notes.append((now, m[1]))
                        elif m[0] == "BAD": sys.exit("broken message " + m[1].hex())
            if l.startswith("PEEK"): looks.append((lv[:], [int(x, 16) >> 2 for x in l.split()[2:]]))
        return notes, sent, looks, now
    na, _, _, _ = read(a); nb, sent, looks, end = read(b); nc = read(run(NEW, play(seed, 30, False))[2])[0]; age, odd = [], []
    chan = lambda n, c: [(t, m) for t, m in n if m[0] & 15 == c]; pairs = lambda x, y: [(p, q) for c in range(6) for p, q in zip(chan(x, c), chan(y, c))]
    same = all([m[:2] for _, m in chan(na, c)] == [m[:2] for _, m in chan(n, c)] for n in (nb, nc) for c in range(6))              # every string plays the same notes (velocity may differ by one step: it depends on the moment)
    for k in range(80, len(looks)):                                # how many looks (1 or 5 ms) ago was the engine at what the meter shows now?
        for i in range(6):
            v = looks[k][0][i]; g = next((g for g in range(80) if min(looks[k - g][1][i], looks[k - g + (g > 0)][1][i]) - 1 <= v <= max(looks[k - g][1][i], looks[k - g + (g > 0)][1][i]) + 1), 99); age.append(g)
            if g > 79: odd.append("   string %d shows %d, engine had %s" % (i + 1, v, [looks[k - g][1][i] for g in range(24, -1, -1)]))
    zero = looks[-1] == ([0] * 6, [0] * 6); d = sorted(q[0] - p[0] for p, q in pairs(na, nb)) or [99]; e = sorted(q[0] - p[0] for p, q in pairs(na, nc)) or [99]; mean = lambda x: sum(x) / len(x); at = lambda x: x[len(x) * 95 // 100]
    ok = same and len(na) > 60 and not odd and zero and mean(d) - mean(e) < 1
    return ok, odd[:3] + ["strings seed %d: %d notes %s, meters right: %s, oldest %d looks, back to 0: %s. Notes against stock, average / 95%%: meters on %+.2f / %+.2f ms, meters off %+.2f / %+.2f ms. %d bytes/s" % (
        seed, len(na), "same" if same else "DIFFERENT", not odd, max(age), zero, mean(d), at(d), mean(e), at(e), sent * 1000 / max(end, 1))]
if __name__ == "__main__":                                         # legacy = nobody sent FD: must equal stock. mirror = with an ESP
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(int(os.environ.get("JOBS", 6))) as ex: res = list(ex.map(lambda j: strings(j[1]) if j[0] == "strings" else session(j), [(k, s) for k in (sys.argv[1:] or ("strings", "legacy", "mirror")) for s in range(6 if k == "strings" else 12)]))
    for ok, say in res: print("\n".join(say) + ("" if ok else "   <-- FAILED"))
    bad = sum(not ok for ok, _ in res); print("ALL GOOD" if not bad else "%d FAILED" % bad); sys.exit(bool(bad))
