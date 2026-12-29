"""What SAM needs to know about the chip in the B socket: where the 69 small waves sit in Roland's own wave list, how a wave, a noise and a chip image are made, and how waves are learned.
No OS burn: every wave sits on the pages of a loop that is already in the wave list (74 loops there do not share a page). 37 of them have the same pitch word and 36 the same one octaves apart, so 4 voices stay in step.
Every wave = 16 turns in one page (250 Hz at full speed), 48 overtones, all with the same phases, so waves add up instead of eating each other."""
import os, sys, hashlib; H0 = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H0); import numpy as np, make_waves as mw, patch_lab as PL; from multiprocessing import Pool; from scipy.optimize import nnls
H = 48; WT = np.sqrt(np.arange(1, H + 1)); CYC = 16; N = 2048; SR = 32000; T = np.array([.01, .02, .035, .055, .08, .11, .15, .2, .26, .33, .41, .5, .6, .72, .85, 1., 1.2, 1.4, 1.6, 1.8]); STAGES = (8, 16, 32); hzk = lambda k: 440 * 2 ** ((k - 69) / 12)
TAB = mw.table(); word = lambda i: TAB[i][5] << 8 | TAB[i][4]; root = lambda i: 60 + (20480 - word(i)) * 12 / 4096; page = lambda i: TAB[i][2] - 128; size = lambda i: mw.size(TAB[i][3])
NOISE = (205, 206); KEEP = (64, 86)                         # noise loops (4 pages each); the two places are left alone
FAM1 = [i for i in (210, 180, 189, 191, 199, 201, 202, 203, 204, 212, 192, 186, 187, 188, 190, 193, 194, 195, 196, 197, 198, 200, 207, 208, 209, 211, 213, 215, 216, 217, 218, 219, 220, 221)]
FAM2 = [i for i in range(73, 110) if i not in (86, 93)]; SLOTS = FAM1 + FAM2; SINE = 93
SHOTS = {32: ('breath', 8), 33: ('bow', 8), 41: ('click', 2), 49: ('knock', 2), 71: ('chiff', 2)}
def pick(A, B, tries=8, sweeps=2):                            # the four waves for a sound: take what helps most, then try to swap each. B = how much a wave gives per overtone
    D = B * WT; Y = A * WT; Y = Y / (Y ** 2).sum(1).max() ** .5; Y = Y * even(Y); Q = D / np.linalg.norm(D, axis=1, keepdims=True); S = []; g = lambda S: sum(nnls(D[S].T, y)[1] ** 2 for y in Y); left = lambda S: Y - np.array([nnls(D[S].T, y)[0] @ D[S] for y in Y]) if S else Y
    for _ in range(4): s = (np.maximum(left(S) @ Q.T, 0) ** 2).sum(0); s[S] = -1; S.append(int(s.argmax()))
    e = g(S)
    for i in list(range(4)) * sweeps:
        r = S[:i] + S[i + 1:]; s = (np.maximum(left(r) @ Q.T, 0) ** 2).sum(0); s[S] = -1
        for c in np.argsort(-s)[:tries]:
            v = g(r + [int(c)])
            if v < e * .998: e = v; S = S[:i] + [int(c)] + S[i + 1:]
    return S
def even(Y): n = np.linalg.norm(Y, axis=1, keepdims=True); return 1 / np.sqrt(n / n.max() + .15)      # quiet moments count a little more than their size, silent ones never much
def use(a): Y, W = a; D = with_up(W); S = pick(Y, D, 6, 1); return S, np.array([nnls((D[S] * WT).T, y * WT)[0] for y in Y])
def with_up(W): U = np.zeros_like(W); U[:, 1::2] = W[:, :H // 2]; return np.r_[W, U]
def learn(X, stages, total, rounds=7):                        # waves for "4 at a time per sound" (not parts that need many at once). Every stage keeps the waves of the one before
    Y = [x['A'] * even(x['A'] * WT) for x in X]; Y = [y / np.linalg.norm(y * WT) for y in Y]; rng = np.random.default_rng(1); W = np.zeros((0, H)); Z = np.array([y.sum(0) / np.linalg.norm(y.sum(0) * WT) for y in Y]); Z = np.r_[Z, [y[:6].sum(0) / (1e-9 + np.linalg.norm(y[:6].sum(0) * WT)) for y in Y], [y[12:].sum(0) / (1e-9 + np.linalg.norm(y[12:].sum(0) * WT)) for y in Y]]
    with Pool(8) as p:
        for K in (*stages, total):
            old = len(W); new = list(W)
            while len(new) < K: d = 1 - np.max((Z * WT) @ (np.array(new) * WT).T, 1) if new else np.ones(len(Z)); d[Z.sum(1) < 1e-6] = 0; new.append(Z[np.argmax(np.maximum(d, 0) * rng.random(len(d)) ** .5)])
            W = np.array(new)
            for r in range(rounds + 1):
                R = p.map(use, [(y, W) for y in Y], chunksize=8); D = with_up(W); left = [y - E @ D[S] for y, (S, E) in zip(Y, R)]
                if r == rounds: break
                for w in range(old, K):
                    top, bot = np.zeros(H), np.zeros(H) + 1e-9; at = [(n, S.index(w + u * K), u) for n, (S, _) in enumerate(R) for u in (0, 1) if w + u * K in S]
                    if not at: n = int(np.argmax([np.linalg.norm(l * WT) for l in left])); W[w] = Y[n].sum(0) / np.linalg.norm(Y[n].sum(0) * WT); left[n] = left[n] * .5; continue
                    for n, c, u in at:
                        e = R[n][1][:, c]; t = left[n] + np.outer(e, D[w + u * K]); m = WT ** 2
                        if u: top[:H // 2] += (e @ t)[1::2] * m[1::2]; bot[:H // 2] += (e @ e) * m[1::2]
                        else: top += (e @ t) * m; bot += (e @ e) * m
                    v = np.maximum(top / bot, 0); q = with_up(v[None])
                    for n, c, u in at: left[n] = left[n] + np.outer(R[n][1][:, c], D[w + u * K] - q[u])
                    D[w], D[w + K] = q; W[w] = v / (np.linalg.norm(v * WT) + 1e-9)
            print('  %2d waves, 4 at a time: %.1f dB of the sounds it learned from' % (K, -10 * np.log10(np.median([np.sum((l * WT) ** 2) for l in left]))), flush=True)
    return W
def phases(W, tries=6000):                                    # one phase per overtone, the same in all waves; overtone 2h has the phase of h, so a wave played an octave up adds up too. Of many random sets the one with the loudest waves
    n = np.arange(256) / 256; E = np.exp(2j * np.pi * np.outer(np.arange(1, H + 1), n)); odd = np.array([v // (v & -v) for v in range(1, H + 1)]); r = np.random.default_rng(3); best = (9e9,); X0 = W[::max(1, len(W) // 24)]
    for k in range(tries):
        g = r.random(H + 1) * 2 * np.pi if k < tries // 3 else best[1] + r.normal(0, .5 * (1 - k / tries) + .03, H + 1); x = abs(((X0 * np.exp(1j * g[odd])) @ E).real); c = float(np.mean(x.max(1) / np.sqrt((x ** 2).mean(1)))); best = min(best, (c, g), key=lambda v: v[0])
    print('  peak over average of the waves: %.2f (a sine has 1.41)' % best[0]); return best[1][odd]
def waveform(a, ph):
    k = np.arange(1, H + 1) * CYC; S = np.zeros(N // 2 + 1, complex); S[k] = a * np.exp(1j * ph) / np.sinc(k / N) ** 2; return np.fft.irfft(S, N) * N / 2        # / sinc^2 = the chip draws straight lines between samples
def noise(kind, pages):
    r = np.random.default_rng(len(kind) * 7 + pages); n = pages * N; f = np.fft.rfftfreq(n, 1 / SR); t = np.arange(n) / SR; lo, hi, dec = dict(breath=(700, 6000, .22), bow=(1500, 9000, .3), click=(2500, 12000, .004), knock=(180, 1400, .018), chiff=(900, 5000, .03), air=(500, 8000, 0), hiss=(3000, 14000, 0))[kind]
    y = np.fft.irfft(np.exp(2j * np.pi * r.random(len(f))) / np.sqrt(1 + (lo / np.maximum(f, 1)) ** 4) / np.sqrt(1 + (f / hi) ** 6), n)
    if dec: y = y * np.minimum(t / .002, 1) * np.exp(-t / dec); y[-256:] *= np.linspace(1, 0, 256)
    return y
def enc(x): return b''.join(bytes(mw.split(mw.log(float(v)))) for v in x)
FILES = [os.environ.get('SAM_CHIP', ''), os.path.join('build_rom', 'sam_candidate', 'B_sam1.bin'), os.path.join('build_rom', 'B_sam_free.bin')]
def chip():                                                   # the image the PC plays from = the one that should be in the B socket
    for f in FILES:
        if f and os.path.exists(os.path.join(mw.R, f)): return f
    raise SystemExit('no SAM chip image yet: python tools/sam_free.py build')
def image(W, ph, out):                                        # 69 waves + sine + noises -> 512 KB for a W27E040
    rom = np.zeros((128, N)); used = set()
    def put(p, k, x):
        for j in range(k): assert p + j not in used, p + j; used.add(p + j); rom[p + j] = x[j * N:(j + 1) * N]
    for i, a in zip(SLOTS, W): x = waveform(a, ph); put(page(i), size(i), np.tile(x * .98 / abs(x).max(), size(i)))
    s = np.zeros(H); s[0] = 1; put(page(SINE), 1, waveform(s, ph) * .97)
    for i, kind in (*zip(NOISE, ('air', 'hiss')), *((i, k[0]) for i, k in SHOTS.items())): x = noise(kind, size(i)); put(page(i), size(i), x / abs(x).max() * .98)
    b = enc(rom.ravel()); os.makedirs(os.path.dirname(out), exist_ok=True); open(out, 'wb').write(b); return hashlib.md5(b).hexdigest()
def curve(lev, L, tm):                                        # the volume curve of a voice as corner points (samples, units): same rules as patch_lab.env
    base = 155 - int(PL.LV[lev]); L = [int(v) for v in L]; z = next((i for i in range(4) if not any(L[i:])), 4); v = base + (L[0] if tm[0] == 0 else 0); xs, vs = [0], [v]
    for i in range(4):
        if i == 0 and tm[0] == 0: continue
        t = 0 if i >= z else base + L[i]; t -= 1 if i < z and tm[i] > 0 and t == v else 0; d = abs(t - v); r = PL.rate(max(1, PL.LT[min(255, d or 1)] - tm[i])) if tm[i] > 0 else PL.rate(127); xs.append(xs[-1] + max(1, int(np.ceil(d / r)))); vs.append(t); v = t
        if i >= z: break
    return xs, vs
