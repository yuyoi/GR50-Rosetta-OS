"""How loud is every effect against the clean sound? (effect chip emulator, effect path 6.8 dB under the clean path as measured on her)   python tools/fx_levels.py rom.bin [rom2.bin]
Signal = a held six string chord made from her own clean hit. Numbers: dB against the same chord clean, loudness 20-300 ms. clip = share of samples at the digital ceiling."""
import sys, os, numpy as np; sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from concurrent.futures import ProcessPoolExecutor
import check_fx as C
NAMES = ['1 Filter', '2 Hall', '3 Delay', '4 Lo-Fi / Drive', '5 Flanger', '6 Juno+reverb', '7 Juno', '8 Juno']
def chord(loud=0):
    from scipy.signal import resample_poly
    x = np.load(os.path.join(C.R, 'sounds', 'check_wet.npz'))['x']; X = resample_poly(x, 320, 441, axis=0); w = np.array([abs(X[i:i + 320]).max() for i in range(0, len(X) - 320, 320)]); on = [i for i in range(1, len(w)) if w[i] > .2 and w[max(0, i - 60):i].max() < .2]
    hit = X[on[0] * 320 - 640:on[0] * 320 + 28800].copy(); hit -= hit[:300].mean(0); n = 10240; ch = np.zeros((n, 2))
    for j, k in enumerate((-17, -10, -5, -1, 2, 7)):
        r = 2 ** (k / 12); t = np.arange(n) * r; t = np.where(t < 1500, t, 1500 + (t - 1500) % 4000); ch[j * 128:] += np.c_[np.interp(t, np.arange(len(hit)), hit[:, 0]), np.interp(t, np.arange(len(hit)), hit[:, 1])][:n - j * 128]
    return ch * 10 ** (loud / 20)
rms = lambda z: 20 * np.log10(np.sqrt((z[640:9600] ** 2).mean()) + 1e-9)
if __name__ == '__main__':
    x = chord(); print('clean chord: peak %.1f dB, loudness %.1f dB' % (20 * np.log10(abs(x).max()), rms(x))); roms = sys.argv[1:]
    sets = [(m, t, l) for m in range(8) for t in (2, 5) for l in ((0, 3, 4, 7) if m == 3 else (0, 4, 7))]; jobs = [(f, m, t, l, x) for f in roms for m, t, l in sets]
    with ProcessPoolExecutor(7) as ex: out = list(ex.map(C.run, jobs, chunksize=2))
    for k, f in enumerate(roms):
        print('\n' + f)
        for m in range(8): print('  %-16s' % NAMES[m], '  '.join('t%d l%d %+.0f%s' % (t, l, rms(o) - rms(x), ' clip %.1f%%' % (100 * c) if (c := (abs(o) > C.WET * .999).mean()) > .0005 else '') for (mm, t, l), o in zip(sets, out[k * len(sets):]) if mm == m))
