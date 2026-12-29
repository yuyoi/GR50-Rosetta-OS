"""New effect programs for the GR-50 effects chip (IC17 v4 candidate). Every function gives one 256-byte program; inside it T = 0-3 (Time 0-3 or 4-7) picks one of four sets of adds.
THE TRICK BEHIND THE NEW ONES: the chip cannot multiply two sounds, but its sum stops at +-32767. With that stop you can build 'the bigger of two' and 'the smaller of two':
  follow()   place R = peak level - 32768. It jumps up with the note and falls 1 a sample. No constant needed, any rubbish in the memory cures itself.
  limit()    holds the sum between + and - that level. On a clipped (square) sound that is an exact volume knob, so drive can follow the pick, swell, tremble and shut up between notes.
One pole = y + x (gain on purpose: the levels are set at the end). Sizes: a single clean note is about 1450 after the chip has halved it, a hard chord 6000."""
import sys, os; sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fx4_asm import Asm, ALL, bits, masks
on = lambda *s: sum(1 << x for x in s)                     # adds only in these T positions
def begin(clr=True):
    """sum = (left + right) / 2, both halved by the chip: this sample's right, last sample's left"""
    a = Asm(); [a.cell(n) for n in ('t', 'l', 'r')]; a.inp('R', 'r', 0, clr=True); a.rd('l', 0, 1); return a
def finish(a): a.inp('L', 'l'); return a.bytes()
def follow(a, extra=None, src=None, e=0, n='R'):
    """peak follower on the sum (kept in 'm'), or on a cell. 4 of the 5 steps are the two tests, see the top"""
    a.cell(n)
    if src is None: src = 'm'; a.cell('m', 1); a.wr('m', 0, clr=True, inv=True)
    else: a.rd(src, e, clr=True, inv=True)
    a.rd(n, 0, 1); a.wr('t', 0, clr=True); a.rd(src, e); a.wr(n, extra)
def highpass(a, load=None, p=(1, 2, 3, 4), src='m', n='h'):
    """y = x - x1 + p y1.   p 0.9375 = 320 Hz, 0.875 = 640 Hz"""
    a.cell(n); a.rd(src, 0, clr=True, inv=True); a.rd(src, 0, 1, inv=True); a.rd(n, list(p), 1); a.wr(n, load)
def limit(a, n='R'):
    a.rd(n, 0); a.wr('t', 0, clr=True, inv=True); a.rd(n, 0); a.rd(n, 0); a.wr('t', 0, clr=True, inv=True); a.rd(n, 0)
def cab(a, n='c', pole=True, e=1):
    """speaker: resonant low-pass at 4 kHz (y = x + y1 - y2 / 2: x2) and one pole at 3.7 kHz (x2). Sound left in the sum and in n + 'p' (or n)"""
    if n not in a.cells: a.cell(n, 2); a.cell(n + 'p')
    a.wr('t', 0, clr=True, inv=True); a.rd(n, 1, 2, inv=True); a.rd(n, 0, 1); a.wr(n)
    if pole: a.rd(n + 'p', e, 1); a.wr(n + 'p')
def step(g, j): return {0: on(*[s for s in range(4) if g[s] > j])}
def size(a, z):
    if z is not None: a.wr('t', [list(x) if isinstance(x, (list, tuple)) else [x] for x in z], clr=True)
def amp(g=(4, 5, 6, 8), z=(3, 4, (5, 6), 5), p=(1, 2, 3, 4), pole=True, twice=False):
    """mono drive that follows the pick -> speaker. g = doublings into the stop, z = clipped sound / 2^z, twice = everything starts at x2 (the limiter opens twice as far)"""
    a = begin(); a.dbl('t') if twice else 0; follow(a); highpass(a, step(g, 0), p); [a.wr('t', step(g, j)) for j in range(1, max(g))]; size(a, z); limit(a); cab(a, pole=pole); return a
def drive_dry(): a = amp(); a.out('R'); a.out('L'); return finish(a)
def drive_double(ms=17):
    """the same amp again 17 ms later on the other side, like a riff played twice"""
    a = amp(); d = round(ms * 32); a.cell('d', d); a.wr('d'); a.out('R'); a.rd('d', 0, d, clr=True); a.out('L'); return finish(a)
def drive_echo(ms=375, g=(5, 5, 7, 7), z=(4, 4, (5, 6), (5, 6)), fb=((2,), (1,), (2,), (1,)), wide=7):
    """the echo goes round through the average of two samples (darker each time); left side comes a little earlier than the right"""
    a = amp(g, z); d = round(ms * 32); a.cell('d', d + 1); half = [[x + 1 for x in f] for f in fb]
    a.rd('d', half, d); a.rd('d', half, d + 1); a.wr('d'); a.out('R'); a.rd('cp', 0, clr=True); a.rd('d', fb, d - round(wide * 32)); a.out('L'); return finish(a)
def drive_slap(): return drive_echo(115, wide=11)
def smear(a, names, ks):
    """all-pass sections in a row (each turns the sound round once): v = -(x/2 + x[k] + v[k]/2). names[0] takes the sum, the last result is left in the sum. 3 steps each"""
    for x, v, k in zip(names, names[1:], ks): a.wr(x, 1, clr=True); a.rd(v, 1, k); a.rd(x, 0, k, inv=True)
def more(a, names, ks):
    """smear() going on later in the program: names[0] is already in memory, the last result goes to memory too"""
    for i, (x, v, k) in enumerate(zip(names, names[1:], ks)):
        if i: a.wr(x, 1, clr=True)
        else: a.rd(x, 1, clr=True)
        a.rd(v, 1, k); a.rd(x, 0, k, inv=True)
    a.wr(names[-1])
def ring(a, src, send, k1, k2, d1, d2, g=(1, 2), damp=True, out=(), n='z', dsrc=0):
    """reverb as one ring: smear, delay 1, smear, delay 2, back. g = what is left after each half round. Delay lines n+'1' and n+'2'. With damp half of g goes through the next sample too = darker each round.
    send = shift of the input. A half round with an odd number of sections turns the sound round: use an even number in total"""
    A = [n + 'a%d' % i for i in range(len(k1) + 1)]; B = [n + 'b%d' % i for i in range(len(k2) + 1)]; A[-1], B[-1] = n + '1', n + '2'
    for names, ks, d in ((A, k1, d1), (B, k2, d2)):
        for i, x in enumerate(names): a.cell(x, max([d + 1 if i == len(names) - 1 else 0] + ([ks[i]] if i < len(ks) else []) + ([ks[i - 1]] if i else [])))
    e = masks([list(x) for x in g] if isinstance(g[0], (list, tuple)) else list(g)); h = {x + 1: m for x, m in e.items()}
    for names, ks, (y, d) in ((A, k1, (B[-1], d2 - 1)), (B, k2, (A[-1], d1))):
        if damp: a.rd(y, h, d, clr=True); a.rd(y, h, d + 1)
        else: a.rd(y, e, d, clr=True)
        a.rd(src, send, dsrc); smear(a, names, ks); a.wr(names[-1])
def loop3(a, ks, d, g, n='z'):
    """a small reverb in three pieces that fit in the gaps between the outputs: one delay with three smearing sections. The odd turn-round makes the loop negative = no hum builds up. Piece 0 adds the reverb's own end to the sum it finds.
    g = two lists of shifts: how much of the delay's end and of the sample after it (the second one makes each round darker)"""
    A = [n + '0', n + '1', n + '2', n]; [a.cell(x, max(d + 1 if i == 3 else 0, ks[i] + 1 if i < 3 else 0, ks[i - 1] + 1 if i else 0, 1)) for i, x in enumerate(A)]
    def p0(): a.rd(n, g[0], d); a.rd(n, g[1], d + 1); a.wr(A[0])
    def p1(): a.rd(A[0], 1, clr=True); a.rd(A[1], 1, ks[0]); a.rd(A[0], 0, ks[0], inv=True); smear(a, A[1:3], ks[1:2]); a.wr(A[2])
    def p2(): a.rd(A[2], 1, 1, clr=True); a.rd(n, 1, ks[2]); a.rd(A[2], 0, ks[2] + 1, inv=True); a.wr(n)
    return p0, p1, p2
def drive_space(ks, d, g, taps, gains=(5, 5, 7, 7), mix=((2,), (1,), (2,), (1,)), z=(4, 4, (5, 6), (5, 6))):
    a = amp(gains, z); p0, p1, p2 = loop3(a, ks, d, g); p0(); a.rd('cp', 0, clr=True); a.rd('z', mix, taps[0]); a.out('R'); p2(); a.rd('cp', 0, clr=True); a.rd('z', mix, taps[1]); a.out('L'); p1(); return finish(a)
def drive_room(): return drive_space((347, 593, 911), 1999, ((2,), (2,)), (113, 1033))
def drive_hall(): return drive_space((683, 1129, 1597), 5903, ((2,), (2,)), (389, 3391))
def fold(a):
    """-|x| / 2 of 'm', minus its slow average (160 Hz), left in 'o'. Needs N = -32768 = twice the follower place, which stops exactly there"""
    a.cell('N'); a.wr('N'); a.rd('m', 0, clr=True); a.rd('N', 0); a.wr('t', 0, clr=True, inv=True); a.rd('N', 0); a.rd('m', 1)
    a.cell('dc'); a.rd('dc', 0, 1); a.cell('o'); a.wr('o', 5, clr=True, inv=True); a.rd('dc', 0, 1); a.wr('dc')
def octave(g=(7, 7, 7, 7), dry=((), (4,), (3,), (2,)), z=(4, 4, 4, 4)):
    """OCTAVE UP: folds the lower half of the wave up, then the same drive + speaker. dry = how much of the normal note goes in with it"""
    a = begin(); follow(a, extra=0); fold(a); a.rd('o', 0, clr=True); a.rd('m', [list(x) for x in dry]); [a.wr('t', step(g, j)) for j in range(max(g))]; size(a, z); limit(a); cab(a); return a
def drive_octave(echo=0, fb=((1,), (1,), (1,), (1,))): return tail(octave(), echo, fb, right=False)
def tremolo(speeds=((13, 14), (12,), (12, 13), (12, 13)), g=(6, 6, 6, 6), z=(3, 3, 3, 3), deep=((4,), (4,), (4,), (3,))):
    """MOVES WITHOUT THE CPU: a triangle made in the chip pulls the limiter down and up. tri = tri + sq / 2^k; sq turns round when tri has gone 32768 up or down"""
    a = begin(); follow(a); a.cell('tri'); a.cell('Q'); a.rd('tri', deep, 1); a.wr('Q'); a.cell('h'); a.rd('m', [1, 2], 1, clr=True, inv=True); a.rd('m', 0); a.wr('h', step(g, 0)); [a.wr('t', step(g, j)) for j in range(1, max(g))]; size(a, z); limit(a, 'Q'); cab(a)
    a.cell('sq'); a.rd('sq', [list(x) for x in speeds], 1, clr=True); a.rd('tri', 0, 1); a.wr('tri'); a.rd('cp', 0, clr=True); a.out('R')
    a.rd('tri', 0, clr=True, inv=True); a.rd('sq', 1, 1); a.rd('R', 1); a.dbl('t', 3); a.wr('sq'); a.rd('cp', 0, clr=True); a.out('L'); return finish(a)
def howl(d, k, loop=((4,), (4, 6), (4, 5), (3,)), g=(4, 4, 4, 4), z=(4, 4, 4, 4), send=1):
    """FEEDBACK: drive -> speaker -> 'the air' (d samples) -> a narrow band round 16000 / k Hz -> limited to the level of the note -> back into the air.
    The loop is a bit over 1 for the best fitting harmonic, so that one grows out of the note while it rings; the limiter keeps it bounded and lets it die with the note.   loop = its strength per T"""
    a = amp(g, z, twice=True); [a.cell(n) for n in ('x', 'p', 'q')]; a.cell('u', d + k + 1)
    a.rd('u', 0, d + k, clr=True, inv=True); a.rd('u', 0, d); a.rd('cp', send); a.wr('t', [list(x) for x in loop], clr=True); a.wr('x'); a.rd('cp', 1, clr=True); a.rd('u', 0, 1); a.out('R')
    a.rd('x', 0, clr=True); a.rd('p', [1, 2], 1); a.wr('p'); a.rd('q', 1, 1); a.wr('q'); a.rd('cp', 1, clr=True); a.rd('u', 0, 1); a.out('L')
    a.rd('q', 0, clr=True); limit(a); a.wr('u'); return finish(a)
def howl_low(): return howl(1700, 20)
def howl_high(): return howl(1700, 10)
def clean4(a, side, name=None, mix=None, d=0):
    """the clean sound of one side x4 (= as loud as the real clean path, -0.8 dB) with 4 x mix of a cell in it"""
    a.rd('r' if side == 'R' else 'l', 0, clr=True); a.rd(name, mix, d) if name else 0; a.dbl('t', 2); a.out(side)
def air(a, n, d, k, loop, send, src='m', part=0):
    """one feedback voice on a clean sound: air (d samples) -> loop gain -> + a bit of the note -> limited to the level of the note -> narrow band round 16000 / k Hz -> air"""
    a.cell(n, d + k + 1); a.cell(n + 'p'); a.rd(n, 0, d + k, clr=True, inv=True); a.rd(n, 0, d); a.wr('t', [list(x) for x in loop], clr=True); a.rd(src, send); limit(a)
    if part: a.cell(n + 'y'); a.wr(n + 'y')
    else: a.rd(n + 'p', [1, 2], 1); a.wr(n + 'p'); a.wr('t', 1, clr=True); a.wr(n)
def clean_howl(v=((1700, 20), (1100, 20)), loop=((2, 5),) * 4, mix=((5,), (4,), (4, 5), (3,)), send=3):
    """CLEAN + FEEDBACK: the guitar stays clean, a flute-like tone grows behind it out of its own harmonics and dies with it. Two voices = one for each side"""
    a = begin(); a.dbl('t', 2); follow(a); air(a, 'u', *v[0], loop, send)
    if len(v) > 1: air(a, 'v', *v[1], loop, send, part=1)
    a.inp('L', 'l', at=32); clean4(a, 'R', 'u', mix, 1); clean4(a, 'L', 'v' if len(v) > 1 else 'u', mix, 1)
    if len(v) > 1: a.rd('vy', 0, clr=True); a.rd('vp', [1, 2], 1); a.wr('vp'); a.wr('t', 1, clr=True); a.wr('v')
    return a.bytes()
def swell(echo=0, z=(0, 1, 2, 3), back=((4,), (4, 6), (3,), (2,)), fb=((2,), (2,), (2,), (2,))):
    """BOWED: the limiter's own level W climbs 1 a sample until it meets the note (1 / 0.5 / 0.25 / 0.13 s), so the pick is gone. min(W + 1, E) is built with the two ends of the number range, N and P"""
    a = begin(); a.dbl('t', 3); follow(a, extra=0); [a.cell(n) for n in ('N', 'P', 'Q', 'W', 'V', 's')]; a.wr('N', 0, clr=True, inv=True); a.wr('P'); a.rd('R', 0, clr=True, inv=True); a.wr('Q'); a.rd('W', 0, 1, inv=True); a.rd('N', 0); a.wr('t', 0, clr=True); a.rd('P', 0); a.rd('Q', 0); a.wr('V', 0, clr=True, inv=True); a.wr('W')
    highpass(a, 0); a.dbl('t', 3); a.wr('t', [[x] for x in z], clr=True); limit(a, 'V'); a.wr('t', [list(x) for x in back], clr=True); a.wr('s')
    a.cell('c', 2); a.cell('cp', 1); d = round(echo * 32); a.cell('d', d + 1) if echo else 0
    a.rd('cp', 0, 1, clr=True); a.rd('d', fb, d - 300) if echo else 0; a.out('R'); a.rd('s', 0, clr=True, inv=True); a.rd('c', 1, 2, inv=True); a.rd('c', 0, 1); a.wr('c'); a.rd('cp', 1, 1); a.wr('cp'); a.rd('d', fb, d) if echo else 0; a.out('L')
    if echo: a.rd('cp', 1, clr=True); a.rd('d', 1, d); a.wr('d')
    return finish(a)
def velcro(bias=((8,), (7,), (7, 8), (6,)), g=(7, 7, 7, 7), z=(4, 4, 4, 4), echo=0, fb=((2,), (2,), (2,), (2,))):
    """VELCRO FUZZ: the wave is pushed off centre before the stop, so it splutters and shuts when the note gets weak. The high-pass behind the limiter takes the push out again"""
    a = begin(); follow(a, extra=0); a.cell('N'); a.wr('N'); a.rd('m', 0, clr=True); a.rd('N', [list(x) for x in bias]); [a.wr('t', step(g, j)) for j in range(max(g))]; size(a, z); limit(a); a.cell('s'); a.wr('s'); highpass(a, None, (1, 2, 3, 4), 's'); cab(a); return tail(a, echo, fb)
def tail(a, echo=0, fb=None, right=True):
    """speaker sound in the sum and in cp -> both outputs, with or without an echo that is worked out after the last output"""
    d = round(echo * 32); a.cell('d', d + 1) if echo else 0; a.rd('d', fb, d - 300) if echo and right else 0; a.out('R')
    if not echo: a.rd('cp', 0, clr=True); a.out('L'); return finish(a)
    a.rd('cp', 0, clr=True); a.rd('d', fb, d); a.out('L'); a.rd('cp', 1, clr=True); a.rd('d', 1, d); a.wr('d'); return finish(a)
def spring(n=13, k=5, d=1500, g=((2,), (2, 4), (2, 3), (2, 3, 4)), mix=((2,), (2,), (1,), (1,)), x=1):
    """SPRING: n short all-passes in a row let the low notes through first and the high ones later, run round and round = the 'boing'. g twice (this sample + the one before) = darker each round. n odd = no hum builds up"""
    a = begin(); N = ['s%d' % i for i in range(n)] + ['z']; [a.cell(q, k + 1) for q in N[:-1]]; a.cell('z', d + k + 1); a.wr('t', x, clr=True); a.rd('z', g, d); a.rd('z', g, d + 1); smear(a, N[:n - 2], [k] * (n - 3)); a.wr(N[n - 3])
    a.inp('L', 'l', at=32); clean4(a, 'R', 'z', mix, 1); more(a, N[n - 3:n - 1], [k]); clean4(a, 'L', 'z', mix, 90); more(a, N[n - 2:], [k, k]); return a.bytes()
def tapsum(a, line, groups, name):
    """groups of taps, the first group ends up the softest: every next group first halves what is there"""
    for i, gr in enumerate(groups):
        if i: a.wr('t', 1, clr=True)
        for j, q in enumerate(gr): a.rd(line, 0, q, clr=not i and not j)
    a.wr(name)
def gated(R, L, ks=(97, 211, 307, 449), x=0, mix=((3,), (2,), (2, 4), (2, 3))):
    """GATED / REVERSE reverb: four smearing sections into one long line, played by a handful of taps in a window and then nothing. No feedback at all, so it always stops"""
    a = begin(); names = ['s%d' % i for i in range(len(ks))] + ['g']; m = max(max(map(max, R)), max(map(max, L))); hist = [ks[0]] + [max(ks[i], ks[i - 1]) for i in range(1, len(ks))] + [max(m, ks[-1])]; [a.cell(q, h + 1) for q, h in zip(names, hist)]; a.cell('sr'); a.cell('sl')
    a.wr('t', x, clr=True); smear(a, names, ks); a.wr('g'); tapsum(a, 'g', R, 'sr'); tapsum(a, 'g', L, 'sl'); a.inp('L', 'l', at=32); clean4(a, 'R', 'sr', mix); clean4(a, 'L', 'sl', mix); return a.bytes()
def pingpong(ms=187, fb=((3,), (2,), (2, 3), (1,)), mix=2):
    """PING-PONG: one dark line, right side hears it half way, left side at the end"""
    a = begin(); d = round(ms * 32); a.cell('d', 2 * d + 1); a.cell('lp'); a.rd('d', fb, 2 * d); a.rd('lp', 1, 1); a.wr('lp', 1, clr=True); a.wr('d'); a.inp('L', 'l', at=32); clean4(a, 'R', 'd', mix, d); clean4(a, 'L', 'd', mix, 2 * d); return a.bytes()
def wide(ks=(131, 307), mix=((4,), (3,), (2,), (2, 3))):
    """WIDE: a smeared copy is added on one side and taken off on the other. Both sides together = the clean sound again, nothing gets lost in mono"""
    a = begin(); names = ['s0', 's1', 'w']; [a.cell(q, h) for q, h in zip(names, (ks[0], max(ks), ks[1]))]; a.cell('v'); a.wr('t', 1, clr=True); smear(a, names, ks); a.wr('w', 0, clr=True, inv=True); a.wr('v'); a.inp('L', 'l', at=32); clean4(a, 'R', 'w', mix); clean4(a, 'L', 'v', mix); return a.bytes()
def drone(notes=(518, 346, 259, 173), mix=((5,), (4,), (3,), (2,)), send=((3,), (3,), (3,), (3,)), keep=((1,), (2, 3, 4))):
    """DRONE: strings that nobody plays, tuned by the delay length (32000 / d Hz). They only ring when the notes you play fit them. keep = 0.9375 a round, a part of it through the next sample = darker as it rings"""
    a = begin(); a.cell('q'); a.wr('t', send, clr=True); a.wr('q')
    for i, d in enumerate(notes): a.cell('b%d' % i, d + 1); a.rd('b%d' % i, keep[0], d - 1, clr=True); a.rd('b%d' % i, keep[1], d); a.rd('q', 0); a.wr('b%d' % i)
    a.cell('sr'); a.cell('sl'); a.rd('b0', 0, clr=True); a.rd('b2', 0); a.wr('sr'); a.rd('b1', 0, clr=True); a.rd('b3', 0); a.wr('sl'); a.inp('L', 'l', at=32); clean4(a, 'R', 'sr', mix); clean4(a, 'L', 'sl', mix); return a.bytes()
def reson(a, n, src, g, y1, y2, d=0):
    """one ringing filter: y = g x + y1 y(-1) - y2 y(-2)"""
    if n not in a.cells: a.cell(n, 2)
    a.rd(n, y2, 2, clr=True, inv=True); a.rd(n, y1, 1); a.rd(src, g, d); a.wr(n)
WAH = ((0, 1, 2, 3, 5, 6), (0, 1, 2, 3, 5), (0, 1, 2, 3), (0, 1, 2, 4))                 # with y2 = 0.9375: 600, 900, 1290, 1830 Hz
def parked_wah(g=(6, 6, 6, 6), z=((7,), (7, 8), (6,), (6,)), y1=WAH, body=((2,), (2,), (1,), (1,)), pre=(1, 2, 3, 4)):
    """PARKED WAH DRIVE: the drive behind a wah pedal that stands still, T = four places of the pedal. 'body' = how much of the plain drive stays under it. The filter runs at half size: its sum may not reach the stop"""
    a = begin(); follow(a); highpass(a, step(g, 0), pre); [a.wr('t', step(g, j)) for j in range(1, max(g))]; size(a, z); limit(a); a.cell('s', 1); a.wr('s'); reson(a, 'w', 's', 0, y1, (1, 2, 3, 4)); a.rd('w', 0, 1, clr=True, inv=True); a.rd('w', 0); a.rd('s', body); a.wr('t', 0); a.out('R'); a.out('L'); return finish(a)
def drone_fuzz(notes=(518, 346), g=(5, 5, 5, 5), z=(4, 4, (5, 6), 5), dry=((0,), (1,), (1,), (1,)), keep=((2,), (2, 3), (2, 3, 4), (2, 3, 4, 5))):
    """DRONE FUZZ: the drive runs into one tuned string on each side (B and F#), T = how long it rings: the buzz of a sitar. keep twice (two samples next to each other) = darker as it rings"""
    a = amp(g, z)
    for i, d in enumerate(notes): a.cell('b%d' % i, d + 1); a.rd('cp', dry, clr=True); a.rd('b%d' % i, keep, d - 1); a.rd('b%d' % i, keep, d); a.wr('b%d' % i); a.out('RL'[i])
    return finish(a)
def shimmer(ks=(683, 1129, 1597), d=5903, g=((2,), (2,)), taps=(389, 3391), mix=((3,), (2,), (1,), (0,)), send=0):
    """SHIMMER: the octave above (wave folded, see fold) goes into a long reverb, the guitar itself stays clean"""
    a = begin(); follow(a, extra=0); fold(a); p0, p1, p2 = loop3(a, ks, d, g); a.rd('o', send, clr=True); p0(); p1(); p2(); a.inp('L', 'l', at=32); clean4(a, 'R', 'z', mix, taps[0]); clean4(a, 'L', 'z', mix, taps[1]); return a.bytes()
# places of the ringing filters. Only sets that die out to real silence (all start values and a small constant input tried): many others keep whistling at -56 dB for ever because of rounding
LOWF = {430: (0, 1, 2, 3, 5, 6, 7), 630: (0, 1, 2, 3, 5, 6), 900: (0, 1, 2, 3, 5), 1290: (0, 1, 2, 3), 1580: (0, 1, 2, 4, 5), 1830: (0, 1, 2, 4)}   # with y2 = (1, 2, 3, 4)
HIGHF = {890: (0, 1, 2, 3), 1280: (0, 1, 2, 4, 5), 1840: (0, 1, 2, 5), 2260: (0, 1, 3, 4, 5)}                                                     # with y2 = (1, 2, 3, 5)
def pair(a, src, g, f1, f2, dry=None):
    """two ringing filters side by side, only the changes of their sum are left (no low rumble). In the sum afterwards"""
    reson(a, 'p', src, g, [LOWF[f] for f in f1], (1, 2, 3, 4)); reson(a, 'q', src, g, [HIGHF[f] for f in f2], (1, 2, 3, 5)); a.cell('o'); a.rd('p', 0); a.wr('o', 0, clr=True, inv=True); a.rd('o', 0, 1); a.rd(src, dry) if dry is not None else None
def body(f1=(630, 900, 430, 1290), f2=(1840, 1840, 1280, 1280), g=4, dry=1, hp=(1, 2, 3, 4), up=3):
    """BODY: a thinned clean sound through two resonances: T = banjo head, dobro cone, little box, old radio"""
    a = begin(); a.cell('m', 1); a.wr('m', 0, clr=True, inv=True); a.rd('m', 0, 1, inv=False); a.cell('h'); a.rd('h', hp, 1); a.wr('h'); pair(a, 'h', g, f1, f2, dry); a.dbl('t', up); a.out('R'); a.out('L'); return finish(a)
def talk(f1=(430, 630, 900, 430), f2=(890, 1840, 1280, 2260), g=(4, 5, 5, 4), z=(7, 7, 7, 7), up=2):
    """TALKING DRIVE: the drive through two mouth resonances, T = oo, eh, ah, ee. oo and ee ring so high that they get one doubling less drive, or the filter's own sum hits the stop. Step Time while a note rings and it speaks"""
    a = begin(); follow(a); a.rd('m', 0, clr=True); [a.wr('t', step(g, j)) for j in range(max(g))]; size(a, z); limit(a); a.cell('s'); a.wr('s'); pair(a, 's', 0, f1, f2); a.dbl('t', up); a.out('R'); a.out('L'); return finish(a)
def chopper(speeds=((13,), (12,), (12, 13), (11,)), g=(6, 6, 6, 6), z=(4, 4, 4, 4)):
    """CHOPPER: like tremolo(), but the square itself opens and shuts the limiter = a kill switch played in time"""
    a = begin(); follow(a); a.cell('tri'); a.cell('sq'); a.cell('Q'); a.rd('sq', 0, 1); a.wr('Q'); a.cell('h'); a.rd('m', [1, 2], 1, clr=True, inv=True); a.rd('m', 0); a.wr('h', step(g, 0)); [a.wr('t', step(g, j)) for j in range(1, max(g))]; size(a, z); limit(a, 'Q'); cab(a)
    a.rd('sq', [list(x) for x in speeds], 1, clr=True); a.rd('tri', 0, 1); a.wr('tri'); a.rd('cp', 0, clr=True); a.out('R')
    a.rd('tri', 0, clr=True, inv=True); a.rd('sq', 1, 1); a.rd('R', 1); a.dbl('t', 3); a.wr('sq'); a.rd('cp', 0, clr=True); a.out('L'); return finish(a)
def several(right, left, g=(4, 5, 6, 8), z=(3, 4, (5, 6), 5), first=0):
    """the drive heard several times: lists of (ms, shift) for each side. WALL = all within 35 ms, BACKWARDS = getting louder over 0.4 s and then nothing"""
    a = amp(g, z); T = right + left; a.cell('d', max(round(m * 32) for m, _ in T) + 1); a.wr('d')
    if first is None: a.rd('d', right[0][1], round(right[0][0] * 32), clr=True); right = right[1:]
    [a.rd('d', e, round(m * 32)) for m, e in right]; a.out('R'); a.rd('d', left[0][1], round(left[0][0] * 32), clr=True); [a.rd('d', e, round(m * 32)) for m, e in left[1:]]; a.out('L'); return finish(a)
def wall(): return several([(13, 1), (29, 1)], [(7, 0), (21, 1), (35, 1)])
def backwards(): return several([(60, 3), (180, 2), (300, 1), (400, 0)], [(120, 3), (240, 2), (340, 1), (440, 0)], first=None)
def climb(a):
    """V = -min(W + 1, E) - 1 for the limiter, W = the level that climbs 1 a sample until it meets the note. The sum must hold twice the follower place (follow(extra=0))"""
    [a.cell(n) for n in ('N', 'P', 'Q', 'W', 'V')]; a.wr('N', 0, clr=True, inv=True); a.wr('P'); a.rd('R', 0, clr=True, inv=True); a.wr('Q'); a.rd('W', 0, 1, inv=True); a.rd('N', 0); a.wr('t', 0, clr=True); a.rd('P', 0); a.rd('Q', 0); a.wr('V', 0, clr=True, inv=True); a.wr('W')
PEAK = tuple(LOWF[f] for f in (630, 900, 1290, 1580))
def bloom(up=3, f=PEAK, y2=(1, 2, 3, 4), gain=0, size2=((8,), (8,), (7,), (7,)), f2=(PEAK[1], PEAK[1], PEAK[2], PEAK[3]), y22=(1, 2, 3, 4), g2=2):
    """BLOOM: the guitar stays clean. A narrow filter picks one of the note's own harmonics (T = four places), it is squared off, faded in by the climbing level and rounded by the same filter again: feedback that grows out of the note and cannot be out of tune"""
    a = begin(); a.cell('x4', 1); [a.wr('x4' if i == 2 else 't', 0) for i in range(up)]; follow(a, extra=0); climb(a); [a.cell(n, h) for n, h in (('w', 2), ('s', 1), ('o', 2), ('h', 0))]; x = 'x4' if up > 2 else 'm'; a.rd(x, 0, 1, clr=True); a.rd('w', y2, 2, inv=True); a.rd('w', f, 1); a.rd(x, 0); a.wr('w'); a.dbl('t', gain); limit(a, 'V'); a.wr('t', size2, clr=True); a.wr('s')
    a.inp('L', 'l', at=32); clean4(a, 'R', 'o', 0, 1); a.rd('o', y22, 2, clr=True, inv=True); a.wr('h'); clean4(a, 'L', 'o', 0, 1); a.rd('h', 0, clr=True); a.rd('o', f2, 1); a.rd('s', g2); a.wr('o'); return a.bytes()
def shadow(up=2, gain=3, size2=((8,), (7,), (6,), (6, 7)), dark=(1, 2, 3), soft=4):
    """SHADOW: the guitar stays clean, behind it a soft round tone at the same pitch is faded in by the climbing level, like a flute that joins in. T = how loud"""
    a = begin(); a.dbl('t', up); follow(a, extra=0); climb(a); [a.cell(n) for n in 'spo']; a.rd('m', 0, clr=True); a.dbl('t', gain); limit(a, 'V'); a.wr('t', size2, clr=True); a.wr('s')
    a.inp('L', 'l', at=32); clean4(a, 'R', 'o', 0, 1); a.rd('p', dark, 1, clr=True); a.rd('s', 0); a.wr('p'); clean4(a, 'L', 'o', 0, 1); a.rd('p', soft, clr=True); a.rd('o', dark, 1); a.wr('o'); return a.bytes()
