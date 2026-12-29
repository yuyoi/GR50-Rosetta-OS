"""PC version of the GR-50's sound chip, to try patches without the unit.
One voice = wave (from the chips, or the LA32's own saw / square with its filter) x volume curve, pitch curve, ring modulator per pair. Formulas from memory of how Munt describes the LA32 (MT-32 family), so: a good guess, checked against recordings of a real GR-50, not a copy of the chip.
A tone = 14 bytes + 4 x 58, a patch = 188 bytes, exactly as they go over SysEx, so what is heard here is what gets sent."""
import os, sys, wave; H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); import numpy as np, make_waves as mw
SR = 32000; R = os.path.join(H, '..'); B = lambda *p: os.path.join(R, *p)
MIX = (0, 1, 0, 1, 1, 0, 1, 3, 3, 2, 2, 2, 2); PCM = (0, 0, 2, 2, 1, 3, 3, 0, 3, 0, 2, 1, 3)      # per structure: 0 both, 1 first + ring, 2 ring only, 3 left / right     which of the two is a chip wave (2 = first, 1 = second)
def decode(f):
    d = np.fromfile(f, np.uint8).astype(np.int64); s, c = d[0::2], d[1::2]; v = np.zeros(len(s), np.int64)
    for u, o in enumerate(mw.ORD): v |= ((s >> (7 - o) if o < 8 else c >> (15 - o)) & 1) << (15 - u)
    return np.where(v & 32767, np.where(v & 32768, -1., 1.) * 2. ** (-(32787 - (v & 32767)) * 2 / 4096), 0)
A3, ROLAND, SET1 = ('build_rom', 'A_guitar_drums_set3.bin'), ('dumps', 'IC25_wave_R15179878_from_GR50.bin'), ('build_rom', 'A_guitar_set1.bin')
class Chips:                                                  # which chips are in the two sockets + the OS wave list that goes with them
    def __init__(s, a=A3, b=ROLAND, tab=None):
        s.rom = np.r_[a if isinstance(a, np.ndarray) else decode(B(*a)), decode(B(*b))]; s.tab = tab or mw.table(); s.no = {t[1]: t[0] for t in reversed(s.tab)}
    def wave(s, i): _, _, p, l, lo, hi = s.tab[i]; return s.rom[p * 2048:(p + mw.size(l)) * 2048], bool(l & 128), 60 + (20480 - (hi << 8 | lo)) * 12 / 4096
LV = np.array([min(255, int((2 - np.log10(i + 1)) * 128 + 1)) for i in range(101)]); LT = [0] + [int(np.ceil(64 + 8 * np.log2(i))) for i in range(1, 256)]
KF = (-1, -.5, -.25, 0, .125, .25, .375, .5, .625, .75, .875, 1, 1.25, 1.5, 2, 1.0005, 1.005); K21 = (-21, -10, -5, 0, 2, 5, 8, 10, 13, 16, 18, 21, 26, 32, 42, 21, 21)
BA = (255, 187, 137, 100, 74, 54, 40, 29, 21, 15, 10, 5, 0); BC = (85, 42, 21, 16, 10, 5, 2, 0, -2, -5, -10, -16, -21, -74, -85); RD = (31, 16, 12, 8, 5, 3, 2, 1)
rate = lambda inc: 2. ** (((inc & 127) + 24) / 8) / 262144   # units per sample
def bias(point, key): return max(0, point + 33 - key) if not point & 64 else max(0, key - (point - 31))
def ramps(segs, start, n):                                    # segs = [(target, units per sample)], None = stay
    y = np.empty(n); at, v = 0, float(start)
    for t, r in segs:
        if at >= n: break
        m = n - at if r is None else max(1, int(np.ceil(abs(t - v) / r))); k = np.arange(1, m + 1)[:n - at]; y[at:at + len(k)] = t if r is None else v + np.sign(t - v) * np.minimum(k * r, abs(t - v)); at += len(k); v = t
    if at < n: y[at:] = v
    return y
def env(base, lv, tm, t0sub, key, kf, hold, n, rel, dead=True):   # 4 points + release, the CPU's way: time = 8.19 s x 2^((T - 88) / 8), whatever the distance.  dead = the volume curve
    # Volume curve as measured on a real GR-50 2026-12-29: a slow attack starts AT the base level (37.6 dB under full), not at silence; two points with the same level still take their full time; level 0 from here on = down to silence and the voice is off
    ks = (int(key) - 60) >> (5 - kf) if kf else 0; tg = [base + x for x in lv]; segs = []; v = base + lv[0] if tm[0] == 0 else base if dead else 0; start = v; z = next((i for i in range(4) if not any(lv[i:])), 4) if dead else 4
    for i in range(4):
        if i == 0 and tm[0] == 0: continue
        T = tm[i] - (t0sub if i == 0 else ks); T = max(T, 1) if i == 0 and tm[0] else T
        if i >= z: tg[i] = 0
        elif dead and T > 0 and tg[i] == v: tg[i] -= 1
        d = tg[i] - v; segs.append((tg[i], rate(max(1, LT[min(255, abs(int(d)) or 1)] - T)) if T > 0 else rate(127))); v = tg[i]
        if i >= z: break
    y = ramps(segs + [(v, None)], start, n)
    if hold < n: a = y[hold - 1] if hold else start; y[hold:] = ramps([(0, rate(128 - rel) if rel else rate(1)), (0, None)], a, n - hold)
    return y
EXP9 = np.floor(8191.5 - 2 ** (13 - np.arange(1, 513) / 512.)).astype(np.int64)
def speed(p):                                                 # pitch word (4096 = an octave, 20480 = as stored) -> how fast the chip reads a wave, x 512. ALWAYS an even whole number: about 7 cents per step at normal speed, 14 an octave lower. 104 of 104 points right on the real unit, 2026-12-29
    p = np.clip(np.asarray(p, dtype=np.int64), 0, 32767); fr = ~p & 4095; i = fr >> 3; e2 = 8191 - EXP9[i]; e1 = np.where(i == 0, 8191, 8191 - EXP9[np.maximum(i - 1, 0)]); return ((e2 + (((e1 - e2) * (~fr & 7)) >> 3)) << (p >> 12) >> 8) & ~1
def word(q, key, w): return w + int(((key - 60) * KF[min(q[2], 16)] + q[0] - 36) * 4096 / 12) + int((q[1] - 50) * 4096 / 1200)
SLIDE = (.0065, .00523)                                       # the slide starts this late (s), and a time T lasts this x 2^(T / 8)
def partial(C, q, key, vel, hold, n, pcm, bend=None, slave=False):
    q = list(q); k = int(round(key)); t = np.arange(n); f = q[2]
    pit = np.full(n, (key - 60) * KF[min(f, 16)] + (q[0] - 36) + (q[1] - 50) / 100.)
    if bend is not None: pit = pit + np.r_[bend, np.full(max(0, n - len(bend)), bend[-1])][:n]
    if q[8]:                                                  # pitch curve: scale fits the real unit (depth 6, level -32 = 2 half tones), times as measured on it
        s = lambda l: (l - 50) * 21845 / 2 ** (16 - q[8]) / 4096 * 12 * (1 if not q[9] else 1 + q[9] * (vel - 64) / 128); d = lambda T: SLIDE[1] * 2 ** (T / 8) * SR      # measured on a real GR-50 2026-12-29
        P = [(0, s(q[15])), (SLIDE[0] * SR, s(q[15]))]; [P.append((P[-1][0] + max(1, d(q[11 + i]) if q[11 + i] else 1), s(q[16 + i]))) for i in range(3)]; pit += np.interp(t, *zip(*P))
        if hold < n: pit[hold:] = np.interp(t[hold:], [hold, hold + max(1, d(q[14]))], [pit[hold], pit[hold] - s(q[18]) + s(q[19])])
    if q[21]:                                                 # vibrato, runs from the start here (the real one waits for the pitch curve)
        T = 4 * .005 * 2 ** ((101 - q[20]) / 8); pit += q[21] * 2 / 4096 * 12 * (2 / np.pi) * np.arcsin(np.sin(2 * np.pi * t / SR / T))
    amp = 155 - LV[q[41]] - (bias(q[43], k) * BA[q[44]] >> 5) - (bias(q[45], k) * BA[q[46]] >> 5) - abs(q[42] - 50) + ((q[42] - 50) * (vel - 64) * 4 >> 8) - (0 if pcm else q[24] >> 1)
    if amp <= 0: return np.zeros(n)
    a = env(amp, q[54:58], q[49:53], (vel - 64) >> (6 - q[48]) if q[48] else 0, k, q[47], hold, n, q[53]); vol = np.where(a > 0, 2 ** ((a - 256) / 16), 0)
    if pcm:
        w, loop, root = C.wave((128 if q[4] & 2 else 0) + q[5]); wd = int(round(20480 - (root - 60) * 4096 / 12)); st = np.minimum((np.full(n, speed(word(q, key, wd))) if bend is None and not q[8] and not q[21] else speed(np.floor(wd + pit * 4096 / 12 + .5))) / 512., 4); pos = np.r_[0, np.cumsum(st)[:-1]]; L = len(w); i = pos.astype(np.int64); fr = pos - i
        if loop: return (w[i % L] * (1 - fr) + w[(i + 1) % L] * fr) * vol
        o = i < L - 1; i = np.minimum(i, L - 2); return np.where(o, w[i] * (1 - fr) + w[i + 1] * fr, 0) * vol
    base = (K21[q[25]] - K21[min(f, 16)]) * (k - 60); bp = q[26]; b = bias(bp, k); base += (-b if b else 0) * BC[q[27]] + (q[23] << 4) - 800
    bpit = (33037 if q[4] & 1 else 37133) + ((key - 60) * KF[min(f, 16)] + q[0] - 36) * 4096 / 12
    base = base - max(0, (int(bpit) >> 4) + base - 3584) if base >= 0 else max(base, -2048); base = min(255, (int(base) + 2056) >> 4)
    lm = max(0, (vel * q[29] >> 6) + 109 - q[29] + ((k - 60) >> (4 - q[30]) if q[30] else 0)); lm = min(255, lm * q[28] >> 6)
    cv = np.minimum(240, base + env(0, [lm * x >> 8 for x in q[37:41]], q[32:36], 0, k, q[31], hold, n, q[36], False))
    fq = 261.64 * 2 ** (pit / 12) / (2 if q[4] & 1 else 1); wl = SR / fq; ph = np.r_[0, np.cumsum(1 / wl)[:-1]] % 1 * wl; cl = .5 * wl * np.where(cv > 128, 2. ** ((cv - 128) / -16), 1); pwv = q[6] + (q[7] - 7) * (vel - 64) / 32; pw = min(255, max(0, pwv) * 255 / 100); hl = np.maximum(0, wl * (2 ** ((64 - pw) / 64) if pw > 128 else .5) - cl)
    r = (ph + .5 * cl) % wl; x = np.select([r < cl, r < cl + hl, r < 2 * cl + hl], [-np.cos(np.pi * r / cl), 1., np.cos(np.pi * (r - cl - hl) / cl)], -1.)
    res = q[24]; ra = 2 ** (1 - (32 - (res + 1)) / 4) * np.where(cv < 144, np.sin(np.pi * np.clip(cv - 128, 0, 16) / 32), 1); neg = ph >= cl + hl; rp = np.where(neg, ph - cl - hl, ph); rs = np.where(neg, -1, 1) * np.sin(np.pi * rp / cl); fd = 2 ** (-.125 * RD[min(7, res >> 2)] * rp / cl)
    r2 = np.where(ph >= wl - .5 * cl, ph - wl, np.where(ph >= hl + .5 * cl, ph - cl - hl, ph)); sy = np.sin(np.pi * r2 / cl); fd *= np.where(r2 < .5 * cl, np.where(r2 < 0, sy * sy, sy), 1)
    x = np.where(cv < 128, x * 2 ** (-.125 * np.maximum(0, 128 - cv)), x + rs * ra * fd)
    if q[4] & 1: x = x * np.cos(2 * np.pi * ph / wl)         # saw = square x cosine, that doubles the pitch, so the OS plays it an octave lower (heard on the real unit 2026-12-29)
    return x * vol
def tone(C, t, key, vel, hold, n, bend=None):                 # -> (left, right share is done by the patch) mono sum of the tone; stereo structures give two columns
    out = np.zeros((n, 2))
    for p in (0, 1):
        s = t[10 + p]; m = t[12] >> (2 * p) & 3; q = [t[14 + 58 * (2 * p + j):14 + 58 * (2 * p + j + 1)] for j in (0, 1)]
        if not m: continue
        if not t[13] or 1: pass
        x = [partial(C, q[j], key, vel, hold, n, bool(PCM[s] & (2 >> j)), bend) if m >> j & 1 else np.zeros(n) for j in (0, 1)]; M = MIX[s]
        if M in (1, 2) and m == 3: dl = 5. if PCM[s] & 1 else 6.5 if q[1][4] & 1 else 8.; x[1] = np.interp(np.arange(n) - dl, np.arange(n), x[1], left=0)      # ring modulator: the second voice comes 5 samples late (stored wave), 8 (square), 6.5 (saw). Measured on the real unit 2026-12-29: 36 to 57 dB right, 11 to 28 without
        if M == 0: out += (x[0] + x[1])[:, None]
        elif M == 1: out += (x[0] + (x[0] * x[1] if m == 3 else 0))[:, None]
        elif M == 2: out += (x[0] * x[1] if m == 3 else x[0] + x[1])[:, None]
        else: out += np.c_[x[0], x[1]] * 1.41
    return out
def patch(C, P, tones, ev, secs):                             # P = 188 bytes, tones = {(group, number): 246 bytes}, ev = [(start s, string 1-6, key, velocity, seconds, bend curve or None)]
    n = int(secs * SR); wet = np.zeros((n, 2)); dry = np.zeros((n, 2))
    for at, st, key, vel, ln, bend in ev:
        b = P[20 + 20 * (st - 1):40 + 20 * (st - 1)]; i = int(at * SR); m = n - i; mode = b[0]; v = [vel, vel]; g = [1., 1.]
        if mode == 0: g[1] = 0
        elif mode == 1: g[0] = 0
        elif mode == 3: g = [float(vel < 80), float(vel >= 80)]
        elif mode == 4: x = min(1, max(0, (vel - 40) / 80)); g = [1 - x, x]
        elif mode == 5: g[1] = min(1, max(0, (vel - 40) / 80))
        for j in (0, 1):
            q = b[2 + 9 * j:11 + 9 * j]
            if not g[j] or (q[0], q[1]) not in tones: continue
            hold = int(ln * SR); m2 = min(m, hold + int(2.5 * SR)); y = tone(C, tones[q[0], q[1]], key + q[4] - 24 + (q[5] - 50) / 100, v[j], hold, m2, bend); pan = q[3] / 14 if q[3] <= 14 else .5
            y = y * g[j] * 10 ** (-LV[min(100, q[2])] * .376 / 20) * np.array([np.cos(pan * np.pi / 2), np.sin(pan * np.pi / 2)]) * 1.41; (wet if q[8] & 1 else dry)[i:i + m2] += y
    return wet, dry
def save(name, x, peak=.9):
    x = np.asarray(x, float); x = x / max(1e-9, abs(x).max()) * peak; x = x if x.ndim == 2 else np.c_[x, x]; os.makedirs(os.path.dirname(name), exist_ok=True)
    with wave.open(name, 'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(x, -1, 1) * 32767).round().astype('<i2').tobytes())
def bands(y, k0, n=30):                                       # level of the harmonics, dB under the strongest
    f = 440 * 2 ** ((k0 - 69) / 12); w = np.hanning(len(y)); t = np.arange(len(y)) / SR; a = [max(abs(np.dot(y * w, np.exp(-2j * np.pi * f * h * 2 ** (c / 1200) * t))) for c in (-6, 0, 6)) for h in range(1, n + 1) if f * h < 11000]; a = np.array(a); return 20 * np.log10(a / a.max() + 1e-6)
