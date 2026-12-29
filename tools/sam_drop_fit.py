"""Any sample -> one SAM tone for the GR-50: 4 voices, only waves + noises of the SAM chip, its slide and its volume curves inside the tone. Used by tools/sam_drop.py (the page).
   python tools/sam_drop_fit.py FILE [FILE ...]      only the numbers + sounds/sam/drop/NAME.wav (the sample, then SAM)"""
import os, sys, subprocess; H0 = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H0)
_a = sys.argv; sys.argv = _a[:1]; import numpy as np, patch_lab as PL, sam_core as SC; sys.argv = _a
SR = 32000; HOP = 160; CHIP = SC.chip(); C = PL.Chips(a=np.zeros(128 * 2048), b=(CHIP,)); SL = SC.SLOTS; DROP = os.path.join(SC.mw.R, 'sounds', 'sam', 'drop'); MAXS = 4.; UNIT = lambda d: 21845 / 2 ** (16 - d) / 4096 * 12
def load(f):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-i', f, '-t', '30', '-vn', '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True)
    x = np.frombuffer(r.stdout, np.float32).astype(float)
    if len(x) < 320 or abs(x).max() < 1e-4: raise ValueError('there is no sound in that file')
    return (x - x.mean()) / abs(x).max()
def loud(x): n = len(x) // HOP; e = np.sqrt((x[:n * HOP].reshape(n, HOP) ** 2).mean(1)); return np.convolve(np.pad(e, 1, 'edge'), np.ones(3) / 3, 'valid')
def clean(x):                                                 # wind, hum, hiss: what is still there in the quietest moments is taken out everywhere. Only if those moments have no note in them (the tail of a piano stays)
    N = 1024; h = 256; w = np.hanning(N + 1)[:-1]; y = np.r_[np.zeros(N), x, np.zeros(N + h)]; k = (len(y) - N) // h; X = np.fft.rfft(y[np.arange(k)[:, None] * h + np.arange(N)[None]] * w, axis=1); m = abs(X); hp = np.fft.rfftfreq(N, 1 / SR) > 45; e = np.sqrt((m[:, hp] ** 2).sum(1)); ins = np.arange(k)[(np.arange(k) * h > N) & (np.arange(k) * h < N + len(x) - N)]
    if len(ins) < 40: return x, False
    q = ins[np.argsort(e[ins])[:max(8, len(ins) // 8)]]; lv = np.median(e[q]) / e.max()
    if not .003 < lv < .6: return x, False
    pr = np.median(m[q], 0); bump = pr[2:300] / np.convolve(np.pad(pr, 20, 'edge'), np.ones(41) / 41, 'valid')[2:300]
    if np.sort(bump)[-6:].mean() > 5: return x, False         # sharp lines = a note is still ringing there
    fl = 1.6 * np.convolve(np.pad(pr, 2, 'edge'), np.ones(5) / 5, 'valid'); g = np.clip(1 - fl[None] / np.maximum(m, 1e-9), .02, 1); g = np.apply_along_axis(lambda v: np.convolve(v, np.ones(3) / 3, 'same'), 0, g); Y = np.fft.irfft(X * g * hp, N) * w; o = np.zeros(len(y)); [o.__setitem__(slice(i * h, i * h + N), o[i * h:i * h + N] + Y[i]) for i in range(k)]; o = o[N:N + len(x)] / 1.5; return o / abs(o).max(), True
def events(x):                                                # the separate sounds in it, in samples
    e = loud(x); on = e > max(e.max() * .08, min(np.percentile(e, 10) * 2.5, e.max() * .35)); o = []; k = 0
    while k < len(e):
        if on[k]:
            j = k
            while j < len(e) and on[j:j + 9].any(): j += 1
            if j - k > 7: o.append((max(0, k - 1) * HOP, min(j + 1, k + int(MAXS * SR / HOP)) * HOP))
            k = j
        k += 1
    return o or [(0, min(len(x), int(MAXS * SR)))]
def pitch(x):                                                 # every 5 ms: Hz, how sure (0-1): YIN + best path
    W = 1024; Lx = 900; n = max(1, len(x) // HOP); y = np.r_[np.zeros(W // 2), x, np.zeros(W + Lx)]; lags = np.arange(14, Lx); fr = y[np.arange(n)[:, None] * HOP + np.arange(W + Lx)[None]]; N = 4096; a = np.fft.rfft(fr[:, :W], N); b = np.fft.rfft(fr, N); r = np.fft.irfft(np.conj(a) * b, N)[:, :Lx]; cs = np.c_[np.zeros(n), np.cumsum(fr ** 2, 1)]; en = cs[:, W:W + Lx] - cs[:, :Lx]; d = cs[:, W:W + 1] + en - 2 * r; d[:, 0] = 0; cm = np.cumsum(d[:, 1:], 1) / np.arange(1, Lx); q = np.c_[np.ones(n), d[:, 1:] / np.maximum(cm, 1e-9)]; q = np.minimum(q, 2)
    m = q[:, 1:-1]; low = (m < q[:, :-2]) & (m <= q[:, 2:]); cand = []; cost = []
    for i in range(n):
        j = np.where(low[i])[0] + 1; j = j[j >= 14]; j = j[np.argsort(q[i, j] + .0002 * j)[:6]] if len(j) else np.array([100]); j = np.r_[j, np.full(6 - len(j), j[0])]; a_, b_, c_ = q[i, j - 1], q[i, j], q[i, np.minimum(j + 1, Lx - 1)]; off = np.where(a_ - 2 * b_ + c_ > 1e-9, .5 * (a_ - c_) / np.maximum(a_ - 2 * b_ + c_, 1e-9), 0); cand.append(SR / (j + np.clip(off, -.5, .5))); cost.append(b_ + .0002 * j)
    cand, cost = np.array(cand), np.array(cost); T = cost[0]; back = []; lw = np.sqrt((fr[:, :W] ** 2).mean(1)); lw = lw / lw.max()
    for i in range(1, n): D = T[None] + .5 * np.minimum(abs(np.log2(cand[i][:, None] / cand[i - 1][None])), 1.2); k = D.argmin(1); back.append(k); T = D[np.arange(6), k] + cost[i] * (.2 + lw[i])
    p = [int(T.argmin())]; [p.append(int(k[p[-1]])) for k in reversed(back)]; p = p[::-1]; i = np.arange(n); return cand[i, p], np.clip(1 - (cost[i, p] - .0002 * SR / cand[i, p]), 0, 1), lw
def pcurve(p, n): xs = PL.SLIDE[0] * SR + np.r_[0, np.cumsum([PL.SLIDE[1] * 2 ** (T / 8) * SR if T else 1 for T in p[5:8]])]; return np.interp(np.arange(n), xs, [(l - 50) * UNIT(p[0]) for l in p[1:5]])
def fitslide(b, w):                                           # half tones every 5 ms -> depth, 4 levels, 3 times (bytes)
    n = len(b); g = max(1, n // 45); i = np.arange(0, n, g); bb, ww = b[i], w[i]; m = len(i); best = None; T_ = lambda d: 8 * np.log2(max(1.01, d * g))
    for x1 in range(1, m - 3, 2):
        for x2 in range(x1 + 1, m - 2, 2):
            for x3 in (*range(x2 + 2, m, 5), m - 1):
                A = np.array([np.interp(np.arange(m), [0, x1, x2, x3], e) for e in np.eye(4)]).T; l = np.linalg.solve((A * ww[:, None]).T @ A + np.eye(4) * 1e-6, A.T @ (ww * bb)); e = (ww * (A @ l - bb) ** 2).sum()
                if best is None or e < best[0]: best = (e, l, (x1, x2 - x1, x3 - x2))
    l = np.clip(best[1], b.min(), b.max()); d = next((d for d in range(4, 11) if abs(l).max() <= 49 * UNIT(d)), 10); p = [d] + [int(np.clip(round(50 + v / UNIT(d)), 0, 100)) for v in l] + [int(np.clip(round(T_(v)), 1, 100)) for v in best[2]]; t = np.arange(n) * HOP; er = lambda p: (w * (pcurve(p, n * HOP)[t] - b) ** 2).sum()
    for s in (4, 2, 1, 1):
        for k in range(1, 8):
            for v in (-s, s): r = list(p); r[k] = int(np.clip(r[k] + v, 0 if k < 5 else 1, 100)); p = r if er(r) < er(p) else p
    return p
def vb(slot, semi, tuned, key, fixed):                        # 58 bytes of a voice
    s = semi + (SC.root(slot) - 59.2126 if tuned else 0) + (key - 60 if fixed else 0); c = int(np.floor(s + .5)); q = bytearray(58); q[0:8] = bytes((36 + c, 50 + round((s - c) * 100), 3 if fixed else 11, 1, 2 if slot > 127 else 0, slot & 127, 0, 7)); q[15:20] = bytes((50,) * 5); q[23] = 100; q[26] = 64; q[27] = 7; q[37:41] = bytes((100,) * 4); q[41] = 100; q[42] = 50; q[43] = q[45] = 64; q[44] = q[46] = 12; q[54:58] = bytes((100,) * 4); return q
def pool(key, top, sure):                                     # top = highest bend in half tones. (slot, half tones, tuned to the key)
    ok = lambda v: (lambda c: 0 <= 36 + c <= 96 and key + top + c - (SC.root(v[0]) - 60) - 60 <= 23.9)(np.floor(v[1] + (SC.root(v[0]) - 59.2126 if v[2] else 0) + .5)); W = lambda i, s: (i, s, 1); Z = lambda i, s: (i, s, 0); base = 60 - key; near = [s + base for s in range(-36, 25, 6)]
    o = [(W(i, s),) for i in SL for s in ((0, -12, 12) + ((-24,) if key > 70 else ()) + ((-36,) if key > 86 else ()) if sure else (0, -12))] + [(W(SC.SINE, s),) for s in ((0, 12, 19, 24) if sure else range(-30, 25, 6))] + [(Z(i, s),) for i in SC.NOISE for s in near] + [(Z(i, s + base),) for i in SC.SHOTS for s in (-12, 0, 12)]
    hi = 0 if key + top < 78 else -12 if key + top < 90 else -24; o += [(Z(n, s), W(i, hi)) for n in SC.NOISE for s in near[::2] for i in SL[::3]]; return [v for v in o if all(ok(a) for a in v)]
def raw(v, key, fixed, pit, n):
    s = [PL.partial(C, list(vb(*a, key, fixed)), key, 64, n, n, True, pit) for a in v]; return s[0] if len(s) == 1 else s[0] * np.interp(np.arange(n) - 5, np.arange(n), s[1])
def spec(y, at, N, use): y = np.r_[np.zeros(N // 2), y, np.zeros(N)]; return abs(np.fft.rfft(y[np.asarray(at)[:, None] + np.arange(N)[None]] * np.hanning(N), axis=1))[:, use] / N * 4
def some(a): V, key, fixed, pit, n, at, N, use = a; return np.array([spec(raw(v, key, fixed, pit, n), at, N, use) for v in V], np.float32)
def loudness(P, t): xs, vs = SC.curve(P[0], P[1:5], P[5:9]); u = np.interp(t * SR, xs, vs); return np.where(u > .5, 2 ** ((u - 256) / 16), 0)
def curves(a):                                                # level, 4 levels, 4 times per voice (bytes) for these moments; once = the sound ends by itself
    t, dur, g, M, Y, once = a; rng = np.random.default_rng(1); best = None
    for at in ((.02, .1, .4, 1.), (.05, .3, .6, 1.), (.01, .04, .15, 1.)):
        at = np.maximum(np.array(at) * dur, (.004, .008, .012, .016)); P = []
        for i in range(len(g)): u = np.clip(256 + 16 * np.log2(np.maximum(np.interp(at, t, g[i]), 1e-3)), 120, 255); mx = u.max(); lev = int(np.argmin(abs(155 - PL.LV - (mx - 100)))); P.append([lev, *[int(v) for v in np.clip(np.round(u - (155 - PL.LV[lev])), 1, 100)], *[int(v) for v in np.clip(np.round(88 + 8 * np.log2(np.diff(np.r_[0, at]) / 8.19)), 0, 100)]]); P[-1][4] = 0 if once else P[-1][4]
        L = [loudness(p, t)[:, None] for p in P]; S = sum(l * m for l, m in zip(L, M)); e = ((S - Y) ** 2).sum(); step = 16
        for r in range(7):
            e0 = e
            for z in rng.permutation(9 * len(P)):
                i, k = divmod(int(z), 9)
                if once and k == 4: continue
                rest = S - L[i] * M[i]
                for d in (step, -step, max(1, step // 4), -max(1, step // 4)):
                    while True:
                        q = list(P[i]); q[k] = min(100, max(1 if 0 < k < 5 else 0, q[k] + d))
                        if q == P[i]: break
                        l = loudness(q, t)[:, None]; c = rest + l * M[i]; v = ((c - Y) ** 2).sum()
                        if v >= e * .9999: break
                        P[i], L[i], S, e = q, l, c, v
            if e0 - e < e * 2e-3 and step == 1: break
            step = max(1, step // 2)
        if best is None or e < best[0]: best = (e, [list(p) for p in P])
    return best
def tone(name, V, P, p, key, fixed):                          # -> 246 bytes
    def cv(q, c): q = bytearray(q); q[41] = c[0]; q[49:53] = bytes(c[5:9]); q[53] = 20; q[54:58] = bytes(c[1:5]); return q
    up = 100 - max(c[0] for c in P); P = [[c[0] + up if c[0] else 0, *c[1:]] for c in P]; one = [(v[0], c) for v, c in zip(V, P) if len(v) == 1]; o = []; s = []
    for i in range(0, len(one), 2): s.append(5); o += [cv(vb(*v, key, fixed), c) for v, c in one[i:i + 2]]
    for v, c in zip(V, P):
        if len(v) == 2: s.append(12); o += [cv(vb(*v[0], key, fixed), c), cv(vb(*v[1], key, fixed), [100, 100, 100, 100, 100, 0, 0, 0, 0])]
    for q in o:
        if p: q[8] = p[0]; q[11:15] = bytes((*p[5:8], 0)); q[15:20] = bytes((*p[1:5], p[4]))
    return bytes(name[:10].ljust(10).encode('ascii', 'replace') + bytes((*s, 15, 0)) + b''.join(bytes(q) for q in o))
def render(t, key, hold, n, vel=64): y = np.asarray(PL.tone(C, t, key, vel, hold, n)); return y.sum(1) if y.ndim == 2 else y
def make(x, name='SAM', once=None, mp=map, say=lambda s: None):      # x = the cut out sound -> everything the page needs
    n = len(x) // HOP * HOP; x = x[:n]; x = x / abs(x).max(); say('listening for the note'); f0, sure, lw = pitch(x); w = lw * sure; s = float((lw * sure).sum() / lw.sum()); pitched = s > .55; dur = n / SR; e = loud(x)
    if pitched: o = np.argsort(f0); cw = np.cumsum(w[o]); med = f0[o][np.searchsorted(cw, cw[-1] / 2)]; key = int(np.clip(round(69 + 12 * np.log2(med / 440)), 24, 100)); b = 12 * np.log2(f0 / SC.hzk(key)); good = (sure > .6) & (lw > .08) & (abs(b) < 7); good = good if good.sum() > 4 else np.ones(len(b), bool); b = np.interp(np.arange(len(b)), np.where(good)[0], b[good]); b = np.convolve(np.pad(b, 2, 'edge'), np.ones(5) / 5, 'valid'); p = fitslide(b, w + .02)
    else: key, p, med = 60, None, 0.
    tail = e[-6:].mean() / e.max(); once = bool(tail < .25) if once is None else once; say('choosing waves'); return dict(shape(x, name, key, p, med, pitched, once, mp), key=key, pitched=pitched, sure=s, once=once, x=x, secs=dur)
DB = []
def shape(x, name, key, p, med, pitched, once, mp):           # best 4 voices for this pitch curve
    n = len(x); dur = n / SR; pit = pcurve(p, n) if p else None; top = float(pit.max()) if p else 0.; fixed = not pitched
    N = 640 if not pitched or med > 300 else 1024 if med > 140 else 2048; use = (lambda f: (f > 60) & (f < 12000))(np.fft.rfftfreq(N, 1 / SR)); nf = n // HOP; k = min(nf, 90); at = np.unique(np.round((np.linspace(0, 1, k) ** 1.35) * (nf - 1)).astype(int)) * HOP; fb = np.fft.rfftfreq(N, 1 / SR)[use]; wg = (np.maximum(fb, 200) / 1000) ** .25
    V = pool(key, top, pitched); jobs = [(V[i::24], key, fixed, pit, n, at, N, use) for i in range(24)]; R = list(mp(some, jobs)); M = np.empty((len(V), len(at), int(use.sum())), np.float32)
    for i, r in enumerate(R): M[i::24] = r
    Y = spec(x, at, N, use); Y = Y / Y.max() * .5 * wg; M = M * wg.astype(np.float32); ev = 1 / np.sqrt(np.linalg.norm(Y, axis=1, keepdims=True) / np.linalg.norm(Y, axis=1).max() + .1); y = Y * ev; m = M * ev.astype(np.float32); mm = (m * m).sum(2) + 1e-9; my = np.einsum('ctf,tf->ct', m, y); tot = (y ** 2).sum()
    def nn(S, J):                                             # voices S + each of J, loudness free at every moment -> miss
        k = len(S); G = np.empty((len(J), len(y), k + 1, k + 1)); b = np.empty((len(J), len(y), k + 1))
        if k: G[:, :, :k, :k] = np.einsum('atf,btf->tab', m[S], m[S]); c = np.einsum('atf,jtf->jta', m[S], m[J], optimize=True); G[:, :, :k, k] = c; G[:, :, k, :k] = c; b[:, :, :k] = my[S].T
        G[:, :, k, k] = mm[J]; b[:, :, k] = my[J]; g = np.zeros_like(b)
        for _ in range(15):
            for i in range(k + 1): g[:, :, i] = np.clip(g[:, :, i] + (b[:, :, i] - np.einsum('jtk,jtk->jt', G[:, :, i], g)) / (G[:, :, i, i] + 1e-9), 0, 1)
        return tot - 2 * (g * b).sum((1, 2)) + np.einsum('jti,jtik,jtk->j', g, G, g), g
    single = np.array([len(v) == 1 for v in V]); res = []
    flat = lambda v, fam=None: len(v) == 1 and v[0][2] and v[0][1] in (0, -12) and (fam is None or v[0][0] in fam); step = lambda fam: np.array([flat(v, fam) or (len(v) == 1 and not v[0][2]) for v in V])      # waves that start and stay in step add up as planned
    for kinds, may in (([1] * 4, single), ([1, 1, 0], None), ([1] * 4, step(None)), ([1] * 4, step(SC.FAM1)), ([1] * 4, step(SC.FAM2)), ([1] * 4, 'other')):
        if isinstance(may, str): may = single.copy(); may[res[0][0][:2]] = False
        may = np.ones(len(V), bool) if may is None else may
        if (0 in kinds and single.all()) or may.sum() < 8 or (not pitched and len(res) > 1 and may is not single and 0 not in kinds and may.sum() < 40): continue
        S = []; todo = list(kinds)
        while todo: J = np.array([j for j in range(len(V)) if may[j] and j not in S and int(single[j]) in todo]); e_, _ = nn(S, J); j = int(J[np.argmin(e_)]); S.append(j); todo.remove(int(single[j]))
        for i in range(len(S)): T = S[:i] + S[i + 1:]; J = np.array([j for j in range(len(V)) if may[j] and j not in T and single[j] == single[S[i]]]); e_, _ = nn(T, J); S = T[:i] + [int(J[np.argmin(e_)])] + T[i:]
        if not any(set(S) == set(q[0]) for q in res): res.append((S, nn(S[:-1], np.array([S[-1]]))[1][0]))
    t = at / SR; out = list(mp(curves, [(t, dur, g.T, m[S], y, once) for S, g in res])); best = None
    for (S, _), o in zip(res, out):                           # the finished tones through the whole PC chip decide
        Vb = [V[j] for j in S]; T_ = tone(name, Vb, o[1], p, key, fixed); z = render(T_, key, n, n + 4000); Z = spec(z, at, N, use) * wg; q = (Y * Z).sum() / max(1e-12, (Z * Z).sum()); db = float(10 * np.log10((Y ** 2).sum() / ((Y - q * Z) ** 2).sum()))
        DB.append(round(db, 1))
        if best is None or db > best['db']: best = dict(tone=T_, slide=p, db=db, waves=[[int(a[0]) for a in v] for v in Vb], sam=z)
    return best
if __name__ == '__main__':
    import time; from multiprocessing import Pool
    os.makedirs(DROP, exist_ok=True)
    with Pool(6) as pl:
        pl.map(abs, range(6))
        for f in sys.argv[1:]:
            t0 = time.time(); DB.clear(); x, cl = clean(load(f)); ev = events(x); a, b = max(ev, key=lambda v: (x[v[0]:v[1]] ** 2).sum()); r = make(x[a:b], mp=lambda fn, j: pl.map(fn, j, chunksize=1)); nm = os.path.splitext(os.path.basename(f))[0]; n1 = lambda v: v / abs(v).max() * .8; PL.save(os.path.join(DROP, nm + '.wav'), np.r_[n1(r['x']), np.zeros(12000), n1(r['sam'])])
            print('%-26s %4.1f s%s | %d sounds, took %.2f-%.2f | %s | %s | slide %s | waves %s | %.1f dB %s' % (nm[:26], time.time() - t0, ' cleaned' if cl else '', len(ev), a / SR, b / SR, 'key %d (sure %.2f)' % (r['key'], r['sure']) if r['pitched'] else 'no note (%.2f)' % r['sure'], 'once' if r['once'] else 'holds', r['slide'], r['waves'], r['db'], DB), flush=True)
