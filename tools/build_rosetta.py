"""Builds the GR-50 Rosetta OS from your own OS 1.10 (dumps/os_v1.10).   python -I tools/build_rosetta.py
Only 1.10 (Nov. 30, 1988) works. 1.14 breaks the letters on the screen of the older board type.
Out: build_rom/gr50_rosetta_A_EVEN.bin + _B_ODD.bin (one per 27C512) and _merged.bin (for tools/emu). In dumps/ it only adds merged_v1.10.bin (both chips joined, for the emulator) when that is missing.

The CPU sends its own 16x2 text (0.1) and the six string levels (0.2) out of MIDI OUT, so the ESP only has to draw them.
  ESP -> GR-50   FD                        "I'm here, send the whole screen" (a MIDI byte nobody uses)
  GR-50 -> ESP   F0 7D 50 pos c.. F7       1 to 4 characters, pos 0-15 = top line, 16-31 = bottom line,
                                           32-37 = level of string 1-6, 0-31 (the engine's own 0-127, C320, divided by 4)
Levels go out at most every 40 ms, after the string's own note, and not while another pick is still being measured (65 ms at the longest).
0.6 FASTER NOTE START. Stock waits for two level readings at least 4 ms apart, and on strings 1-3 for two equal periods. Ours looks at every half wave of the string.
  How brave it is sits in the patch, per string, in the MIDI OUT on/off byte (50 01 14 + 3 * string; Roland only asks "zero or not"):
    1  FAST  starts one period after the pick was seen, puts the pitch right while the note sounds (every old patch has 1; 0 = MIDI OUT off is FAST too)
    65 SAFE  the same, but only when 1.5 periods agree
    3  WILD  half a period earlier than FAST, starts off pitch more often
  NOT byte 1 of the string block: that is Roland's velocity switch setting, in use in 8 of the 64 factory patches.
Legacy: until an FD arrives nothing extra is sent, and the 16x2 LCD always works as before.
"""
import os, sys, hashlib; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."); D = os.path.join(ROOT, "dumps"); OUT = os.path.join(ROOT, "build_rom")
VERSION = b"Rosetta 0.6/1.10"
SH, FLAG, REQ, EN, LAST = 0xF7CA, 0xF7F0, 0xF7F1, 0xF7F2, 0xF7F4      # RAM: 32 characters + 6 levels (bit 7 = not sent yet), three flags, time of the last look at the levels. Boot clears it
CUR = 0xC2
LEVEL, PICK = 0xC340, 0xE9                                           # the main loop's copy of the levels, made after the notes went out; one bit per string whose note is still being measured
SPEED = 0xE022                                                       # the current patch in RAM: MIDI OUT on/off of string 1, 8 bytes further per string
PUT, LOOP, RX_FE, RX_END = 0x157F, 0x12C6, 0x1472, 0x1478

def w(v): return [v & 255, v >> 8]
class MD5(str):
    """original bytes, known only by their checksum"""
    def fits(s, b): return hashlib.md5(bytes(b)).hexdigest() == s
class Asm:
    """bytes, labels and jumps; org = CPU address"""
    def __init__(s, org): s.org, s.b, s.lab, s.fix = org, [], {}, []
    def __call__(s, *x): s.b += x; return s
    def label(s, n): s.lab[n] = len(s.b)
    def j8(s, op, to): s.b += list(op) + [0]; s.fix.append((len(s.b) - 1, to))
    def far(s, op, to): s.b += [op] + w((to - (s.org + len(s.b) + 3)) & 0xFFFF)          # EF = lcall, E7 = ljmp
    def done(s):
        for at, to in s.fix:
            d = s.lab[to] - (at + 1); assert -128 <= d <= 127, to; s.b[at] = d & 255
        return bytes(s.b)
def scall(at, to, op=0x28): d = to - (at + 2); assert -1024 <= d < 1024; d &= 0x7FF; return [op | d >> 8, d & 255]
def sjmp(at, to): return scall(at, to, 0x20)

def code():
    # NOTHING of ours may run between a write to 0x300 (character) and 0x380 (command): we copy the text first, then Roland's own screen writes run untouched.
    # 1.10 sends a single character without a position (command 06 = "at the cursor"), so we follow the cursor in rc2, a register 1.10 never uses (1.14 has its position there).
    # H: rc2 = LCD position (goes one up), r2d = character. Marks the character if it changed. Uses r20.
    # Columns 16 and up are off the glass (the string Sens page writes one there): skipped.
    h = Asm(0x2040); h(0xAC, CUR, 0x20)(0x17, CUR); h.j8([0x3C, 0x20], "same"); h(0x36, 0x20, 3)(0x91, 0x10, 0x20)(0x71, 0x1F, 0x20)
    h(0x9B, 0x21, *w(SH), 0x2D); h.j8([0xDF], "same"); h(0x91, 0x80, 0x2D)(0xC7, 0x21, *w(SH), 0x2D)(0xC7, 1, *w(FLAG), 0x2D); h.label("same"); h(0xF0)
    # E = one character (r1c). C (label "cmd") = a command (r1c; bit 7 = a position). Both end in Roland's own wait for the screen, which uses r2e like the original. All other registers survive
    e = Asm(0x1FDB); e(0xC8, 0x2C)(0xC8, 0x20)(0xB0, 0x1C, 0x2D)(*scall(e.org + len(e.b), h.org))(0xCC, 0x20)(0xCC, 0x2C); e.j8([0x20], "wait")
    e.label("cmd"); e.j8([0x37, 0x1C], "wait"); e(0xB0, 0x1C, CUR); e.label("wait"); e(0xB3, 1, 0x80, 3, 0x2E); e.j8([0x38, 0x2E], "wait"); e(0xF0)
    # X = a text (r2e -> position, characters, FF): copy it, then load the position like the instruction we replaced. r2c and r2d are scratch here
    x = Asm(0x7FD1); x(0xC8, 0x20)(0xC8, 0x2E)(0xB2, 0x2F, CUR); x.label("next"); x(0xB2, 0x2F, 0x2D)(0x99, 0xFF, 0x2D); x.j8([0xDF], "end")
    x.far(0xEF, h.org); x.j8([0x27], "next"); x.label("end"); x(0xCC, 0x2E)(0xCC, 0x20)(0xB2, 0x2F, 0x2C)(0xF0)
    # M: once per main loop, in engine bank 3. Sends at most one short message, and only while MIDI OUT is silent
    m = Asm(0xBEF6); m(0x38, 0x5A, 1)(0xF0)
    m(0x9B, 1, *w(EN), 0); m.j8([0xDF], "text"); m(0xA0, 0x0A, 0x1C)(0x4B, 1, *w(LAST), 0x1C, 0x20)(0x99, 0x75, 0x21); m.j8([0xD3], "text"); m(0x99, 0xC0, 0x21); m.j8([0xDB], "look"); m(0x98, PICK, 0); m.j8([0xD7], "text")
    m.label("look"); m(0xC3, 1, *w(LAST), 0x1C)(0x01, 0x20)
    m.label("string"); m(0xB3, 0x21, *w(LEVEL), 0x1C)(0x18, 2, 0x1C)(0xB3, 0x21, *w(SH + 32), 0x1D)(0x71, 0x7F, 0x1D)(0x98, 0x1D, 0x1C); m.j8([0xDF], "next string")
    m(0x91, 0x80, 0x1C)(0xC7, 0x21, *w(SH + 32), 0x1C)(0xC7, 1, *w(FLAG), 0x1C); m.label("next string"); m(0x07, 0x20)(0x89, 6, 0, 0x20); m.j8([0xD7], "string")
    m.label("text"); m(0xA3, 1, *w(FLAG), 0x1C)(0x88, 0, 0x1C); m.j8([0xDF], "ret"); m(0x98, 0, 0x1D); m.j8([0xDF], "noreq")
    m(0xC7, 1, *w(REQ), 0)(0xB1, 1, 0x1C)(0xC7, 1, *w(EN), 0x1C)(0xA1, *w(SH), 0x20); m.label("all"); m(0xB2, 0x20, 0x1C)(0x91, 0x80, 0x1C)(0xC6, 0x21, 0x1C)(0x89, *w(FLAG), 0x20); m.j8([0xD7], "all")
    m.label("noreq"); m(0xC7, 1, *w(FLAG), 0)(0x9B, 1, *w(EN), 0); m.j8([0xDF], "ret"); m(0xA1, *w(SH), 0x20)
    m.label("scan"); m(0xB2, 0x21, 0x1C); m.j8([0x3F, 0x1C], "found"); m(0x89, *w(FLAG), 0x20); m.j8([0xD7], "scan"); m.label("ret"); m(0xF0)
    m.label("found"); m(0xC7, 1, *w(FLAG), 0x1C)(0x05, 0x20)(0xB1, 4, 0x22)(0xFA)
    for c in (0xF0, 0x7D, 0x50): m(0xB1, c, 0x1C); m.far(0xEF, PUT)
    m(0xB0, 0x20, 0x1C)(0x79, SH & 255, 0x1C); m.far(0xEF, PUT)
    m.label("next"); m(0xB2, 0x20, 0x1C); m.j8([0x37, 0x1C], "end"); m(0x71, 0x7F, 0x1C)(0xC6, 0x21, 0x1C); m.far(0xEF, PUT); m(0x89, *w(FLAG), 0x20); m.j8([0xDF], "end"); m.j8([0xE0, 0x22], "next")
    m.label("end"); m(0xB1, 0xF7, 0x1C); m.far(0xEF, PUT); m(0x11, 0x72)(0xFB)(0xF0)          # r72 = 0: the next note sends its status byte again
    # T: end of the main loop -> bank 3 -> M -> top of the loop (which sets its own bank). r6c first, then the port: an interrupt in between puts back r6c, so it is safe
    t = Asm(x.org + len(x.b)); t(0xB1, 3, 0x6C)(0xC7, 1, 0, 1, 0x6C); t.far(0xEF, m.org); t.far(0xE7, LOOP)
    # R: MIDI receive interrupt, real-time bytes: FD = the ESP asks, FE as before, the rest ignored as before
    r = Asm(h.org + len(h.b)); r(0x99, 0xFD, 0x30); r.j8([0xDF], "esp"); r(0x99, 0xFE, 0x30); r.j8([0xD7], "no"); r.far(0xE7, RX_FE); r.label("esp"); r(0xC7, 1, *w(REQ), 0x30); r.label("no"); r.far(0xE7, RX_END)
    return h, m, t, r, e, x

def start():
    """0.6: note start in engine bank 3. r22 = string 0-5, r20 = 2 * string, rdc / rdd = its bit / all others, rc4.. = the last half waves, newest first (1 = 0.67 us)"""
    # Q: do 1.5 periods agree? |newest - third half wave| against 1/32 of the period (r24) + 64. "jh" after it = no
    q = Asm(0xBFDE); q(0x48, 0xC8, 0xC4, 0x26); q.j8([0xDB], "plus"); q(0x03, 0x26); q.label("plus"); q(0xA0, 0x24, 0x2C)(0x08, 5, 0x2C)(0x65, 64, 0, 0x2C)(0x88, 0x2C, 0x26)(0xF0)
    # N: a silent string whose pick was seen (E9). C232 = where the ring was at the pick, C22C = where it is now: 2 per half wave. Setting (r1f): added to that number, which must reach 4; bit 6 = 1.5 periods must agree. AC62 / AC6E = longest / shortest period this string can have
    n = Asm(0xA685); here = lambda: n.org + len(n.b)
    n(0x50, 0xDC, 0xE9, 0); n.j8([0xDF], "ret"); n(0xB3, 0x23, *w(0xC22C), 0x1C)(0x7B, 0x23, *w(0xC232), 0x1C)(0xAC, 0x22, 0x2C)(0x09, 3, 0x2C)(0xB3, 0x2D, *w(SPEED), 0x1F)(0x74, 0x1F, 0x1C)(0x71, 0x3F, 0x1C)(0x99, 4, 0x1C); n.j8([0xDE], "ret")
    n(0x28, 0); at = len(n.b)
    n.label("test"); n(0x44, 0xC6, 0xC4, 0x24); n.j8([0xDB], "ret"); n(0x8B, 0x21, *w(0xAC62), 0x24); n.j8([0xD9], "ret"); n(0x8B, 0x21, *w(0xAC6E), 0x24); n.j8([0xD1], "ret"); n.j8([0x36, 0x1F], "go"); n.far(0xEF, q.org); n.j8([0xD9], "ret")
    n.label("go"); n(*sjmp(here(), 0xA75A)); n.label("ret"); n(0xF0)
    n.label("fetch"); n.b[at - 1] = n.lab["fetch"] - at; n(0xB1, 5, 0x1E)(0xAF, 0x23, *w(0xC22C), 0x28)(*scall(here(), 0xA763))(0xF0)
    # K: a sounding string, new half wave. The first 4 pitches after the start (C20E) come from our quick test too, so a wrong start is put right fast; then Roland's own tracking
    k = Asm(0xA6E1); k(*scall(k.org, n.org + n.lab["fetch"]))(0x9B, 0x23, *w(0xC20E), 0); k.j8([0xDF], "old"); k(0xB1, 0x40, 0x1F); k(*sjmp(k.org + len(k.b), n.org + n.lab["test"])); k(*[0xFD] * (16 - len(k.b))); k.label("old")
    return q, n, k

def build():
    a, b = (open(os.path.join(D, "os_v1.10", n), "rb").read() for n in ("A_EVEN_IC37_v1.10.bin", "B_ODD_IC36_v1.10.bin")); assert len(a) == len(b) == 0x10000
    rom = bytearray(0x20000); rom[0::2] = a; rom[1::2] = b; stock = bytes(rom); assert hashlib.md5(stock).hexdigest() == "da99d57ed7fc0d389cdc94546b0a26fd"
    def put(at, old, new):
        new = bytes(new); old = old if isinstance(old, MD5) else bytes(old); assert old.fits(rom[at:at + len(new)]) if isinstance(old, MD5) else len(old) == len(new) and rom[at:at + len(old)] == old, "stock bytes differ at %05x" % at; rom[at:at + len(new)] = new
    h, m, t, r, e, x = code()
    def free(c, f, end):                   # 1.10's empty space is not FF but random bytes, the same one in both chips: even byte == odd byte. That is how we know it is empty
        c.done(); n = f + len(c.b); assert n <= end, "no room for %04x: %d too many" % (c.org, n - end)
        assert all(stock[i & ~1] == stock[i | 1] for i in range(f + (f & 1), n - 1)), "not empty: %04x" % c.org; rom[f:n] = c.done()
    free(h, h.org, 0x2080); free(r, r.org, 0x2080); free(e, e.org, 0x1FFE); free(x, x.org, 0x8000); free(t, t.org, 0x8000); free(m, 0xC000 + m.org - 0x8000, 0x10000)      # 1FFE-1FFF = ports 3 and 4 of the CPU
    WAIT = [0xB3, 1, 0x80, 3, 0x2E, 0x38, 0x2E, 0xF8]                                                     # "wait until the screen is ready", Roland's 8 bytes: ours does the same at its end
    put(0x209A, WAIT, scall(0x209A, e.org + e.lab["cmd"]) + sjmp(0x209C, 0x20A2) + [0xFD] * 4)            # a command
    put(0x20A8, WAIT, scall(0x20A8, e.org) + sjmp(0x20AA, 0x20B0) + [0xFD] * 4)                           # one character
    for at in (0x20C6, 0x218C): j = Asm(at); j.far(0xEF, x.org); put(at, [0xB2, 0x2F, 0x2C], j.b)         # a text, two ways to call it
    j = Asm(0x13E3); j.far(0xE7, t.org); put(0x13E3, [0x26, 0xE1, 0x00], j.b)                            # main loop (13E5 is a spare byte before the table)
    j = Asm(0x146D); j.far(0xE7, r.org); put(0x146D, [0x99, 0xFE, 0x30, 0xD7, 0x06], j.b + [0xFD, 0xFD])
    q, n, k = start(); F = 0xC000 - 0x8000; free(q, F + q.org, 0x10000); n.done(); assert len(n.b) <= 83, len(n.b); put(F + n.org, rom[F + n.org:F + n.org + 83], n.done() + bytes([0xF0] * (83 - len(n.b))))
    put(F + k.org, MD5("4578d64e10699eb35195e029eba4f41c"), k.done())
    put(F + 0xAB40, [0x20, 0x4D], sjmp(0xAB40, 0xAB85)); put(F + 0xAB77, [0xB3, 0xD9], sjmp(0xAB77, 0xAB8F))      # level interrupt: C232 = the ring at the pick (first good level, or one more than twice the last), not at every reading
    # A pick on a string that still sounds (AAB9): Roland ends the note. Our start does not wait for new level readings, so the strength must be there at once (C1C0 = the level that showed the pick, was 0 = silent for good),
    # and the start counts from this pick. Within the first 4 pitches (C20E) it is still the same pick growing: then start again right away with the full strength, no gap.
    put(F + 0xAABF, [0x20, 0x0A], sjmp(0xAABF, 0xAB79))
    put(F + 0xAB79, stock[F + 0xAB79:F + 0xAB85], [0xC7, 0xD9, *w(0xC226), 0, 0x9B, 0xD9, *w(0xC20E), 0, 0xD7, 0x0A])
    put(F + 0xA951, [0xC7, 0x23, *w(0xC1C0), 0, 0xC7, 0x23, *w(0xC214), 0], [0xB3, 0x23, *w(0xC21A), 0x1C, 0xC7, 0x23, *w(0xC1C0), 0x1C])
    for lim in (0xAC62, 0xAC7A):             # 0.6: longest period to start / to follow a note, per string. Roland stops 3.2 semitones under standard tuning: in drop B the open low B and C never start. Now 5.2, low string 7.2
        for i, semi in enumerate((2, 2, 2, 2, 2, 4)): o = F + lim + 2 * i; rom[o:o + 2] = bytes(w(round((stock[o] | stock[o + 1] << 8) * 2 ** (semi / 12))))
    put(0x1177, b"Version 1.10    ", VERSION)
    import guitar_table as gt                                                                            # with SET=set1 the wave list of our guitar chip goes in, without it Roland's list stays
    T = [(i, stock[0x8400+12*i:0x8408+12*i].decode("latin1").strip(), *stock[0x8408+12*i:0x840C+12*i]) for i in range(256)]
    for i, g in gt.entries(T).items(): assert len(g) == 12 and T[i][2] < 128; rom[0x8400+12*i:0x840C+12*i] = g
    return stock, bytes(rom), {k: (x.org, len(x.b)) for k, x in zip("HMTREXQNK", (h, m, t, r, e, x, q, n, k))}

if __name__ == "__main__":
    stock, rom, parts = build(); os.makedirs(OUT, exist_ok=True); j = os.path.join(D, "os_v1.10", "merged_v1.10.bin")
    if not os.path.exists(j): open(j, "wb").write(stock)
    for n, x in (("A_EVEN", rom[0::2]), ("B_ODD", rom[1::2]), ("merged", rom)):
        open(os.path.join(OUT, "gr50_rosetta_%s.bin" % n), "wb").write(x); print("%-7s %6d bytes  md5 %s" % (n, len(x), hashlib.md5(x).hexdigest()))
    print("changed bytes:", sum(x != y for x, y in zip(stock, rom)), " code:", {k: "%04x +%d" % v for k, v in parts.items()})
