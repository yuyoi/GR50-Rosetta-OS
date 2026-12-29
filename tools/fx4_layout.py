"""Which program sits where in the v4 effects chip (candidate).   One line = one 256-byte program: (type 1-8, level 0-7, time half 0 = Time 0-3 / 1 = Time 4-7): (name, function, what Time does inside the half)
Everything that is not in this list stays byte for byte as in v3 (types 1, 2, 3, 6, 7 and Drive level 4-7)."""
import sys, os; sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fx4_programs as P
UP3 = ((8,), (8,), (8,), (7,)); AIR1 = ((4, 8), (4, 7), (4, 6), (4, 5)); AIR2 = ((4, 7), (4, 6), (4, 5), (3,)); E_ = (388, 259)                                  # E string 82.5 Hz, B 123.6 Hz
GATE = (((300, 900, 1500), (2100, 2700), (3300, 3900)), ((600, 1200, 1800), (2400, 3000), (3600, 4200))); BACK = (((2000, 4100), (6300, 8200), (10100, 11700)), ((2900, 5200), (7300, 9100), (10900, 12100)))
LAYOUT = {
 (4, 0, 0): ('Amp', P.drive_dry, 'crunch, drive, more, full'),                       (4, 0, 1): ('Amp twice', P.drive_double, 'the same, played twice (L/R)'),
 (4, 1, 0): ('Amp + echo 375 ms', P.drive_echo, 'drive soft/long echo, full soft/long'), (4, 1, 1): ('Amp + slapback 115 ms', P.drive_slap, 'the same'),
 (4, 2, 0): ('Amp in a room', P.drive_room, 'drive little/much, full little/much'),    (4, 2, 1): ('Amp in a hall', P.drive_hall, 'the same'),
 (4, 3, 0): ('Parked wah', P.parked_wah, 'pedal at 630, 900, 1290, 1830 Hz'),          (4, 3, 1): ('Talking drive', P.talk, 'oo, eh, ah, ee'),
 (5, 0, 0): ('Velcro fuzz', P.velcro, 'smooth to spluttering'),                        (5, 0, 1): ('Velcro fuzz + echo', lambda: P.velcro(echo=375), 'the same'),
 (5, 1, 0): ('Octave-up fuzz', P.drive_octave, 'only the octave ... more of the note'), (5, 1, 1): ('Octave-up fuzz + echo left', lambda: P.drive_octave(250), 'the same'),
 (5, 2, 0): ('Bowed fuzz', P.swell, 'fade-in 1 s, 0.5, 0.25, 0.13 s'),                 (5, 2, 1): ('Bowed fuzz + echo', lambda: P.swell(375), 'the same'),
 (5, 3, 0): ('Howl', lambda: P.howl(800, 26, loop=AIR1), 'how hard it feeds back'), (5, 3, 1): ('Howl, higher', lambda: P.howl(600, 20, loop=AIR2), 'how hard it feeds back'),
 (5, 4, 0): ('Drone fuzz B + F#', P.drone_fuzz, 'how long it rings'),                  (5, 4, 1): ('Drone fuzz E + B', lambda: P.drone_fuzz(E_), 'how long it rings'),
 (5, 5, 0): ('Clean + bloom', lambda: P.bloom(2), 'which harmonic: 630, 900, 1290, 1580 Hz'), (5, 5, 1): ('Clean + bloom, slower, stronger', lambda: P.bloom(3, size2=UP3), 'the same'),
 (5, 6, 0): ('Tremolo drive', P.tremolo, '3, 5, 7 times a second, 7 deeper'),       (5, 6, 1): ('Chopper', P.chopper, '2, 5, 7, 10 times a second'),
 (5, 7, 0): ('Wall of guitars', P.wall, 'crunch, drive, more, full'),                  (5, 7, 1): ('Backwards fuzz', P.backwards, 'the same'),
 (8, 0, 0): ('Wide', P.wide, 'how wide'),                                              (8, 0, 1): ('Wide, roomy', lambda: P.wide((431, 997)), 'how wide'),
 (8, 1, 0): ('Ping-pong 187/375 ms', P.pingpong, 'number of repeats'),                 (8, 1, 1): ('Ping-pong 250/500 ms', lambda: P.pingpong(250), 'number of repeats'),
 (8, 2, 0): ('Spring', lambda: P.spring(11), 'little, longer, much, much longer'),     (8, 2, 1): ('Big spring', lambda: P.spring(11, 5, 2500), 'the same'),
 (8, 3, 0): ('Gated reverb', lambda: P.gated(*GATE), 'how much'),                      (8, 3, 1): ('Backwards reverb', lambda: P.gated(*BACK), 'how much'),
 (8, 4, 0): ('Drone strings B F# B F#', P.drone, 'how much'),                          (8, 4, 1): ('Drone strings E B E B', lambda: P.drone((388, 259, 194, 130)), 'how much'),
 (8, 5, 0): ('Shimmer, short', lambda: P.shimmer((347, 593, 911), 2999, taps=(211, 1777)), 'how much'), (8, 5, 1): ('Shimmer, long', P.shimmer, 'how much'),
 (8, 6, 0): ('Body', P.body, 'banjo, dobro, little box, old radio'),                   (8, 6, 1): ('Body, stronger', lambda: P.body(g=3, dry=2, up=2), 'the same'),
 (8, 7, 0): ('Shadow (flute behind)', P.shadow, 'how loud'),                           (8, 7, 1): ('Shadow, slower', lambda: P.shadow(3, soft=5), 'how loud')}
