"""Tests the v4 candidate chip in the emulator (about 40 s, 5 processes):   python -I tools/check_fx4.py [-v]       -v = every setting on its own line
Sounds: the six string chord of fx_levels.py (made from check_wet.npz) and a 9 s phrase in drop B put together from the clean notes in our_guitars_check.npz. No sound card, no unit.
For each of the 160 new settings:  chord = loudness against the clean chord | phrase = the same for the whole phrase as the ear hears it (K-weighted, like LUFS) | clip = share of samples at the ceiling with the chord 6 dB louder
 tail = seconds until the sound is 60 dB under full scale after a short chord, and what is left at the end | two stops = the same with the other possible behaviour of the chip's sum (limited only when it is stored) | start = loudest moment when nobody plays, right after a change from v3 Drive, Delay or Hall that was just played (what is still in the memory comes out)
 mono = how much is lost when left and right are added up."""
import sys, os, numpy as np; sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from concurrent.futures import ProcessPoolExecutor
from scipy.signal import resample_poly, lfilter, butter
import fx4_lib as F, fx_levels as L; from fx4_layout import LAYOUT
db, rms = F.db, F.rms; PRE = 40000; CLEAN = {(5, 5), (8, 0), (8, 1), (8, 2), (8, 3), (8, 4), (8, 5), (8, 6), (8, 7)}                # (type, level) that carry the clean sound
def takes():
    """single clean notes out of the recording: {(sound, key): mono, 32 kHz}"""
    d = np.load(os.path.join(F.R, 'sounds', 'our_guitars_check.npz')); x = d['x']; o = {}
    for j, k, t, l in d['at']: z = x[int((t - .02) * 44100):int((t + l + .25) * 44100), 0].astype(float); z = resample_poly(z - z[:400].mean(), 320, 441); a = int(np.argmax(abs(z) > .02)); o[int(j), int(k)] = z[max(0, a - 32):]
    return o
def phrase():
    """drop B: chord, four mutes, chord, four single notes, one long held note, 2.5 s of nothing. (parts: 0-3.2 s, 3.2-4.4 s, 4.4-6.8 s)"""
    T = takes(); o = np.zeros(int(9.3 * 32000))
    def put(t, src, key, l, g=1.):
        r = 2 ** ((key - src[1]) / 12); z = T[src]; z = np.interp(np.arange(int(len(z) / r)) * r, np.arange(len(z)), z)[:int(l * 32000)]; k = min(len(z), 960); z[-k:] *= np.linspace(1, 0, k); i = int(t * 32000); o[i:i + len(z)] += g * z
    for j, k in enumerate((35, 42, 47)): put(.006 * j, (2, 45), k, 1.45, .6)
    for n in range(4): [put(1.5 + .22 * n, (3, 45), k, .2, .7) for k in (35, 42)]
    for j, k in enumerate((38, 45, 50)): put(2.4 + .006 * j, (2, 45), k, .78, .6)
    for n, k in enumerate((54, 57, 59, 62)): put(3.2 + .3 * n, (2, 57) if k < 60 else (2, 62), k, .29)
    put(4.4, (0, 57), 59, 2.4); return np.c_[o, o]
def loud(z):
    """K-weighted loudness in dB (ITU BS.1770 curves for 32 kHz, blocks of 0.4 s, quiet ones left out)"""
    w = 2 * np.pi * 1681 / 32000; A = 10 ** (4 / 40); c = np.cos(w); q = np.sqrt(A) * np.sin(w) / .7072
    y = lfilter(np.array([A * ((A + 1) + (A - 1) * c + q), -2 * A * ((A - 1) + (A + 1) * c), A * ((A + 1) + (A - 1) * c - q)]), np.array([(A + 1) - (A - 1) * c + q, 2 * ((A - 1) - (A + 1) * c), (A + 1) - (A - 1) * c - q]), z, axis=0)
    b, a = butter(2, 38 / 16000, 'high'); y = lfilter(b, a, y, axis=0); p = np.array([(y[i:i + 12800] ** 2).mean(0).sum() for i in range(0, len(y) - 12799, 3200)]); g = p[p > max(p.max() * 1e-2, 1e-9)]; return 10 * np.log10(g.mean() + 1e-12)
def ac(o): b, a = butter(1, 10 / 16000, 'high'); return lfilter(b, a, o, axis=0)                                      # what the output capacitors let through
X = {}
def left(typ, tm, lev): m = np.zeros(16384, np.int32); F.run(F.rom3(), typ, tm, lev, phrase()[:int(2.35 * 32000)], ram=m); return m                                    # delay memory after playing the v3 effect
def init(rom): x = L.chord(); X.update(rom=rom, chord=x, hard=L.chord(6), ph=phrase(), junk=[left(*c) for c in ((3, 7, 7), (2, 7, 6), (1, 5, 6))]); X['k'] = [loud(X['ph'][int(a * 32000):int(b * 32000)]) for a, b in ((0, 3.2), (3.2, 4.4), (4.4, 6.8), (0, 6.8))]
def one(c):
    typ, lev, tm = c; go = lambda x, **k: F.run(X['rom'], typ - 1, tm, lev, x, pre=PRE, **k); x = X['chord']; o = go(x); h = go(X['hard']); p = go(X['ph']); g = go(X['ph'], guard=1); r = dict(at=c)
    r['chord'] = L.rms(o) - L.rms(x); r['clip'] = 100 * float((abs(h) > F.WET * .999).mean()); r['clip2'] = 100 * float((abs(p) > F.WET * .999).mean()); r['ph'] = [loud(p[int(a * 32000):int(b * 32000)]) - k for (a, b), k in zip(((0, 3.2), (3.2, 4.4), (4.4, 6.8), (0, 6.8)), X['k'])]
    r['guard'] = db(rms(p - g) / (rms(p) + 1e-9)); m = p[:217600]; r['mono'] = db(rms(m.mean(1)) / (rms(m) + 1e-9)); r['lr'] = db(rms(m[:, 0] - m[:, 1]) / (rms(m) + 1e-9))
    z = go(np.r_[x[:3200], np.zeros((32000 * 6, 2))]); t = ac(z)[3200:]; e = [abs(t[i:i + 1600]).max() for i in range(0, len(t) - 1599, 1600)]; e = np.maximum.accumulate(e[::-1])[::-1]; r['tail'] = next((i * .05 for i, v in enumerate(e) if v < 1e-3), 99); r['end'] = db(e[-1]); r['dc'] = db(z[-3200:].mean())
    s = [ac(F.run(X['rom'], typ - 1, tm, lev, np.zeros((64000, 2)), ram=m.copy())) for m in X['junk']]; r['start'] = max(db(abs(v).max()) for v in s); r['start1'] = max(db(abs(v[32000:]).max()) for v in s); r['sound'] = o[640:9600].astype(np.float32); r['same'] = p[:217600:3].astype(np.float32); return r
def tone(k): t = np.arange(83200) / 32000; f = 440 * 2 ** ((k - 69) / 12); y = sum(np.sin(2 * np.pi * f * n * t + n * n * .7) / n ** 1.7 for n in range(1, int(6000 / f) + 1)); y *= .18 / abs(y).max() * np.exp(-t / 4); y[:160] *= np.linspace(0, 1, 160); return np.c_[y, y]
def tune(c):
    """share of the sound that is more than 7 Hz away from every overtone of the note (dB), a steady note after 1.9 s; and which overtone is the loudest"""
    t, l, tm, k = c; f0 = 440 * 2 ** ((k - 69) / 12); q = tone(k); o = F.run(X['rom'], t - 1, tm, l, q, pre=PRE)[:, 0]
    if (t, l) == (5, 5): o = o - (4 * WETDRY) * q[:, 0]                         # take the clean guitar out, only the bloom counts
    Z = abs(np.fft.rfft(o[60800:80000] * np.hanning(19200), 65536)) ** 2; f = np.fft.rfftfreq(65536, 1 / 32000); h = abs(f / f0 - np.round(f / f0)) * f0; m = f > 100; return db(np.sqrt(Z[(h > 7) & m].sum() / Z[m].sum())), int(round(f[np.argmax(Z * m)] / f0))
WETDRY = F.WET / F.DRY / 2
def level(c): t, l, tm = c; return L.rms(F.run(X['rom'], t - 1, tm, l, X['chord'], pre=0 if (t, l, tm // 4) not in LAYOUT else PRE)) - L.rms(X['chord'])
if __name__ == '__main__':
    import boss_reverb as BR, hashlib; V = '-v' in sys.argv; f = open(F.V4, 'rb').read(); rom, old = f[:32768], F.rom3(); assert f[32768:] == rom; print(os.path.normpath(F.V4), 'md5', hashlib.md5(f).hexdigest()); bad = []
    keep = [o for o in range(0, 32768, 256) if ((o >> 12) + 1, o >> 9 & 7, o >> 8 & 1) not in LAYOUT and o >> 8 not in (12, 13, 14, 15)]; n = sum(rom[o:o + 256] == old[o:o + 256] for o in keep); print('1. %d of %d old programs unchanged (types 1 2 3 6 7, Drive level 4-7; Filter level 6 and 7 are the old ones with up to 12 dB more)' % (n, len(keep))); bad += [] if n == len(keep) else ['old programs changed']
    rng = np.random.default_rng(5); d = 0
    for (typ, lev, half) in LAYOUT:                                          # the slow python model has to agree on every new program
        tm = half * 4 + int(rng.integers(4)); x = rng.normal(0, 7000, (500, 2)).clip(-32768, 32767).astype(np.int32); m = rng.integers(-32768, 32768, 16384).astype(np.int32); c = BR.Chip(rom); c.set_params(typ - 1, tm, lev); c.ram = [int(v) for v in m]; d += not np.array_equal(np.array([c.frame(int(l), int(r)) for l, r in x]), F.raw(rom, *F.place(typ - 1, tm, lev), x, ram=m.copy()))
    print('2. fast emulator against boss_reverb.py on the 40 new programs: %d different' % d); bad += ['emulators differ'] if d else []
    with ProcessPoolExecutor(5, initializer=init, initargs=(rom,)) as ex:
        allc = [(t, l, tm) for t in range(1, 9) for l in range(8) for tm in range(8)]; lv = dict(zip(allc, ex.map(level, allc, chunksize=16))); q = min(lv.values()); print('3. all 512 settings make sound: quietest %+.1f dB (type %d level %d time %d)%s' % ((q,) + min(lv, key=lv.get) + ('' if q > -15 else '  TOO QUIET',)))
        res = {r['at']: r for r in ex.map(one, [(t, l, h * 4 + s) for t, l, h in LAYOUT for s in range(4)], chunksize=4)}
    print('4. the 160 new settings, four numbers = Time 0 1 2 3 of the half\n   type.level half  name                             chord dB            phrase, as heard dB   clip%  tail s             left   two stops  mono dB  change dB (after 1 s)')
    for (t, l, h), (name, _, _) in LAYOUT.items():
        R = [res[t, l, h * 4 + s] for s in range(4)]; four = lambda k, i=None: ' '.join('%+5.1f' % (r[k] if i is None else r[k][i]) for r in R); w = []; clean = (t, l) in CLEAN
        if max(r['clip'] for r in R) > .1 or max(r['clip2'] for r in R) > .1: w.append('CLIPS')
        if max(r['end'] for r in R) > -60: w.append('NEVER SILENT')
        if max(r['tail'] for r in R) > 5: w.append('LONG TAIL')
        if max(r['ph'][3] for r in R) > (8 if clean else 13) or min(r['ph'][3] for r in R) < (-3 if clean else 0): w.append('LEVEL')
        for a in range(4):
            for b in range(a): w += ['T%d = T%d' % (b, a)] if db(rms(R[a]['same'] - R[b]['same']) / rms(R[a]['same'])) < -30 else []
        bad += ['%d.%d %d %s' % (t, l, h, x) for x in w]
        print('   %d.%d %s  %-31s %s   %s   %.2f  %s  %4.0f  %5.0f      %4.1f    %4.0f (%4.0f)  %s' % (t, l, ('T0-3', 'T4-7')[h], name, four('chord'), four('ph', 3), max(max(r['clip'], r['clip2']) for r in R), ' '.join('%4.2f' % r['tail'] for r in R), max(r['end'] for r in R), max(r['guard'] for r in R), min(r['mono'] for r in R), max(r['start'] for r in R), max(r['start1'] for r in R), ' '.join(w)))
        if V: [print('        T%d chords %+5.1f line %+5.1f held %+5.1f | L-R %4.0f DC %4.0f' % (s, *r['ph'][:3], r['lr'], r['dc'])) for s, r in enumerate(R)]
    init(rom); ref = {t: max(db(abs(ac(F.run(old, t - 1, tm, l, np.zeros((64000, 2)), ram=m.copy()))).max()) for tm in (3, 7) for l in (3, 6) for m in X['junk']) for t in range(1, 9)}; print('   the same change test inside today\'s v3 chip, type 1 to 8: ' + ' '.join('%.0f' % ref[t] for t in ref) + ' dB, so the leftovers after a patch change are nothing new'); bad += ['%d.%d %d LOUDER CHANGE THAN v3' % c for c in LAYOUT if max(res[c[0], c[1], c[2] * 4 + s]['start'] for s in range(4)) > max(ref.values()) + .5]
    keys = (35, 38, 42, 45, 47, 50, 52, 54, 57, 59, 62, 64, 66, 69, 71, 74); print('5. in tune? 16 notes from B1 to D5, four Times each. off = sound more than 7 Hz beside an overtone is louder than -15 dB')
    with ProcessPoolExecutor(5, initializer=init, initargs=(rom,)) as ex:
        for t, l, h in ((5, 5, 0), (5, 5, 1), (5, 3, 0), (5, 3, 1)):
            C = [(t, l, h * 4 + s, k) for s in range(4) for k in keys]; Q = list(ex.map(tune, C, chunksize=4)); print('   %-31s' % LAYOUT[t, l, h][0], 'off: ' + ' '.join('T%d %d of 16' % (s, sum(v[0] > -15 for v in Q[s * 16:s * 16 + 16])) for s in range(4)), '| loudest overtone, lowest to highest note: T0', ' '.join(str(v[1]) for v in Q[:16]), '| T3', ' '.join(str(v[1]) for v in Q[48:]))
    print('PROBLEMS: ' + '; '.join(bad) if bad else 'ALL PASSED')
