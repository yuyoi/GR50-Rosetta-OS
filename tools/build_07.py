"""DO NOT BURN 0.7: its string meter makes the GR-50 miss MIDI bytes. build_08.py puts that right and needs this file.
OS 0.7 = 0.6 + the FAST LANE for new picks.   python -I tools/build_07.py   -> build_rom/os_0.7/gr50_rosetta_merged.bin (+ A_EVEN, B_ODD)
Why (tools/emu/budget.py): the OS looks for new picks once per main loop. One string alone = 1.4 ms per loop, six strings ringing = 8 to 11 ms, because about 30 voices are updated one after the other (0x6EB2).
Fast lane: between two voices the OS looks if a string has a pick waiting AND a new half wave. If so: Roland's own start test for that string, and the voice starts at once.
  gate (bank 2)  the look, 3 instructions when nothing waits. Then FL, period -> pitch (15A9), level -> velocity (1605), Roland's start (5FC9 + 5FE6)
  FL   (bank 3)  Roland's test + note on for the waiting string. Only if the string is silent, and its old note is finished everywhere (C340 = MIDI OUT saw the end, V = the voices were let go)
  V    (RAM)     "this string sounded when the voice starter last looked". Roland used C340 for that; an own copy keeps the main loop from starting the same note twice, and a note that ends early is still let go
The screen copy (M) moves from bank 3 to bank 7 to make room. Roland's test pulse on CPU pin 28 (not connected) is gone.
STRING METER (JSW's idea: let the firmware measure the strings instead of a breakout box). The CPU measures how loud every string is all the time, also when it plays no note.
  ESP -> GR-50   F9                            "send it": about 2 seconds of it, then it stops by itself. Only works after an FD, so nothing else can switch it on. The screen text waits meanwhile
  GR-50 -> ESP   F0 7D 51 (low high ring) x 6 F7   string 1 first. low + 32 * high = 0-1023, Roland's own last reading (C1B4). ring = C22C, changes when the string gave a new half wave, so an old reading can be told from a new one"""
import os, sys, hashlib; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_rosetta as R; w = R.w; MD5 = R.MD5
OUT = os.path.join(R.OUT, "os_0.7"); VERSION = b"Rosetta 0.7/1.10"; V = 0xF7F6; GATE, FLD, M7 = 0xBF86, 0xBEF6, 0xBCBC; MET = 0xF7F3
def build(loose=3, add=64):
    stock, r06, parts = R.build(); rom = bytearray(r06); old = R.Asm
    def put(at, was, new):
        assert was.fits(rom[at:at + len(new)]) if isinstance(was, MD5) else len(was) == len(new) and rom[at:at + len(was)] == bytes(was), "other bytes at %05x" % at; rom[at:at + len(new)] = bytes(new)
    R.Asm = type("A7", (old,), {"__init__": lambda s, org: old.__init__(s, M7 if org == 0xBEF6 else org)}); h, m, t, r, *_ = R.code(); R.Asm = old
    n = len(m.done()); at = 7 * 0x4000 + M7 - 0x8000; assert all(rom[i & ~1] == rom[i | 1] for i in range(at, at + n)); rom[at:at + n] = m.done()        # screen copy -> bank 7
    b = bytearray(t.done()); assert b[:3] == bytes([0xB1, 3, 0x6C]); b[1] = 7; assert b[8] == 0xEF; P = M7 + n; b[9:11] = bytes(w((P - (t.org + 11)) & 0xFFFF)); rom[t.org:t.org + len(b)] = b
    # P: the string meter, in front of the screen copy
    g = old(P); g(0x38, 0x5A, 1)(0xF0)(0xB3, 1, *w(R.REQ), 0x1C)(0x99, 0xF9, 0x1C); g.j8([0xD7], "a"); g(0xC7, 1, *w(MET), 0x1C)(0xC7, 1, *w(R.REQ), 0); g.label("a")
    g(0xB3, 1, *w(MET), 0x1C)(0x98, 0, 0x1C); g.j8([0xDF], "m"); g(0x9B, 1, *w(R.EN), 0); g.j8([0xDF], "m"); g(0x15, 0x1C)(0xC7, 1, *w(MET), 0x1C)(0xFA)
    for c in (0xF0, 0x7D, 0x51): g(0xB1, c, 0x1C); g.far(0xEF, R.PUT)
    g(0x01, 0x20); g.label("s"); g(0xA3, 0x21, *w(0xC1B4), 0x1C)(0x08, 6, 0x1C)(0x71, 0x1F, 0x1C); g.far(0xEF, R.PUT); g(0xB3, 0x21, *w(0xC1B5), 0x1C)(0x18, 3, 0x1C); g.far(0xEF, R.PUT)
    g(0xA0, 0x20, 0x1C)(0x08, 1, 0x1C)(0xB3, 0x1D, *w(0xC22C), 0x1C)(0x71, 0x7F, 0x1C); g.far(0xEF, R.PUT); g(0x07, 0x20, 0x07, 0x20)(0x89, 12, 0, 0x20); g.j8([0xD7], "s")
    g(0xB1, 0xF7, 0x1C); g.far(0xEF, R.PUT); g(0x11, 0x72)(0xFB)(0xF0); g.label("m"); g.far(0xE7, M7); k = g.done(); a = at + n; assert P + len(k) <= 0xC000 and all(rom[i & ~1] == rom[i | 1] for i in range(a + (a & 1), a + len(k) - 1)); rom[a:a + len(k)] = k; meter = len(k)
    # MIDI receive interrupt: F9 goes the same way as FD (REQ keeps which one it was)
    z = old(r.org); z(0x99, 0xFD, 0x30); z.j8([0xDF], "esp"); z(0x99, 0xF9, 0x30); z.j8([0xDF], "esp"); z(0x99, 0xFE, 0x30); z.j8([0xD7], "no"); z.far(0xE7, R.RX_FE); z.label("esp"); z(0xC7, 1, *w(R.REQ), 0x30); z.label("no"); z.far(0xE7, R.RX_END); k = z.done()
    a = r.org; o = len(r.done()); assert rom[a:a + o] == r.done() and a + len(k) <= 0x2080 and all(rom[i & ~1] == rom[i | 1] for i in range(a + o + 1, a + len(k))); rom[a:a + len(k)] = k
    # bank 3: 805A = the tracking pass, or (r1c not 0) the fast lane. Gives r1c = the string that started, FF = none
    f = old(FLD); f(0x98, 0, 0x1C); f.j8([0xD7], "fl"); f.far(0xE7, 0xA65D); f.label("fl"); f(0xAD, 5, 0x22); f.label("s"); f(0x44, 0x22, 0x22, 0x20)(0xB3, 0x23, *w(0xAC9A), 0xDD)(0xB3, 0x23, *w(0xAC92), 0xDC)
    f(0x50, 0xDC, 0xE9, 0x1C)(0x70, 0xDF, 0x1C); f.j8([0xDF], "next")
    f(0xB3, 0x23, *w(0xC320), 0x1C)(0x93, 0x23, *w(0xC340), 0x1C)(0x93, 0x23, *w(V), 0x1C); f.j8([0xD7], "next")
    f(0x70, 0xDD, 0xDF)(0x70, 0xDD, 0xDE); f.far(0xEF, 0xA67B); f(0x50, 0xDC, 0xDE, 0); f.j8([0xDF], "next"); f(0x90, 0xDC, 0xDF); f.far(0xEF, 0xA908); f(0x9B, 0x23, *w(0xC320), 0); f.j8([0xDF], "next"); f.far(0xEF, 0xA7A8); f(0xB0, 0x22, 0x1C)(0xF0)
    f.label("next"); f(0x15, 0x22); f.j8([0xDB], "s"); f(0xB1, 0xFF, 0x1C)(0xF0); dec = 0
    if loose:                                                          # LOOK FIRST: 1.5 periods agree within 1/2^loose of the period (+ add) = start now; if not, wait one more half wave, then start anyway. SAFE (bit 6) as before
        dec = FLD + len(f.b); f.j8([0x36, 0x1F], "loose"); f.far(0xEF, 0xBFDE); f.j8([0xD9], "no"); f.label("go"); f.far(0xE7, 0xA75A); f.label("no"); f(0xF0); f.label("loose")
        f(0x48, 0xC8, 0xC4, 0x26); f.j8([0xDB], "plus"); f(0x03, 0x26); f.label("plus"); f(0xA0, 0x24, 0x2C)(0x08, loose, 0x2C)(0x65, *w(add), 0x2C)(0x88, 0x2C, 0x26); f.j8([0xD1], "go"); f(0x99, 7, 0x1C); f.j8([0xD6], "go"); f(0xF0)
        z = old(0xA6C1); z.far(0xE7, dec); put(0x4000 + 0xA6C1, [0x36, 0x1F, 0x05], z.b)
    k = f.done(); assert len(k) <= 0xBFDE - FLD, len(k); a = 0x4000 + FLD; rom[a:a + len(k)] = k; rom[a + len(k):0x4000 + 0xBFDE] = b"\xF0" * (0xBFDE - FLD - len(k))
    j = old(0x805A); j.far(0xE7, FLD); put(0x4000 + 0x805A, [0xE7, 0x00, 0x26], j.b)
    # fixed ROM: the start of the main loop. The gate, the tracking pass, and G3 = "do 805A in bank 3"
    z = old(0x12DC); G3 = 0x12E8; z.far(0xEF, GATE); z(0x11, 0x1C); z.far(0xEF, G3); z(*R.sjmp(0x12DC + len(z.b), 0x130F)); z(*[0xFD] * (G3 - 0x12DC - len(z.b)))
    z(0xFA, 0xC8, 0x6C, 0xA1, 3, 0, 0x6C, 0xC7, 1, 0, 1, 0x6C, 0xFB); z.far(0xEF, 0x805A); z(0xFA, 0xCC, 0x6C, 0xC7, 1, 0, 1, 0x6C, 0xFB, 0xF0); z(*[0xFD] * (0x130F - 0x12DC - len(z.b))); assert rom[0x12DC:0x12DF] == b"\xF2\x3F\x15" and len(z.b) == 51; rom[0x12DC:0x130F] = bytes(z.b)
    # NEVER a gate between MIDI OUT (0x136A) and the copy C320 -> C340 (0x13B2): a note that starts there is not sent over MIDI
    for a, to in ((0x133E, 0xAEAC),):                                  # a call in bank 2 (already switched on here): shorter, and a look at the gate behind it
        z = old(a); z.far(0xEF, to); z.far(0xEF, GATE); z(*R.sjmp(a + 6, a + 25)); z(*[0xFD] * (25 - len(z.b))); assert rom[a:a + 7] == bytes([0xFA, 0xC8, 0x6C, 0xA1, 2, 0, 0x6C]) and rom[a + 13] == 0xEF and (a + 16 + (rom[a + 14] | rom[a + 15] << 8)) & 0xFFFF == to; rom[a:a + 25] = bytes(z.b)
    # fixed ROM: all voices, with the gate behind every voice that sounds
    z = old(0x6EB2); z(0x01, 0x9C); z.label("v"); z(0xA3, 0x9D, *w(0xC890), 0x20); z.j8([0x3F, 0x20], "idle"); z(*R.scall(0x6EB2 + len(z.b), 0x6ECA)); z.far(0xEF, GATE); z.label("idle"); z(0x07, 0x9C, 0x07, 0x9C); z.j8([0x36, 0x9C], "v"); z(0xF0); z.done(); z(0xFD); put(0x6EB2, MD5("4840932c1531d168d8b823fcb48c1865"), z.done())
    # fixed ROM: the voice starter looks at V instead of C340, and writes V when it is done with a string
    put(0x5F1B, [0x9B, 0x6F, 0x40, 0xC3, 0], [0x9B, 0x6F, *w(V), 0])
    g = old(GATE); g.j8([0x3D, 0x5A], "ret"); g(0x50, 0xDF, 0xE9, 0x1C); g.j8([0xDF], "ret"); g(0xC8, 0x9C); g.far(0xEF, G3); g.j8([0x3F, 0x1C], "out"); g(0xAC, 0x1C, 0x6E)
    for s in (0x15A9, 0x1605, 0x5FC9): g.far(0xEF, s)
    g(0xA3, 0x71, *w(0xC310), 0x20)(0x65, 0x40, 0, 0x20)(0x09, 1, 0x20)(0xC7, 0x6F, *w(0xC385), 0x21); g.far(0xEF, 0x5FE6); g(0xB3, 0x6F, *w(0xC320), 0x1C)(0xC7, 0x6F, *w(V), 0x1C); g.label("out"); g(0xCC, 0x9C); g.label("ret"); g(0xF0)
    u = GATE + len(g.b); g(0xB3, 0x6F, *w(0xC320), 0x1C)(0xC7, 0x6F, *w(V), 0x1C)(0x07, 0x6E)(0x89, 6, 0, 0x6E)(0xF0); k = g.done(); a = 0x8000 + GATE - 0x8000; assert len(k) <= 122 and all(rom[i] == rom[i + 1] for i in range(a, a + 122, 2)); rom[a:a + len(k)] = k
    z = old(0x5F9D); z.far(0xEF, u); z(0xD6, 0x5FA7 - 0x5FA2); z(*R.sjmp(0x5FA2, 0x5F19)); z(0xFD, 0xFD, 0xFD); put(0x5F9D, MD5("9d2b0ba1b12ac6b71fdad9a06c92971d"), z.b)
    put(0x1177, R.VERSION, VERSION); return bytes(rom), dict(gate=len(k), fl=len(f.b), meter=meter)
if __name__ == "__main__":
    A = [int(x) for x in sys.argv[1:3]]; OUT += "".join("_%d" % x for x in A); rom, p = build(*A); os.makedirs(OUT, exist_ok=True)
    for n, x in (("A_EVEN", rom[0::2]), ("B_ODD", rom[1::2]), ("merged", rom)): open(os.path.join(OUT, "gr50_rosetta_%s.bin" % n), "wb").write(x); print("%-7s %6d bytes  md5 %s" % (n, len(x), hashlib.md5(x).hexdigest()))
    print("bytes used:", p)
