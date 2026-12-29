"""Every button of the SAM Drop page in a real Chrome (no window), against the simulated GR-50. The real unit is not touched.   python tools/sim/click_sam_drop.py FILE [OUT.png]"""
import os, sys, subprocess, time, json, urllib.request, tempfile, shutil; HERE = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..')); SND = os.path.abspath(sys.argv[1]); PNG = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else None; sys.argv = sys.argv[:1]
from gr50_sim import serve; from chrome import Page; import gr50_net as g
SIM, PORT = 8157, 8161; tmp = tempfile.mkdtemp(prefix='samdrop_'); bk = os.path.join(tmp, 'before.syx'); bad = 0
def ok(n, c, x=''):
    global bad; bad += not c; print(('ok   ' if c else 'FAIL ') + n, x, flush=True)
srv, pan, lock = serve(SIM, '0.6'); g.U = 'http://127.0.0.1:%d' % SIM; p = None; pg = None
try:
    p = subprocess.Popen([sys.executable, os.path.join(HERE, '..', 'sam_drop.py'), 'quiet'], env=dict(os.environ, SAM_UNIT=g.U, SAM_PORT=str(PORT), SAM_BACKUP=bk, PYTHONDONTWRITEBYTECODE='1'), stdout=subprocess.PIPE, text=True); print(p.stdout.readline().strip(), flush=True); U = 'http://127.0.0.1:%d' % PORT; pg = Page(U, 820, 1100); wait = lambda c, t=25: next((True for _ in range(int(t * 10)) if pg.js(c) or time.sleep(.1)), False); T, P = g.num((8, 0, 0)), g.num((0x51, 0, 0)) + 188 * 24; rd = lambda: g.ask([(T, 128), (T + 128, 118), (P, 94), (P + 94, 94), (T + 256, 128), (P + 188, 94)])
    ok('places are read', wait("document.querySelectorAll('#place option').length==8"), pg.js("document.querySelector('#where').textContent")); old = rd(); r = pg.cmd('DOM.getDocument'); nid = pg.cmd('DOM.querySelector', nodeId=r['root']['nodeId'], selector='#file')['nodeId']; t = time.time(); pg.cmd('DOM.setFileInputFiles', nodeId=nid, files=[SND]); ok('file makes a sound', wait("F&&!busy"), '%.1f s | ' % (time.time() - t) + str(pg.js("document.querySelector('#facts').textContent")) + ' | ' + str(pg.js("document.querySelector('#say').textContent")))
    pg.js("window.played=[];HTMLMediaElement.prototype.play=function(){played.push(this.src);return Promise.resolve()}"); [pg.click(b) for b in ('#pO', '#pS', '#pG')]; src = pg.js('played')
    for s in src: b = urllib.request.urlopen(s, timeout=20).read(); ok('sound ' + s.split('/')[-1].split('?')[0], b[:4] == b'RIFF' and len(b) > 5000, '%d bytes' % len(b))
    was = pg.js('F.once'); pg.click('#hold' if was else '#once'); ok('ends by itself / rings', wait('!busy') and pg.js('F.once') != was); a0 = pg.js('[F.a,F.b]'); pg.drag('#cv', .3, .5); ok('drag another piece', wait('!busy') and pg.js('[F.a,F.b]') != a0, str(pg.js('[F.a/F.sr,F.b/F.sr]')) + ' ' + str(pg.js("document.querySelector('#say').textContent")))
    if pg.js('F.events.length') > 1: a0 = pg.js('[F.a,F.b]'); pg.js("window.e0=F.events[1]"); f = pg.js('(e0[0]+e0[1])/2/F.n'); r = pg.where('#cv'); X = r['l'] + f * r['w']; [pg.cmd('Input.dispatchMouseEvent', type=t, x=X, y=r['y'], button='left', clickCount=1) for t in ('mousePressed', 'mouseReleased')]; time.sleep(.3); wait('!busy'); ok('click one sound', pg.js('F.a==e0[0]||F.b==e0[1]'), str(pg.js('[F.a/F.sr,F.b/F.sr]')))
    pg.js("document.querySelector('#nm').value='';document.querySelector('#nm').focus()"); pg.type('My Gull'); ok('nothing sent so far', rd() == old); pg.click('#put'); ok('put on the guitar', wait('!busy', 40), pg.js("document.querySelector('#say').textContent")); new = rd(); ok('tone + patch are in', new[P, 94][:16] == b'My Gull         ' and new[T, 128][:10] == b'My Gull   ', str(new[P, 94][:16])); ok('neighbours untouched', all(new[k] == old[k] for k in ((T + 256, 128), (P + 188, 94)))); s = json.loads(urllib.request.urlopen(g.U + '/s').read())['a']; ok('GR-50 shows I-41', s.replace('*', '-').endswith('I-41'), s)
    if PNG: pg.shot(PNG, True)
    pg.click('#put'); wait('!busy', 40); pg.click('#back'); ok('put back', wait('!busy', 40), pg.js("document.querySelector('#say').textContent")); ok('exactly as before', rd() == old)
    q = urllib.request.Request(U + '/put', data=b'{}')
    try: urllib.request.urlopen(q); c = 200
    except urllib.error.HTTPError as e: c = e.code
    ok('post without the page is refused', c == 403, str(c)); ok('no errors in the page', not pg.errors, str(pg.errors[:3]))
finally:
    if pg: pg.close()
    if p: subprocess.run(['taskkill', '/T', '/F', '/PID', str(p.pid)], capture_output=True)
    srv.stop_all(); shutil.rmtree(tmp, ignore_errors=True); print('ALL OK' if not bad else '%d WRONG' % bad, flush=True)
    os._exit(bool(bad))
