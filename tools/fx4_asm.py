"""A small assembler for the effects chip: write the sums one after another, it finds the steps, places the shifts and checks the memory.   Used by fx4_programs.py
One step = one memory access + two adds. A value that is loaded comes by at x1, then x1/2, x1/4 ... one half-step later each time; 'add at 1/8' = {3: ALL}.
e = the shifts that are added: a number, a list, a dict {shift: mask}, or four lists (one per Time 0-3 / 4-7 position).
clr = start the sum at zero, inv = turn the sum round after the last add (-sum - 1; the chip only does that together with an add, measured on the PRO-E, Roland's hall does it in both half-steps).
A sum that must be limited to 16 bits on purpose always goes through memory (wr + load): nobody has measured if the sum itself has spare bits."""
import sys, os; sys.dont_write_bytecode = True; sys.path.insert(0, os.environ.get('PROE_RE', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'Rosetta-E-Style-studio-and-Pro-E-mods', 're')))
from gen_fx import Step; ALL = 15
def masks(e):
    if e is None: return {}
    if isinstance(e, int): return {e: ALL}
    if isinstance(e, dict): return {k: v for k, v in e.items() if v}
    if len(e) and isinstance(e[0], (list, tuple)):
        assert len(e) == 4; m = {}
        for s, l in enumerate(e):
            for x in l: m[x] = m.get(x, 0) | 1 << s
        return m
    return {x: ALL for x in e}
def bits(v, top=9, n=3):
    """v as a sum of at most n halvings (never under zero)"""
    o, r = [], v
    for x in range(top + 1):
        if len(o) < n and r >= 2.0 ** -x * (1 if len(o) < n - 1 else .75) - 1e-12: o.append(x); r -= 2.0 ** -x
    return o
class Asm:
    def __init__(s): s.p = [Step() for _ in range(64)]; s.ram = [None] * 64; s.nl = s.nw = 0; s.cells = {}; s.top = 0; s.log = []; s.adds = []
    def cell(s, name, hist=1):
        """a memory place that is written every sample; hist = how many samples back it is read"""
        s.top += hist + 1; assert s.top < 0x4000, 'delay memory full (%d)' % s.top; s.cells[name] = (s.top, hist); return name
    def _adds(s, i, e, clr, inv):
        m = masks(e); place = lambda x: (i + (x + 1) // 2, 0 if x % 2 else 1)                  # the half-step where a value loaded at step i comes by at 2^-x
        if clr: s.p[i].h[1][0] = True
        if not m: assert not inv; s.nl = s.nw = i + 1; return
        for x, k in m.items():
            st, hh = place(x); assert st < 64, 'past the last step'; assert not s.p[st].h[hh][1], (st, hh); s.p[st].h[hh][1] = k; s.adds.append((st, hh))
        st, hh = place(max(m)); s.nl = max(i + 1, st if hh == 0 else st + 1); s.nw = st + 1
        if inv: assert m[max(m)] == ALL, 'turning round needs an add in all four settings'; s.p[st].h[hh][2] = True; s.p[st].h1neg_ok = True
    def _free(s, i):
        while i < 64 and s.ram[i]: i += 1
        assert i < 64, 'program too long'; return i
    def rd(s, name, e=0, d=0, clr=False, inv=False, at=0):
        """load what `name` held d samples ago (0 = written earlier in this sample) and add it"""
        i = s._free(max(s.nl, at)); c, hist = s.cells[name]; assert 0 <= d <= hist, (name, d); s.p[i].off = (c - d) & 0x3FFF; s.p[i].load = True; s.ram[i] = ('r', name, d); s._adds(i, e, clr, inv); return i
    def wr(s, name, e=None, clr=False, inv=False, at=0):
        """store the sum; with e: load it again at once and add it (with clr = the limited sum itself, without = the sum doubled when e = 0)"""
        i = s._free(max(s.nw, at)); s.p[i].off, s.p[i].write = s.cells[name][0], True; s.ram[i] = ('w', name, 0)
        if e is None: assert not clr and not inv; s.nl = max(s.nl, i + 1); s.nw = max(s.nw, i + 1)
        else: s.p[i].load = True; s._adds(i, e, clr, inv)
        return i
    def inp(s, side, name, e=None, clr=False, at=0):
        """store the input (the chip halves it); R only in steps 0-31, L in 32-63"""
        i = s._free(max(s.nl if e is not None else 0, at, 0 if side == 'R' else 32)); assert side == 'L' or i < 32, 'right input too late'; s.p[i].off, s.p[i].write, s.p[i].inp = s.cells[name][0], True, True; s.ram[i] = ('w', name, 0)
        if e is not None: s.p[i].load = True; s._adds(i, e, clr, False)
        return i
    def out(s, side):
        """the sum as it is now goes to the output"""
        t = 47 if side == 'R' else 56; assert s.nw <= t, 'output %s ready at %d, needed at %d' % (side, s.nw, t); s.log.append((side, s.nw)); s.nl = s.nw = t
    def dbl(s, name, n=1):
        for _ in range(n): s.wr(name, 0)
    def show(s): return ' '.join('%d:%s' % (i, '.' if x is None else x[0] + ' ' + x[1] + ('-%d' % x[2] if x[2] else '')) for i, x in enumerate(s.ram))
    def used(s): return sum(x is not None for x in s.ram)
    def bytes(s):
        w = {}                                                          # every read must find the cell it wants: nothing else may write that place in between
        for i, x in enumerate(s.ram):
            if x and x[0] == 'w': w.setdefault(s.cells[x[1]][0], []).append((i, x[1]))
        assert all(len(v) == 1 or all(n == 't' or n.startswith('t') for _, n in v) for v in w.values()), 'a cell is written twice: %s' % [v for v in w.values() if len(v) > 1]
        for i, x in enumerate(s.ram):
            if not x or x[0] != 'r': continue
            c = s.cells[x[1]][0]; q = c - x[2]; assert c in w, x[1] + ' is never written'
            if x[2] == 0: assert w[c][0][0] < i, '%s is read before it is written' % x[1]
            for o, v in w.items():
                if q < o < c or (o == q and x[2] and v[0][0] < i) or (o == q and x[2] and o != c and v[-1][0] < i): raise AssertionError('%s -%d is overwritten by %s' % (x[1], x[2], v))
        return b''.join(st.bytes() for st in s.p)
