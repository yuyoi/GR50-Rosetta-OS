"""One emulated GR-50 (the real OS in the CPU emulator, tools/emu/gr50emu_t.cpp) that runs in steps, with your patches in its memory (patches/gr50_rosetta.syx = your own bank). PC only: nothing here can reach the real unit.
The first start loads the bank over MIDI (about 20 s of GR-50 time) and keeps the battery memory in the temp folder; after that a start takes a second."""
import ctypes as C, os, subprocess, sys, tempfile, shutil, itertools, hashlib
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", "..")); TMP = os.path.join(tempfile.gettempdir(), "gr50_sim"); CLANG = r"C:\Program Files\LLVM\bin\clang++.exe"
ROMS = {"0.6": os.path.join(ROOT, "build_rom", "gr50_rosetta_merged.bin"), "0.7": os.path.join(ROOT, "build_rom", "os_0.7", "gr50_rosetta_merged.bin"), "0.8": os.path.join(ROOT, "build_rom", "os_0.8_candidate", "gr50_rosetta_merged.bin"), "stock": os.path.join(ROOT, "dumps", "os_v1.10", "merged_v1.10.bin")}
num = lambda *a: a[0] << 14 | a[1] << 7 | a[2]
tri = lambda n: bytes((n >> 14 & 127, n >> 7 & 127, n & 127))
def frame(cmd, body): return bytes((0xF0, 0x41, 0x10, 0x16, cmd)) + body + bytes((-sum(body) & 127, 0xF7))
def dt1(at, d): return frame(0x12, tri(at) + bytes(d))
def split(b): return [b"\xf0" + x.split(b"\xf7")[0] + b"\xf7" for x in b.split(b"\xf0")[1:]]
def places(f): return [(num(*m[5:8]), m[8:-2]) for m in split(open(f, "rb").read()) if m[4] == 0x12]
def own_bank():
    """{address: data} as the unit holds it, as far as the files tell: Rosetta bank + our six guitars + I-87 + I-88 + string sensitivities. Tones i-56..58 are STAND-INS with the right names (their data is not in a file)"""
    P = dict(places(os.path.join(ROOT, "patches", "gr50_rosetta.syx"))); six = places(os.path.join(ROOT, "patches", "our_six_guitars.syx")); pat = num(0x51, 0, 0); ton = num(8, 0, 0); T = dict(six)
    for a, d in six:
        if a >= pat: P[a] = d
    for a in [a for a in P if ton <= a < ton + 64 * 256]:
        for o, c in ((0, 128), (128, 118)):
            if a + o in T: P[a] = P[a][:o] + T[a + o] + P[a][o + c:]
    for s, n in ((55, b"R Des Low "), (56, b"R Des High"), (57, b"R Desert  ")): P[ton + 256 * s] = n + P[ton + 256 * 58][10:]
    o = P[pat + 188 * 62]; b = bytes((0, 0, 3, 57, 100, 7, 24, 50, 0, 0, 1, 2, 63, 100, 7, 24, 50, 0, 0, 0)); P[pat + 188 * 62] = b"RS Desert Drive " + bytes((3, 4, 7, 2)) + b * 6 + o[140:]
    s = bytes((2, 0, 3, 55, 100, 7, 12, 50, 0, 0, 1, 3, 56, 100, 7, 36, 50, 0, 0, 1)); P[pat + 188 * 63] = b"RS Desert Octave" + bytes((3, 4, 7, 2)) + s * 6 + o[140:]
    y = num(0x52, 0, 0); P[y] = P[y][:0x0D] + bytes((7, 4, 3, 3, 7, 7)) + P[y][0x13:]; return P
_n = itertools.count()
def compiled(src, out, opts=()):
    os.makedirs(TMP, exist_ok=True); o = os.path.join(TMP, out); deps = [src, os.path.join(ROOT, "tools", "emu", "gr50emu_t.cpp")]
    if not os.path.exists(o) or any(os.path.getmtime(o) < os.path.getmtime(d) for d in deps):
        t = o[:-4] + "_%d.dll" % os.getpid(); r = subprocess.run([CLANG, "-std=c++17", "-O2", "-w", "-D_CRT_SECURE_NO_WARNINGS", "-shared", src, "-o", t, *opts], capture_output=True, text=True)
        if r.returncode: raise SystemExit(r.stderr[:4000])
        try: os.replace(t, o)
        except PermissionError: assert os.path.exists(o)               # another process was first and is using it
    return o
def own(dll):                                                          # every emulator needs its own copy of the DLL (its memory is static)
    m = "%s_%d_%d.dll" % (dll[:-4], os.getpid(), next(_n)); shutil.copy(dll, m); return C.CDLL(m)
def tidy():
    for f in os.listdir(TMP) if os.path.isdir(TMP) else ():
        if f.count("_") >= 2 and f.endswith((".dll", ".lib", ".exp")):
            try: os.unlink(os.path.join(TMP, f))
            except OSError: pass                                       # still in use
class Unit:
    MEM = 0x4000 + 0x10000
    def __init__(s, rom="0.6", mem=None):
        d = s.d = own(compiled(os.path.join(HERE, "emu_dll.cpp"), "emu.dll")); d.e_ms.restype = C.c_double; d.e_state.restype = C.c_char_p; d.e_string.argtypes = [C.c_int, C.c_void_p, C.c_int, C.c_double, C.c_double]; d.e_pluck.argtypes = [C.c_int, C.c_double, C.c_double, C.c_int]; d.e_tx1.argtypes = [C.POINTER(C.c_double)]
        s.rom = open(ROMS.get(rom, rom), "rb").read(); assert len(s.rom) == 0x20000; s.log = bytearray()
        if mem is None: mem = s.saved(rom)
        d.e_boot(s.rom, mem); s.run(1500) if mem else None
    def saved(s, rom):
        bank = own_bank(); k = hashlib.md5(s.rom + repr(sorted(bank.items())).encode()).hexdigest()[:10]; f = os.path.join(TMP, "mem_%s.bin" % k)
        if not os.path.exists(f):
            u = Unit(rom, b""); u.init(); u.load(bank); t = f + ".%d" % os.getpid()
            with open(t, "wb") as h: h.write(u.mem())
            try: os.replace(t, f)
            except OSError: os.unlink(t)                               # another test made it at the same moment
        with open(f, "rb") as h: return h.read()
    def init(s):                                                       # Roland's own Initialize: EXT + WRITE + VALUE up while it starts
        for r, b in ((0, 0), (0, 2), (1, 4)): s.d.e_key(r, b, 1)
        s.run(900)
        for r, b in ((0, 0), (0, 2), (1, 4)): s.d.e_key(r, b, 0)
        s.run(2500)
    def load(s, bank, gap=60):
        for a, d in bank.items(): s.midi(dt1(a, d)); s.run((len(d) + 10) * .32 + gap)
        s.run(300)
    def run(s, ms):
        if s.d.e_run(int(ms * 1000)): raise SystemExit("emulator stopped: " + s.d.e_state().decode())
    def midi(s, b): b = bytes(b); s.d.e_midi(b, len(b))
    def tx(s):
        o = b""; b = C.create_string_buffer(65536)
        while n := s.d.e_tx(b, 65536): o += b.raw[:n]
        s.log += o; return o
    def txt(s):
        """[(ms, byte)] that have left MIDI OUT"""
        t = C.c_double(); o = []
        while (c := s.d.e_tx1(C.byref(t))) >= 0: o.append((t.value, c))
        return o
    def lcd(s): b = C.create_string_buffer(32); s.d.e_lcd(b); t = b.raw.decode("latin1"); return t[:16], t[16:]
    def mem(s): b = C.create_string_buffer(s.MEM); s.d.e_mem(b); return b.raw
    def peek(s, a, n=1): return bytes(s.d.e_peek(a + i) for i in range(n))
    KEYS = dict(EXT=(0, 0), COM=(0, 1), WRITE=(0, 2), PGDN=(0, 3), PGUP=(0, 4), ENTER=(0, 5), PLAY=(1, 0), STRUP=(1, 1), AUP=(1, 2), BUP=(1, 3), VUP=(1, 4), INT=(1, 5), CHAIN=(2, 0), STRDN=(2, 1), ADN=(2, 2), BDN=(2, 3), VDN=(2, 4), SYSTEM=(2, 5))
    def key(s, *names, ms=60, after=250):
        for n in names: s.d.e_key(*s.KEYS[n], 1); s.run(ms); s.d.e_key(*s.KEYS[n], 0); s.run(after)
        return s.lcd()
    def ask(s, at, n, wait=None):                                      # what does it hold there? (its own answer to RQ1)
        s.tx(); s.midi(frame(0x11, tri(at) + tri(n))); s.run(wait or n * .32 + 450); g = {}
        for m in split(s.tx()):
            if m[1:5] == b"\x41\x10\x16\x12": g.update({num(*m[5:8]) + i: v for i, v in enumerate(m[8:-2])})
        return bytes(g[at + i] for i in range(n)) if all(at + i in g for i in range(n)) else None
    def string(s, k, x, gain=.5, rate=48000):
        import numpy as np; x = np.ascontiguousarray(x, dtype=np.float32); s.d.e_string(k, x.ctypes.data, len(x), gain, rate)
