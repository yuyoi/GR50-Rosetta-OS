"""Builds the CANDIDATE effects chip v4:   python tools/build_fx4.py   -> build_rom/fx_v4_candidate/IC17_GR50_fx_v4_for_W27C512.bin
Starts from the v3 file (the one in the unit) and only writes the programs named in fx4_layout.py.   Nothing is burned here. The 32 KB image is in the file twice, so A15 of the W27C512 does not matter."""
import sys, os, hashlib; sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fx4_lib as F, build_fx3 as B, gen_fx as G; from fx4_layout import LAYOUT
LIFT = {12: (0, 0, 1, 1), 13: (0, 0, 1, 1), 14: (0, 0, 2, 2), 15: (0, 0, 2, 2)}                              # Filter level 6 and 7, Time 2 3 6 7: extra doublings. In v3 they are 12 to 26 dB under the clean sound (no bank patch uses these levels)
def lift(b, up):
    """the same filter, its two output parts 2 steps earlier, then up to two more 'store and add again' (= x2) for some Time positions"""
    s = B.cut(b); assert all(B.idle(s[i]) for i in (40, 41, 48, 49, 50)); s[40:45] = s[42:47]; s[48 + 1:54] = s[51:56]
    for e in (45, 54):
        for j in range(2): s[e + j] = more(up, j)
    return b''.join(s)
def more(up, j): q = B.twice(); m0, m1 = G._masks(q); k = sum(1 << t for t in range(4) if up[t] > j); assert sorted((m0, m1)) == [0, 15]; return G._set_masks(q, m0 and k, m1 and k)
def build():
    old = F.rom3(); r = bytearray(old); at = set()
    for (typ, lev, half), (name, f, _) in LAYOUT.items():
        o = ((typ - 1) * 16 + lev * 2 + half) * 256; b = f(); assert len(b) == 256 and o not in at; at.add(o); r[o:o + 256] = b
    for k, up in LIFT.items(): r[k * 256:k * 256 + 256] = lift(old[k * 256:k * 256 + 256], up); at.add(k * 256)
    assert all(r[o:o + 256] == old[o:o + 256] for o in range(0, 32768, 256) if o not in at); return bytes(r), old, at
if __name__ == '__main__':
    r, old, at = build(); os.makedirs(os.path.dirname(F.V4), exist_ok=True); open(F.V4, 'wb').write(r * 2)
    print('%d new programs of 256 bytes, 4 Filter programs made louder, %d programs as in v3' % (len(LAYOUT), 128 - len(at)), '| unchanged types:', [t + 1 for t in range(8) if r[t * 4096:t * 4096 + 4096] == old[t * 4096:t * 4096 + 4096]])
    print(F.V4, '64 KB, md5', hashlib.md5(r * 2).hexdigest(), '| v3 md5', hashlib.md5(open(F.V3, 'rb').read()).hexdigest())
