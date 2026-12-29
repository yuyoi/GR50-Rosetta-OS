"""Drop in a sample, get SAM. A page on this PC: http://127.0.0.1:8060     start: "SAM Drop.bat" (or python tools/sam_drop.py)
Makes one normal patch + one normal tone out of any sound file, for the SAM chip that is in the B socket. Nothing is sent to the GR-50 before the button is pressed.
Places: I-41 to I-48 with the tones i-1 to i-8. What was there is saved first (backups/from_unit/before_sam_drop.syx) and can be put back from the page."""
import os, sys, json, time, threading, io, re, tempfile, webbrowser, urllib.parse; H0 = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H0); sys.dont_write_bytecode = True; os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
import numpy as np, sam_drop_fit as D, patch_lab as PL, gr50_net as g; from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler; from multiprocessing import Pool
g.U = os.environ.get('SAM_UNIT', g.U); PORT = int(os.environ.get('SAM_PORT', 8060)); R = os.path.join(H0, '..'); BK = os.environ.get('SAM_BACKUP') or os.path.join(R, 'backups', 'from_unit', 'before_sam_drop.syx'); KEEP = os.path.join(R, 'patches', 'sam_drop'); OPEN = (35, 42, 47, 52, 56, 61); N = lambda *a: g.num(a); SR = D.SR
NOTE = lambda k: ('C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B')[k % 12] + str(k // 12 - 1); ALL = {}; FIT, UNIT = threading.Lock(), threading.Lock(); POOL = None
tone_at = lambda n: N(8, 0, 0) + 256 * n; patch_at = lambda n: N(0x51, 0, 0) + 188 * (24 + n); safe = lambda s, k: (re.sub(r'[^ -~]', '', s).strip() or 'SAM')[:k]
def levels(t, shift):                                         # level of every string: all strings even, chord as loud as our other patches
    db = lambda v: 20 * np.log10(v + 1e-9); y = [D.render(t, k + shift, 40000, 44000, 100) for k in OPEN]; r = np.array([np.sqrt((v[400:20000] ** 2).mean()) for v in y]) + 1e-6; q = np.minimum(1, (np.median(r) / r) ** .8); ch = sum(v * a for v, a in zip(y, q)); q = q * min(10 ** (6 / 20) / abs(ch).max(), 10 ** (-5 / 20) / (np.sqrt((ch[400:20000] ** 2).mean()) + 1e-6)); return [100 if v >= 1 else int(np.argmin(abs(PL.LV[1:] * -.376 - db(v))) + 1) for v in q]
def frames(e, n, shift, name, tail):                          # -> [(place, bytes)] of the tone and the patch. tail = the last 48 bytes of the patch that was there, they stay as they are
    t = bytearray(e['r']['tone']); t[:10] = safe(name, 10).ljust(10).encode()
    for p in range(4): t[14 + 58 * p + 42] = 64               # pick harder = louder
    lev = levels(bytes(t), shift); q = safe(name, 16).ljust(16).encode() + bytes((1, 4, 3, 2))
    for s in range(5, -1, -1): q += bytes((0, 0, 3, n, lev[s], 7, 24 + shift, 50, 0, 0, 1)) + bytes((2, 63, 100, 7, 24, 50, 0, 0, 1))
    a = patch_at(n); q += tail; assert len(q) == 188 and max(q) < 128 and len(t) == 246; return [(tone_at(n), bytes(t[:128])), (tone_at(n) + 128, bytes(t[128:])), (a, q[:94]), (a + 94, q[94:])]
SIZES = lambda n: [(tone_at(n), 128), (tone_at(n) + 128, 118), (patch_at(n), 94), (patch_at(n) + 94, 94)]
saved = lambda: {a: d for a, d in g.places(BK)} if os.path.exists(BK) else {}
def put(e, n, shift, name):
    have = saved(); miss = [q for q in SIZES(n) if q[0] not in have]
    if miss:
        r = g.ask(miss)
        if any(q not in r for q in miss): raise ValueError('I could not read what is in that place, so I wrote nothing. Is the GR-50 on?')
        os.makedirs(os.path.dirname(BK), exist_ok=True); f = open(BK, 'ab'); f.write(b''.join(g.frame(0x12, g.tri(a) + r[a, c]) for a, c in miss)); f.close()
    want = frames(e, n, shift, name, saved()[patch_at(n) + 94][46:]); os.makedirs(KEEP, exist_ok=True); open(os.path.join(KEEP, re.sub(r'[^A-Za-z0-9 _-]', '_', safe(name, 16)) + '.syx'), 'wb').write(b''.join(g.frame(0x12, g.tri(a) + d) for a, d in want))
    if not g.write(want): raise ValueError('It did not come over right. Press the button again.')
    return g.choose(24 + n)
def back(n):
    have = saved(); w = [(a, have[a]) for a, _ in SIZES(n) if a in have]
    if len(w) != 4: raise ValueError('nothing of mine is in that place')
    if not g.write(w): raise ValueError('It did not come over right. Press the button again.')
    return g.choose(24 + n)
def names():
    r = g.ask([(patch_at(n), 16) for n in range(8)]); have = saved(); return [dict(n=n, at='I-%d%d' % (4 + (n // 8) + 0, n % 8 + 1), name=(r.get((patch_at(n), 16)) or b'?').decode('ascii', 'replace').strip(), saved=patch_at(n) in have) for n in range(8)]
def info(e): r = e['r']; return dict(note=NOTE(r['key']) if r['pitched'] else None, key=r['key'], once=r['once'], db=round(r['db'], 1), secs=round(r['secs'], 2), took=e['took'], shift=e['shift'], a=e['a'], b=e['b'], v=e['v'])
def fit(e, a, b, once=None):
    a, b = max(0, int(a)), min(len(e['x']), int(b)); b = min(b, a + int(D.MAXS * SR))
    if b - a < 1280 or abs(e['x'][a:b]).max() < 1e-3: raise ValueError('that piece is too short or silent')
    if once is None and b < len(e['x']) - SR // 20 and b - a < 1.2 * SR: once = True      # a short sound that stops inside the file ends by itself on the guitar too
    with FIT: t = time.time(); r = D.make(e['x'][a:b], 'SAM', once, mp=lambda f, j: POOL.map(f, j, chunksize=1))
    e.update(r=r, a=a, b=b, took=round(time.time() - t, 1), v=e.get('v', 0) + 1, shift=int(np.clip(12 * round((r['key'] - 60) / 12), 0, 24)) if r['pitched'] and r['key'] > 72 else 0); return info(e)
def wav(y): import wave; b = io.BytesIO(); w = wave.open(b, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); y = np.asarray(y); w.writeframes((y / max(1e-9, abs(y).max()) * .8 * 32767).astype('<i2').tobytes()); w.close(); return b.getvalue()
def strings(e, shift):                                        # the six open strings (drop B), then a small line
    r = e['r']; ln = min(.6, max(.28, r['secs'])) if r['once'] else .45; k_ = [*OPEN, 59, 56, 52, 47]; st = int(ln * SR); y = np.zeros(st * len(k_) + 24000)
    for i, k in enumerate(k_): z = D.render(r['tone'], k + shift, st, st + 6000, 100); y[i * st:i * st + len(z)] += z
    return y
class Web(BaseHTTPRequestHandler):
    def log_message(s, *a): pass
    def out(s, code, b, kind='application/json'):
        b = b if isinstance(b, bytes) else json.dumps(b).encode(); s.send_response(code); s.send_header('Content-Type', kind); s.send_header('Content-Length', str(len(b))); s.send_header('Cache-Control', 'no-store'); s.end_headers(); s.wfile.write(b)
    def mine(s): return s.headers.get('Host', '') in ('127.0.0.1:%d' % PORT, 'localhost:%d' % PORT)
    def do_GET(s):
        if not s.mine(): return s.out(403, {})
        u = urllib.parse.urlparse(s.path); q = dict(urllib.parse.parse_qsl(u.query)); p = u.path.strip('/').split('/')
        try:
            if u.path == '/': return s.out(200, open(os.path.join(H0, 'sam_drop.html'), 'rb').read(), 'text/html; charset=utf-8')
            if p[0] == 'places':
                with UNIT: return s.out(200, names())
            if p[0] == 'wav': e = ALL[p[1]]; y = dict(orig=lambda: e['x'][e['a']:e['b']], sam=lambda: e['r']['sam'], strings=lambda: strings(e, int(q.get('shift', 0))))[p[2]](); return s.out(200, wav(y), 'audio/wav')
            s.out(404, {})
        except (OSError, TimeoutError): s.out(500, dict(error='The GR-50 does not answer over Wi-Fi. Is it on?'))
        except KeyError: s.out(404, dict(error='drop the file again'))
    def do_POST(s):
        n = int(s.headers.get('Content-Length', 0))
        if not s.mine() or s.headers.get('X-SAM') != '1' or n > 80 << 20: return s.out(403, {})
        body = s.rfile.read(n); u = urllib.parse.urlparse(s.path); q = dict(urllib.parse.parse_qsl(u.query))
        try:
            if u.path == '/load':
                fd, f = tempfile.mkstemp(suffix='.bin'); os.write(fd, body); os.close(fd)
                try: x, cl = D.clean(D.load(f))
                finally: os.unlink(f)
                ev = D.events(x); i = max(range(len(ev)), key=lambda j: (x[ev[j][0]:ev[j][1]] ** 2).sum()); k = str(time.time_ns()); e = dict(x=x); r = fit(e, *ev[i]); ALL[k] = e
                while len(ALL) > 6: ALL.pop(next(iter(ALL)))
                m = max(1, len(x) // 900); pk = abs(x[:len(x) // m * m].reshape(-1, m)).max(1); return s.out(200, dict(id=k, n=len(x), sr=SR, cleaned=cl, events=[list(map(int, v)) for v in ev], peaks=[round(float(v), 3) for v in pk], **r))
            j = json.loads(body or b'{}')
            if u.path == '/make': e = ALL[j['id']]; return s.out(200, fit(e, j['a'], j['b'], j.get('once')))
            pl = int(j['place']); assert 0 <= pl < 8
            if u.path == '/put': e = ALL[j['id']]; sh = int(j['shift']); assert sh in (-24, -12, 0, 12, 24)
            if u.path in ('/put', '/back'):
                with UNIT: ok = put(e, pl, sh, str(j.get('name', 'SAM'))) if u.path == '/put' else back(pl); return s.out(200, dict(chosen=bool(ok), places=names()))
            s.out(404, {})
        except ValueError as x_: s.out(400, dict(error=str(x_)))
        except (OSError, TimeoutError): s.out(500, dict(error='The GR-50 does not answer over Wi-Fi. Is it on?'))
        except (KeyError, AssertionError): s.out(400, dict(error='drop the file again'))
if __name__ == '__main__':
    try: srv = ThreadingHTTPServer(('127.0.0.1', PORT), Web)
    except OSError: print('It is already running: http://127.0.0.1:%d' % PORT); webbrowser.open('http://127.0.0.1:%d' % PORT); raise SystemExit
    POOL = Pool(6); POOL.map(abs, range(6)); print('SAM Drop: http://127.0.0.1:%d     (close this window to stop it)' % PORT, flush=True)
    if 'quiet' not in sys.argv: webbrowser.open('http://127.0.0.1:%d' % PORT)
    try: srv.serve_forever()
    except KeyboardInterrupt: pass
