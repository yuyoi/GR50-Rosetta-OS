"""IC17 v3 against v2 in the emulator: same sound but louder? clipping on hard chords? silent settings? does it die out?   python tools/check_fx3.py"""
import sys, os, numpy as np; sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from concurrent.futures import ProcessPoolExecutor
import check_fx as C, fx_levels as L
V2, V3 = 'IC17_GR50_fx_v2_for_W27C512.bin', 'IC17_GR50_fx_v3_for_W27C512.bin'
if __name__ == '__main__':
    x = L.chord()[:6400] * .5; hard = L.chord(6)[:6400]; z = np.r_[L.chord(0)[:3200], np.zeros((40000, 2))]
    sets = [(m, t, l) for m in range(8) for t, l in ((0, 0), (3, 2), (5, 5), (7, 7))]; J = [(f, m, t, l, x) for m, t, l in sets for f in (V2, V3)] + [(V3, m, t, l, hard) for m, t, l in sets] + [(V3, m, 6, 5, z) for m in range(8)] + [(V2, m, 6, 5, z) for m in range(8)]
    with ProcessPoolExecutor(7) as ex: R = list(ex.map(C.run, J, chunksize=2))
    n = len(sets); h = 2 * n
    for m in range(8):
        a = []
        for i, (mm, t, l) in enumerate(sets):
            if mm != m: continue
            u, v, w = R[2 * i], R[2 * i + 1], R[h + i]; s = '%d/%d ' % (t, l)
            if np.abs(u).max() < 1e-3: s += 'was silent, now %.0f dB of clean' % (20 * np.log10(np.sqrt((v[640:] ** 2).mean() / (x[640:] ** 2).mean()) + 1e-9))
            else:
                g = [np.dot(u[:, c], v[:, c]) / np.dot(u[:, c], u[:, c]) for c in (0, 1)]; k = [np.corrcoef(u[:, c], v[:, c])[0, 1] for c in (0, 1)]; s += 'x%.2f x%.2f same %.4f' % (*g, min(k))
            a.append(s + ' clip %.1f%%' % (100 * (np.abs(w) > C.WET * .999).mean()))
        tail = lambda o: 20 * np.log10(np.abs(o[-3200:]).max() + 1e-9); print('%-16s' % L.NAMES[m], ' | '.join(a), '| 1.25 s later: %.0f dB (v2 %.0f)' % (tail(R[h + n + m]), tail(R[h + n + 8 + m])))
