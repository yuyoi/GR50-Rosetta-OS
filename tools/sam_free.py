"""The free SAM chip: 69 waves learned from instruments that are pure formulas (no recording, no sample, nothing of Roland's). For the B socket (IC24), W27E040.
   python tools/sam_free.py learn      the formulas -> tools/sam_free_waves.npz (some minutes; the file is in the repo, so this is only for changing them)
   python tools/sam_free.py build      tools/sam_free_waves.npz -> build_rom/B_sam_free.bin (needs your own OS built first: the wave list says where every wave has to sit)"""
import os, sys; H0 = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H0); import numpy as np, sam_core as SC
H, T = SC.H, SC.T; h = np.arange(1, H + 1); WAVES = os.path.join(H0, 'sam_free_waves.npz'); OUT = os.path.join(H0, '..', 'build_rom', 'B_sam_free.bin')
bump = lambda fr, c, w, g: 1 + g / (1 + ((fr - c) / w) ** 2)
VOWEL = dict(a=(730, 1090, 2440), e=(530, 1840, 2480), i=(270, 2290, 3010), o=(570, 840, 2410), u=(300, 870, 2240), ae=(660, 1720, 2410), er=(490, 1350, 1690))      # the classic textbook mouth tones, Hz
def instruments(n=360, seed=7):                               # -> [{name, f, A = 20 moments x 48 overtones}]
    r = np.random.default_rng(seed); X = []; U = r.uniform; t = T[:, None]; body = lambda fr: np.prod([bump(fr, 10 ** U(2.2, 3.7), U(60, 500), U(0, 4)) for _ in range(4)], 0); up = lambda ta: 1 - np.exp(-t / ta)
    def pluck(f): fr = h * f; return abs(np.sin(h * np.pi * U(.06, .5))) / h ** U(.6, 1.8) * np.exp(-t * (U(.2, 2) + U(.05, .9) * h)) * body(fr)
    def bow(f): fr = h * f; return h ** -U(.8, 1.4) * body(fr) / (1 + (fr / U(4000, 9000)) ** 4) * up(U(.02, .25))
    def clarinet(f): fr = h * f; return np.where(h % 2, 1, np.clip(fr / U(1500, 4000), .02, 1)) * h ** -U(.6, 1.3) / (1 + (fr / U(2500, 7000)) ** 3) * up(U(.01, .08))
    def reed(f): fr = h * f; c = U(500, 1600); return h ** -U(.3, 1.) * bump(fr, c, c * U(.2, .5), U(2, 12)) * bump(fr, c * U(2, 3), c * .5, U(0, 5)) / (1 + (fr / U(3000, 8000)) ** 3) * up(U(.01, .08))
    def brass(f): fr = h * f; hc = U(500, 1500) + U(500, 5000) * (1 - np.exp(-t / U(.02, .3))) * np.exp(-t * U(0, .6)); return h ** -U(.1, .6) * np.exp(-fr / hc) * bump(fr, U(300, 1200), 300, U(0, 4)) * up(U(.01, .06))
    def flute(f): return np.exp(-(h - 1) * U(.6, 2.2)) * np.where(h == 2, U(.2, 3), 1) * np.where(h == 3, U(.3, 2), 1) * up(U(.02, .1)) * np.ones_like(t)
    def organ(f): a = np.zeros(H); [a.__setitem__(k - 1, U(0, 1)) for k in (1, 2, 3, 4, 5, 6, 8, 10, 12, 16)]; a[0] = max(a[0], .4); return a * up(.006)
    def voice(f): F = VOWEL[r.choice(list(VOWEL))]; F = np.array(F) * U(.9, 1.25); fr = h * f; return h ** -U(1., 1.6) * sum(g / (1 + ((fr - c) / w) ** 2) for c, w, g in zip((*F, 3500), (70, 100, 150, 250), (1, U(.4, 1.), U(.2, .8), .2))) * up(U(.02, .15))
    def bell(f): a = np.zeros(H); [a.__setitem__(min(H, int(k)) - 1, U(.2, 1)) for k in (1, 2, 3, *r.integers(3, 20, 4))]; return a * np.exp(-t * (.3 + U(.02, .5) * h))
    def pulse(f): p = U(.04, .5); return abs(np.sin(h * np.pi * p)) / h * np.exp(-h * f / (U(800, 9000) * np.exp(-t * U(0, 1.5))))
    def drive(f): fr = h * f; return h ** -U(0., .7) * np.where(h % 2, 1, U(.2, 1)) * bump(fr, U(600, 3000), 700, U(0, 3)) / (1 + (fr / U(3000, 6500)) ** 5) * np.exp(-t * (U(0, .4) + U(0, .05) * h))
    def hammer(f): fr = h * f; return np.exp(-(h * U(.06, .3)) ** U(.8, 1.4)) * abs(np.sin(h * np.pi / U(6.5, 9))) ** .5 * np.exp(-t * (U(.2, 1) + U(.05, .5) * h))
    kinds = (pluck, bow, clarinet, reed, brass, flute, organ, voice, bell, pulse, drive, hammer)
    for i in range(n): k = kinds[i % len(kinds)]; f = float(np.exp(U(np.log(55), np.log(900)))); A = np.broadcast_to(k(f), (len(T), H)) * (h * f < 14000); X.append(dict(name=k.__name__, f=f, A=np.array(A) / A.max()))
    return X
def learn(): X = instruments(); print(len(X), 'instruments out of formulas'); W = SC.learn(X, SC.STAGES, len(SC.SLOTS)); W /= np.linalg.norm(W * SC.WT, axis=1, keepdims=True); np.savez_compressed(WAVES, W=W.astype(np.float32), ph=SC.phases(W).astype(np.float32)); print('saved', WAVES)
def build(): d = np.load(WAVES); print('build_rom/B_sam_free.bin  md5', SC.image(d['W'].astype(float), d['ph'].astype(float), OUT))
if __name__ == '__main__':
    if 'learn' in sys.argv: learn()
    if 'build' in sys.argv or 'learn' in sys.argv: build()
    if len(sys.argv) < 2: print(__doc__)
