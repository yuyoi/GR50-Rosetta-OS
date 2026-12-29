"""The new panel firmware and the GR-50 together on the PC: the real C++ of firmware/gr50_panel_next (built for the PC) talks MIDI with the real OS in the CPU emulator (unit.py).
  python tools/sim/gr50_sim.py [port] [0.6 | 0.7 | 0.8 | stock]        then open http://127.0.0.1:8050      Ctrl+C stops it
Same page, same drawing code for the colour screen (/screen.bmp). Extra, only here: http://127.0.0.1:8050/box = the GR-50's front buttons and six strings to pluck.
Only 127.0.0.1, no real MIDI, no sound. There are no waves in the emulator, so what it SOUNDS like can not be judged here. MIDI runs at the real 31250 baud, no lost bytes in the wires."""
import ctypes as C, http.server, itertools, os, re, shutil, subprocess, sys, tempfile, threading, time, urllib.parse
HERE = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path.insert(0, HERE)
from unit import *
FW = os.path.join(ROOT, "firmware", "gr50_panel_next"); TX = C.CFUNCTYPE(None, C.POINTER(C.c_uint8), C.c_uint32)
def build(fw=FW):
    """the ESP code as a DLL. The firmware folder is copied and the PC's stand-ins (tools/sim/host) laid over it"""
    os.makedirs(TMP, exist_ok=True); host = os.path.join(HERE, "host"); files = [os.path.join(d, f) for d in (fw, host) for f in os.listdir(d) if os.path.isfile(os.path.join(d, f))]
    k = hashlib.md5(b"".join(open(f, "rb").read() for f in sorted(files))).hexdigest()[:10]; dll = os.path.join(TMP, "esp-%s.dll" % k)
    if os.path.exists(dll): return dll
    src = os.path.join(TMP, "src%d" % os.getpid()); shutil.rmtree(src, ignore_errors=True); shutil.copytree(fw, src); shutil.copytree(host, src, dirs_exist_ok=True)
    lg = os.path.expanduser(r"~\Documents\Arduino\libraries\LovyanGFX\src"); inc = ["-w", "-D_CRT_SECURE_NO_WARNINGS", "-DLGFX_SDL", "-DLGFX_USE_V1", "-I", src, "-isystem", lg]; U = os.path.join(lg, "lgfx", "utility"); objs = []; jobs = []
    for f in [os.path.join(src, "lgfx_pc.cpp")] + [os.path.join(U, x) for x in os.listdir(U) if x.endswith(".c")]:      # the drawing library, once
        o = os.path.join(TMP, os.path.basename(f) + ".obj"); objs.append(o)
        if not os.path.exists(o): jobs.append((o, subprocess.Popen([CLANG if f.endswith("cpp") else CLANG.replace("clang++", "clang")] + (["-std=c++20"] if f.endswith("cpp") else []) + ["-O1", "-c", *inc, f, "-o", o + str(os.getpid())], stderr=subprocess.PIPE, text=True)))
    for o, j in jobs:
        e = j.communicate()[1]
        if j.returncode: raise SystemExit(e[:4000])
        os.replace(o + str(os.getpid()), o)
    t = dll + str(os.getpid()) + ".dll"; r = subprocess.run([CLANG, "-std=c++20", "-O1", "-shared", *inc, os.path.join(src, "host.cpp"), *objs, "-o", t, "-Wl,/force:unresolved", "-Wl,/errorlimit:0"], capture_output=True, text=True)
    lost = [l for l in r.stderr.splitlines() if "undefined symbol" in l and not re.search("lgfx_(font|efont)_", l)]; shutil.rmtree(src, ignore_errors=True)
    if r.returncode or lost: raise SystemExit("\n".join(lost) or r.stderr[:6000])
    try: os.replace(t, dll)
    except PermissionError: assert os.path.exists(dll)                  # another process was first and is using it
    return dll
class Panel:
    """one ESP wired to one emulated GR-50. A new Panel on the same folder = the ESP was switched off and on"""
    def __init__(s, unit, folder, dll=None):
        os.makedirs(folder, exist_ok=True); s.u = unit; s.d = own(dll or build()); s.sent = bytearray(); s.d.h_type.restype = s.d.h_disp.restype = C.c_char_p; s.d.h_body.argtypes = [C.POINTER(C.c_void_p)]
        s.clock = C.c_uint32.in_dll(s.d, "h_ms"); s._t = TX(s.tx); s.log = []; unit.tx(); s.d.h_setup(folder.encode(), s._t)
    def tx(s, p, n): b = bytes(p[:n]); s.sent += b; s.log.append((s.clock.value, b)); s.u.midi(b)
    def run(s, ms):
        for _ in range(int(ms)):
            s.u.run(1); s.clock.value += 1; b = s.u.tx()
            if b: s.d.h_rx(b, len(b))
            s.d.h_loop()
    def req(me, path_, post=0, file=None, head=True, **a):
        u = urllib.parse.urlparse(path_); a = {**{k: v[0] for k, v in urllib.parse.parse_qs(u.query, keep_blank_values=True).items()}, **a}; me.d.h_arg(None, None)
        for k, v in a.items(): me.d.h_arg(k.encode(), str(v).encode())
        if post and head: me.d.h_head(b"X-Rosetta", b"1")
        b = file[1] if file else None; c = me.d.h_req(u.path.encode(), post, file[0].encode() if file else None, b, len(b or b"")); p = C.c_void_p(); n = me.d.h_body(C.byref(p)); return c, C.string_at(p, n) if n else b""
    def out(s):
        """the messages the ESP sent since the last call: [(ms, bytes)] with sign-of-life stuff left out"""
        b = bytes(s.sent); s.sent.clear(); return split(b), [x for x in re.sub(rb"\xf0[^\xf7]*\xf7", b"", b)]
def pluck(f, secs=3.0, sr=48000):
    """a made-up plucked string for the emulator's inputs: 8 overtones that die at different speeds"""
    import numpy as np; t = np.arange(int(secs * sr)) / sr; x = sum(np.sin(2 * np.pi * f * k * t * (1 + .00004 * k * k) + k) * np.exp(-t * (.7 + .5 * k)) / k ** 1.1 for k in range(1, 9)); return (x / abs(x).max()).astype(np.float32)
OPEN = {1: 61, 2: 56, 3: 52, 4: 47, 5: 42, 6: 35}                     # drop B
hz = lambda n: 440 * 2 ** ((n - 69) / 12)
BOX = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width"><title>The simulated GR-50</title><style>body{font:16px system-ui;background:#222;color:#eee;max-width:560px;margin:auto;padding:10px}button{font:inherit;padding:12px 8px;margin:3px;background:#444;color:#fff;border:0;border-radius:5px}pre{font:700 28px monospace;background:#9b3;color:#120;padding:8px;border-radius:4px}img{width:100%}</style>
<h3>The simulated GR-50 (not real)</h3><pre id=l></pre><img id=s><div id=k></div><p>Pluck (cents off: <input id=c value=0 size=4>, fret <input id=f value=0 size=2>)</p><div id=p></div><p><a style=color:#8cf href=/>The phone page</a></p>
<script>const K='EXT COM WRITE PGDN PGUP ENTER PLAY STRUP AUP BUP VUP INT CHAIN STRDN ADN BDN VDN SYSTEM'.split(' ');k.innerHTML=K.map(x=>`<button onclick="fetch('/box/key?k=${x}')">${x}</button>`).join('');p.innerHTML=[6,5,4,3,2,1].map(x=>`<button onclick="fetch('/box/pluck?s=${x}&c='+c.value+'&f='+f.value)">String ${x}</button>`).join('')+`<button onclick="fetch('/box/pluck?s=0&c='+c.value+'&f='+f.value)">All</button>`;setInterval(async()=>{l.textContent=await(await fetch('/box/lcd')).text();s.src='/screen.bmp?'+Date.now()},300)</script>"""
def serve(port=8050, rom="0.6", folder=None, speed=1.0):
    """returns (server, panel, lock). The two machines run in their own thread at real speed (speed times)"""
    folder = folder or os.path.join(TMP, "disk"); u = Unit(rom); u.midi(b"\xc0\x3f"); pan = Panel(u, folder); lock = threading.RLock(); stop = threading.Event()
    class H(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        def box(s, u, a):
            if u.path == "/box": return 200, BOX.encode(), "text/html"
            with lock:
                if u.path == "/box/key":
                    for n in a["k"].split(): pan.u.d.e_key(*Unit.KEYS[n], 1); pan.run(60); pan.u.d.e_key(*Unit.KEYS[n], 0); pan.run(60)
                elif u.path == "/box/pluck":
                    k = int(a["s"])
                    for q in ([k] if k else range(1, 7)): pan.u.string(q, pluck(hz(OPEN[q] + int(a.get("f") or 0) + float(a.get("c") or 0) / 100)), float(a.get("g") or .4))
                elif u.path == "/box/run": pan.run(int(a["ms"]))
                t = pan.u.lcd()
            return 200, "\n".join("".join(c if 31 < ord(c) < 127 else "#" for c in l) for l in t).encode(), "text/plain"
        def go(s, post):
            u = urllib.parse.urlparse(s.path); a = {k: v[0] for k, v in urllib.parse.parse_qs(u.query, keep_blank_values=True).items()}; b = s.rfile.read(int(s.headers.get("Content-Length") or 0)); f = None; d = None
            if u.path.startswith("/box"): c, o, t = s.box(u, a)
            else:
                if b and "multipart" in (s.headers.get("Content-Type") or ""):
                    import email.parser, email.policy
                    m = email.parser.BytesParser(policy=email.policy.HTTP).parsebytes(b"Content-Type: " + s.headers["Content-Type"].encode() + b"\r\n\r\n" + b); q = next(m.iter_parts()); f = (q.get_filename() or "x", q.get_payload(decode=True))
                with lock: c, o = pan.req(s.path, post, f, s.headers.get("X-Rosetta") == "1"); t, d = pan.d.h_type().decode(), pan.d.h_disp().decode()
            s.send_response(c); s.send_header("Content-Type", t); s.send_header("Content-Length", str(len(o))); s.send_header("Cache-Control", "no-store")
            if d: s.send_header("Content-Disposition", d)
            s.end_headers(); s.wfile.write(o)
        def do_GET(s): s.go(0)
        def do_POST(s): s.go(1)
        def log_message(s, *a): pass
    class Srv(http.server.ThreadingHTTPServer): daemon_threads = True; allow_reuse_address = False
    h = Srv(("127.0.0.1", port), H); threading.Thread(target=h.serve_forever, daemon=True).start()
    def machine():
        t = time.perf_counter()
        while not stop.is_set():
            now = time.perf_counter(); n = min(60, int((now - t) * 1000 * speed)); t = now if n >= 60 else t + n / 1000 / speed
            if n:
                with lock: pan.run(n)
            time.sleep(.004)
    threading.Thread(target=machine, daemon=True).start(); h.stop_all = lambda: (stop.set(), h.shutdown(), h.server_close()); return h, pan, lock
if __name__ == "__main__":
    tidy(); port = int(sys.argv[1]) if len(sys.argv) > 1 else 8050; rom = sys.argv[2] if len(sys.argv) > 2 else "0.6"; print("starting (the first time takes half a minute)", flush=True); h, _, _ = serve(port, rom)
    print("phone page: http://127.0.0.1:%d    the simulated front panel and strings: http://127.0.0.1:%d/box    OS %s" % (port, port, rom), flush=True)
    try:
        while True: time.sleep(1)
    except KeyboardInterrupt: h.stop_all()
