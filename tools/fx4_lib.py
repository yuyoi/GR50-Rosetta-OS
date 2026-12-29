"""Shared by build_fx4 / check_fx4 / demo_fx4: a fast emulator of the effects chip (fx4_emu.c, bit for bit boss_reverb.py) and the test sounds.
   python -I tools/fx4_lib.py      proves the fast one against the slow one, then repeats the known v3 levels of fx_levels.py"""
import sys, os, ctypes as ct, subprocess, tempfile, hashlib, numpy as np
sys.dont_write_bytecode = True; H = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(H, '..'); sys.path[:0] = [H, os.environ.get('PROE_RE', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'Rosetta-E-Style-studio-and-Pro-E-mods', 're'))]
FS = 32000; WET, DRY = 10 ** (5.2 / 20), 10 ** (12 / 20)                # measured on her: digital full scale at the effect output / clean output, on the sound card scale (check_fx.py)
V3 = os.path.join(R, 'build_rom', 'IC17_GR50_fx_v3_for_W27C512.bin'); V4 = os.path.join(R, 'build_rom', 'fx_v4_candidate', 'IC17_GR50_fx_v4_for_W27C512.bin')
CLANG = 'C:/Program Files/LLVM/bin/clang.exe'
def _dll():
    src = open(os.path.join(H, 'fx4_emu.c'), 'rb').read(); d = os.path.join(tempfile.gettempdir(), 'gr50_fx4'); os.makedirs(d, exist_ok=True); f = os.path.join(d, 'emu_%s.dll' % hashlib.md5(src).hexdigest()[:8])
    if not os.path.exists(f):
        t = f + '.%d.tmp.dll' % os.getpid(); subprocess.run([CLANG, '-O3', '-march=native', '-shared', '-o', t, os.path.join(H, 'fx4_emu.c')], check=True, stdin=subprocess.DEVNULL, capture_output=True)
        try: os.replace(t, f)
        except OSError: pass
    return ct.CDLL(f)
_d = None; P32 = np.ctypeslib.ndpointer(np.int32, flags='C'); P8 = np.ctypeslib.ndpointer(np.uint8, flags='C')
def raw(rom, base, saw, x, guard=0, ram=None, peak=None):
    """x: int32 (n, 2) = the chip's L, R in; base/saw per frame. Returns int32 (n, 2) L, R."""
    global _d
    if _d is None: _d = _dll(); _d.run.argtypes = [P8, P32, P8, P32, P32, ct.c_int32, P32, P32, ct.c_int32, ct.c_void_p]; _d.run.restype = None
    n = len(x); o = np.zeros((n, 2), np.int32); ram = np.zeros(16384, np.int32) if ram is None else ram; st = np.zeros(4, np.int32); rom = np.frombuffer(bytes(rom), np.uint8)
    _d.run(rom, np.ascontiguousarray(np.broadcast_to(np.asarray(base, np.int32), n)), np.ascontiguousarray(np.broadcast_to(np.asarray(saw, np.uint8), n)), np.ascontiguousarray(x, np.int32), o, n, ram, st, guard, None if peak is None else peak.ctypes.data); return o
def place(typ, time, level): return typ << 12 | (level & 7) << 9 | (time & 4) << 6, 1 << (time & 3)          # typ 0-7
def run(rom, typ, time, level, x, guard=0, ram=None, peak=None, pre=0):
    """x = (n, 2) floats left/right on the sound card scale (1.0 = 0 dB), out the same way: her jacks are swapped against the emulator's names (check_fx.py). pre = samples of silence first (the followers need up to 1 s after a patch change)"""
    b, s = place(typ, time, level); x = np.r_[np.zeros((pre, 2)), x] if pre else x; q = np.clip(np.round(np.asarray(x) / DRY * 32768), -32768, 32767).astype(np.int32)[:, ::-1]; return raw(rom, b, s, q, guard, ram, peak)[pre:, ::-1] / 32768 * WET
db = lambda v: 20 * np.log10(np.abs(v) + 1e-9); rms = lambda z: float(np.sqrt((np.asarray(z, float) ** 2).mean()))
def rom3(): return open(V3, 'rb').read()[:32768]
if __name__ == '__main__':
    import boss_reverb as BR; rng = np.random.default_rng(1); rom = rom3(); bad = 0; n = 1500
    for t in range(48):                                                  # shipped programs + pure random step bytes, loud noise in, garbage in the delay RAM
        junk = t >= 32; rr = rng.integers(0, 256, 32768, dtype=np.uint8).tobytes() if junk else rom; typ, tm, lv = (t % 8, int(rng.integers(8)), int(rng.integers(8))); x = (rng.normal(0, 9000, (n, 2))).clip(-32768, 32767).astype(np.int32); m = rng.integers(-32768, 32768, 16384).astype(np.int32)
        c = BR.Chip(rr); c.set_params(typ, tm, lv); c.ram = [int(v) for v in m]; a = np.array([c.frame(int(l), int(r)) for l, r in x]); b = raw(rr, *place(typ, tm, lv), x, ram=m.copy()); bad += not np.array_equal(a, b)
    print('fast against slow emulator: 48 programs (16 of them random bytes), %d different' % bad); assert not bad
    import fx_levels as L; x = L.chord(); print('v3 levels against the clean chord (FINDINGS: Filter +1..-5 | Hall +1..+2 | Delay -1..+1 | Lo-Fi +1 | Drive +7 | Flanger +3..-3 | Juno+rev +1 | Juno 0)')
    for m in range(8): print('  %-16s' % L.NAMES[m], '  '.join('t%d l%d %+.0f' % (t, l, L.rms(run(rom, m, t, l, x)) - L.rms(x)) for t in (2, 5) for l in ((0, 3, 4, 7) if m == 3 else (0, 4, 7))))
