"""Reads the string meter of OS 0.7: F0 7D 51 (low high ring) x 6 F7, string 1 first (see tools/build_07.py)."""
import math
def decode(b):
    """bytes from MIDI OUT -> [(place in b, [level 0-1023 x 6], [ring x 6])]"""
    out = []; i = 0; b = bytes(x for x in b)
    while (i := b.find(b"\xf0\x7d\x51", i)) >= 0:
        m = b[i + 3:i + 22]
        if len(m) == 19 and m[18] == 0xF7 and max(m[:18]) < 128: out.append((i, [m[3 * k] | m[3 * k + 1] << 5 for k in range(6)], [m[3 * k + 2] for k in range(6)]))
        i += 3
    return out
def fresh(M):
    """per message the levels, None where the string has given no new half wave since the message before"""
    return [[l if r != q else None for l, r, q in zip(b[1], b[2], a[2])] for a, b in zip(M, M[1:])]
def bleed(M, ref=None):
    """one string picked: (its number, [peak of every string], [dB under the picked one, None = not heard at all])"""
    F = fresh(M); pk = [max([r[k] for r in F if r[k] is not None], default=0) for k in range(6)]; s = max(range(6), key=lambda k: pk[k])
    return s + 1, pk, [20 * math.log10(p / pk[s]) if p and pk[s] else None for p in pk]
