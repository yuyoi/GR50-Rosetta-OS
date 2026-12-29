"""GR-50 effects chip IC17, version 3: JSW's rule from the PRO-E: after the dry legs are cut EVERY effect gets a constant boost.   python -I tools/build_fx3.py
Starts from v2 (build_fx.py: drive +18 dB, clean back in delay + hall). The effect path is 6.8 dB under the clean path on the board, so on top of v2:
  Filter x2, Hall x2 (clean + reverb), Lo-Fi x2, Flanger x2.4, Juno + reverb x1.6, Juno x1.8. Delay and Drive as in v2.
How: one more step before each output latch, 'write the sum, load it, add it again' = x2 (adds only, the same construct that makes the gain in the drive).
Time 0 + Level 0 was 'effect off = silent' in filter, lo-fi, flanger and Juno; with the legs cut that is dead silence. Now it sounds."""
import sys, os, hashlib; sys.dont_write_bytecode = True; H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import build_fx as B; import gen_fx as G; from gen_fx import Prog, ALL; import gen_filter as GF
NEW3 = os.path.join(H, '..', 'build_rom', 'IC17_GR50_fx_v3_for_W27C512.bin'); NOP = bytes([0, 0x17, 0, 0x17]); SCR = 0x0B00
def twice(scr=SCR):
    p = Prog(); p.wracc(0, scr, load=True); p.mac(0, {0: ALL}); return p.s[0].bytes()
def idle(st): return st[1] & 0x1E == 0x16 and st[3] & 0x18 == 0x10 and G._masks(st) == (0, 0)      # no memory, no load, no clear, no add
def dbl(p, i, scr=SCR):
    st = p.s[i]; assert not (st.write or st.load or any(h[0] or h[1] or h[2] for h in st.h)), i; p.wracc(i, scr, load=True); p.mac(i, {0: ALL})
def cut(b): return [bytes(b[4 * i:4 * i + 4]) for i in range(64)]
def filt():
    out = []
    for k in range(16):
        s = cut(GF.program(k)[0])
        if k == 0:                                                      # the 'off' combination plays too
            for i in (43, 44, 52, 53): m0, m1 = G._masks(s[i]); assert m1 in (2, 3), (i, m1); s[i] = G._set_masks(s[i], m0, m1 | 1)
        assert all(idle(s[i]) for i in (39, 40, 41, 42, 47, 48, 49, 50, 51)), k
        s[42:46], s[46] = s[43:47], twice(); s[51:55], s[55] = s[52:56], twice(); out += s
    return b''.join(out)
def lofi():
    out = b''
    for j in range(8):
        p = Prog(); c, d = G.CRUSH[G.LOFI_PICK[j]]; i = G.tone_pole(p, 0x3FFF, 0); p.mac(i, {c: ALL}, clear=True); i += (c + 1) // 2 + 1
        for _ in range(c + d): p.wracc(i, 3, load=True); p.mac(i, {0: ALL}); i += 1
        p.wracc(i, 6, load=True); p.mac(i, G.gain(ALL, 'R'), clear=True); dbl(p, i + 2); assert i + 2 < 40; p.wrin(40, 5)
        p.read(48, 6); p.mac(48, G.gain(ALL, 'L'), clear=True); dbl(p, 50); out += p.bytes()
    return out
def flanger():
    out = b''
    for k in range(16):
        s = cut(G.flanger_program_v2(k)); p = Prog(); assert all(idle(s[i]) for i in (42, 43, 44, 50, 51))
        p.read(44, G.CH_POST_Z['R'] + 0x100); p.mac(44, {0: ALL, 1: ALL}, clear=True); dbl(p, 46); p.read(48, G.CH_POST_Z['L'] + 0x100); p.mac(48, {0: ALL, 1: ALL}, clear=True); dbl(p, 50); q = cut(p.bytes())
        s[44:52] = q[44:52]
        if k == 0:
            for a in (10, 21): m0, m1 = G._masks(s[a]); assert m1 == 0; s[a] = G._set_masks(s[a], m0, 1)
        out += b''.join(s)
    return out
def junorev():
    r = cut4(G.chorus_rev_block()); out = b''
    for k, s in enumerate(r):
        p = Prog(); p.read(45, G.CR_RT); p.mac(45, {0: ALL}, clear=True); dbl(p, 46); p.read(54, G.CR_LT - 1); p.mac(54, {0: ALL}, clear=True); dbl(p, 55); q = cut(p.bytes()); assert G._masks(s[46]) == (0, ALL) and G._masks(s[55]) == (0, ALL)
        s[45], s[46], s[54], s[55] = q[45], q[46], q[54], q[55]
        if k == 0:
            for a in (11, 19): m0, m1 = G._masks(s[a]); s[a] = G._set_masks(s[a], m0, m1 | 1)
        out += b''.join(s)
    return out
def cut4(b): return [cut(b[256 * k:256 * k + 256]) for k in range(16)]
def juno(m0sel):
    out = b''
    for k, s in enumerate(cut4(G.chorus_block_b(m0sel))):
        m0, m1 = G._masks(s[44]); assert not s[44][1] & 6 and m1 == 0 and not (s[44][3] & 0x10) == 1 and G._masks(s[45]) == (0, ALL), k; s[44] = G._set_masks(s[44], m0, ALL)                                      # R: the last pole's result, loaded where it is written: + itself (x2) + itself / 4
        p = Prog(); p.read(48, G.CH_POST_Z['L'] + 0x100 * (len(G.CH_POST) - 1)); p.mac(48, {0: ALL, 3: ALL}, clear=True); dbl(p, 51); q = cut(p.bytes()); assert idle(s[50]) and idle(s[51]); s[48:52] = q[48:52]
        if k == 0 and m0sel == 0:
            for a in (12, 34): x0, x1 = G._masks(s[a]); s[a] = G._set_masks(s[a], x0, x1 | 1)
        out += b''.join(s)
    return out
def hall(b):
    """v2's hall. R stage 41-46 moves to 40-45 (40 was idle), 46 = x2. L stage 50-55 moves to 49-54, 55 = x2; room for that: 47-49 only halved the right input at offset 4 for the mono mix at 58, now 57 loads it raw and 58 adds it at half."""
    out = b''
    for k, s in enumerate(cut4(b)):
        assert idle(s[40]) and s[47][0] == 4 and s[47][1] & 6 == 2 and s[47][3] & 0x10 == 0 and G._masks(s[47])[1] == 0 and s[48][1] & 7 == 7 and G._masks(s[48]) == (ALL, 0) and s[49][0] == 4 and not s[49][1] & 2 and s[57][1] & 6 == 6 and G._masks(s[57]) == (ALL, 0) and s[58][0] == 4 and G._masks(s[58]) == (0, ALL), (k, [s[i].hex() for i in (40, 47, 48, 49, 57, 58)])
        rd = [i for i in range(64) if s[i][1] & 6 == 2 and (s[i][0] | (s[i][2] & 63) << 8) in (3, 5, 6)]; assert not rd, rd
        n = list(s); n[40:46], n[46] = s[41:47], twice(6); n[47] = NOP; n[48] = bytes([0, 0x17, 0, 0x07]); n[49:55], n[55] = s[50:56], twice(6)
        q = Prog(); q.read(57, 4); q.mac(57, {1: ALL}); q.s[57].h[0][1] = ALL; z = cut(q.bytes()); n[57], n[58] = z[57], z[58]; out += b''.join(n)
    return out
if __name__ == '__main__':
    r = bytearray(B.build()); r[0:0x1000] = filt(); r[0x1000:0x2000] = hall(r[0x1000:0x2000]); r[0x3000:0x3800] = lofi(); r[0x4000:0x5000] = flanger(); r[0x5000:0x6000] = junorev(); r[0x6000:0x7000] = juno(0); r[0x7000:0x8000] = juno(1)
    assert len(r) == 0x8000; open(NEW3, 'wb').write(bytes(r) * 2); print(os.path.basename(NEW3), hashlib.md5(bytes(r) * 2).hexdigest())
