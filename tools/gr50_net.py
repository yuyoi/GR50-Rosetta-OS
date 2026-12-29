"""Save, load and check the GR-50's memory through the ESP, over Wi-Fi.
   python -I tools/gr50_net.py save  LIKE.syx OUT.syx     read every place that LIKE.syx would write, keep it as OUT.syx
   python -I tools/gr50_net.py load  IN.syx               send it
   python -I tools/gr50_net.py check IN.syx               read back and compare"""
import sys, time, json, urllib.request, urllib.error, uuid
U = 'http://gr50.local'
def get(p):
    for k in range(5):
        try: return urllib.request.urlopen(U + p, timeout=4).read()
        except Exception:
            if k == 4: raise
            time.sleep(.3)
def post(b, gap=60):
    m = uuid.uuid4().hex; body = (f'--{m}\r\nContent-Disposition: form-data; name="f"; filename="a.syx"\r\nContent-Type: application/octet-stream\r\n\r\n').encode() + b + f'\r\n--{m}--\r\n'.encode()
    q = urllib.request.Request(f'{U}/midi?gap={gap}', data=body, headers={'X-Rosetta': '1', 'Content-Type': f'multipart/form-data; boundary={m}'})
    for k in range(60):                                                   # 409 = the ESP is still sending the last one: wait and try again
        try: return urllib.request.urlopen(q, timeout=10).read().decode()
        except urllib.error.HTTPError as e:
            if e.code != 409 or k == 59: raise
            time.sleep(.1)
def split(b):
    o, i = [], 0
    while (i := b.find(b'\xf0', i)) >= 0:
        j = b.find(b'\xf7', i)
        if j < 0: break
        o.append(b[i:j + 1]); i = j + 1
    return o
num = lambda a: a[0] << 14 | a[1] << 7 | a[2]
tri = lambda n: bytes((n >> 14 & 127, n >> 7 & 127, n & 127))
def dt1(m): return (num(m[5:8]), m[8:-2]) if len(m) > 10 and m[1] == 0x41 and m[3] == 0x16 and m[4] == 0x12 and sum(m[5:-1]) % 128 == 0 else None
def frame(cmd, body): return bytes((0xF0, 0x41, 0x10, 0x16, cmd)) + body + bytes((-sum(body) & 127, 0xF7))
def places(f): return [x for x in map(dt1, split(open(f, 'rb').read())) if x]
def ask(todo, batch=8):                                                # {(place, size): bytes}; several questions in one go, what is missing is asked again on its own
    done, left = {}, list(todo)
    for go in range(5):
        for k in range(0, len(left), n := batch if go == 0 else 1):
            part = left[k:k + n]; start = json.loads(get('/midi'))['rx']; post(b''.join(frame(0x11, tri(a) + tri(c)) for a, c in part), 240); got = {}; t = time.time()
            while time.time() - t < .6 + .26 * len(part):
                h = get(f'/rx?from={start}').decode().split('\n', 1)[1].strip()
                for x in map(dt1, split(bytes.fromhex(h))):
                    if x: got.update({x[0] + i: v for i, v in enumerate(x[1])})
                if all(a + i in got for a, c in part for i in range(c)): break
                time.sleep(.08)
            time.sleep(.12)                                           # it ignores a question that comes right after its last answer
            for a, c in part:
                if all(a + i in got for i in range(c)): done[a, c] = bytes(got[a + i] for i in range(c))
        left = [x for x in left if x not in done]
        if not left: break
        time.sleep(.15)
    return done
def blocks(f): return [(a, bytes(d)) for a, d in places(f)]
def same(want): r = ask([(a, len(d)) for a, d in want]); return [(a, d) for a, d in want if r.get((a, len(d))) != d]
def write(want):
    bad = want
    for go in range(4):
        for k in range(0, len(bad), 3): b = bad[k:k + 3]; post(b''.join(frame(0x12, tri(a) + d) for a, d in b), 70); time.sleep(.15 + sum(len(d) + 10 for _, d in b) * .00032 + .075 * len(b))
        time.sleep(.3); bad = same(bad)
        if not bad: return True
    print('NOT RIGHT in', len(bad), 'places'); return False
def choose(n, secs=12):                                       # asks until the screen of the GR-50 shows the patch. The panel says "not yet" (409) right after power on, and waits while strings ring
    want = 'I-%d%d' % (n // 8 + 1, n % 8 + 1); t = time.time(); asked = 0
    while time.time() - t < secs:
        try:
            if json.loads(urllib.request.urlopen(U + '/s', timeout=3).read())['a'].replace('*', '-').endswith(want): return print('on the screen:', want) or True
            if time.time() - asked > 3: urllib.request.urlopen(urllib.request.Request(f'{U}/pc?n={n}', data=b'', headers={'X-Rosetta': '1'}), timeout=5).read(); asked = time.time()
        except OSError: pass
        time.sleep(.3)
    print('the patches are in, but', want, 'did not come up by itself: pick it on the GR-50'); return False
def main():
    what, f = sys.argv[1:3]; p = places(f); print(len(p), 'places,', sum(len(d) for _, d in p), 'bytes of data', flush=True)
    if what == 'load':
        print(post(open(f, 'rb').read(), 60)); t = time.time()
        while True:
            s = json.loads(get('/midi'))
            if s['sent'] >= s['of']: break
            time.sleep(1)
        print('sent', s['sent'], 'of', s['of'], f'in {time.time() - t:.0f} s'); return
    out, bad, lost = [], [], []; t = time.time(); have = ask([(a, len(d)) for a, d in p]); print(f'read in {time.time() - t:.0f} s', flush=True)
    for at, d in p:
        r = have.get((at, len(d)))
        if r is None: lost.append(tri(at).hex(' ')); continue
        out.append(frame(0x12, tri(at) + r))
        if r != d: bad.append((tri(at).hex(' '), sum(a != b for a, b in zip(r, d))))
    if what == 'save': open(sys.argv[3], 'wb').write(b''.join(out)); print('saved', len(out), 'of', len(p), 'places')
    else: print('identical', len(p) - len(bad) - len(lost), 'of', len(p)); print('different', bad[:20])
    print('no answer', lost[:20])
if __name__ == '__main__': main()
