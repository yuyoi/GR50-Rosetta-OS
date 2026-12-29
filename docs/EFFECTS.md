# Effects chip v4: 40 new effects

**Emulator only.** Nothing here has run on a real GR-50 yet, and nobody has judged the sound. v3 is what our unit runs today.

Same chip as in the PRO-E: a small fixed computer with 64 steps per sample. `tools/fx4_programs.py` holds the effects, `tools/fx4_layout.py` says which effect sits where.

## v4 layout
Level picks the effect, Time picks the variation. Filter, Hall, Delay, Juno + reverb, Juno and Drive level 4-7 are the ones from v3.

| Type | Level | Time 0-3 | Time 4-7 | Time inside the half does |
|---|---|---|---|---|
| 1 Filter | 0-7 | as v3 | as v3 | level 6-7: the dark settings are 6-12 dB louder |
| 2 Hall, 3 Delay | 0-7 | as v3 | as v3 | |
| 4 Drive | 0 | Amp (speaker, follows the pick) | Amp twice, left/right | crunch, drive, more, full |
| | 1 | Amp + echo 375 ms | Amp + slapback 115 ms | drive or full, each with short/long echo |
| | 2 | Amp in a room | Amp in a hall | drive or full, each with little/much room |
| | 3 | Parked wah | Talking drive | wah 630, 900, 1290, 1830 Hz / oo, eh, ah, ee |
| | 4-7 | v3 drive | v3 drive | |
| 5 Fuzz and feedback (was Flanger) | 0 | Velcro fuzz | + echo | smooth to spluttering |
| | 1 | Octave-up fuzz | + echo on the left | only the octave, to more of the note |
| | 2 | Bowed fuzz | + echo | fades in over 1, 0.5, 0.25, 0.13 s |
| | 3 | Howl | Howl, higher | how hard it feeds back |
| | 4 | Drone fuzz B + F# | Drone fuzz E + B | how long the drone rings |
| | 5 | Clean + bloom | slower and stronger | which overtone blooms: 630, 900, 1290, 1580 Hz |
| | 6 | Tremolo drive | Chopper | 3, 5, 7, 7 Hz (last one deeper) / 2, 5, 7, 10 Hz |
| | 7 | Wall of guitars | Backwards fuzz | crunch, drive, more, full |
| 6 Juno + reverb, 7 Juno | 0-7 | as v3 | as v3 | |
| 8 Body and space (was a second Juno) | 0 | Wide | Wide, roomy | how wide |
| | 1 | Ping-pong 187/375 ms | Ping-pong 250/500 ms | number of repeats |
| | 2 | Spring | Big spring | how much, how long |
| | 3 | Gated reverb | Backwards reverb | how much |
| | 4 | Drone strings B F# | Drone strings E B | how much |
| | 5 | Shimmer, short | Shimmer, long | how much |
| | 6 | Body | Body, stronger | banjo, dobro, little box, old radio |
| | 7 | Shadow (a soft flute-like copy fades in behind) | Shadow, slower | how loud |

**What v4 drops from v3:** the Flanger (type 5), Lo-Fi (type 4 level 0-3) and the second Juno (type 8).

## What the chip can do
| | Limit |
|---|---|
| Work per sample | 64 steps at 32 kHz, 128 additions |
| Echo memory | 512 ms in total, shared by everything in one effect |
| Multiply | no. Only halves, quarters ... added up (shifts) |
| Settings | 4 sets of numbers per program, 128 programs |
| Stop at full scale | yes, and it works as "the smaller of two". The new amp, limiter, octave and slow fade-ins are built from it |
| Follow how loud you play, without the CPU | yes, 5 steps |
| Tremolo without the CPU | yes, but only on a clipped sound |
| Moving delay (chorus, vibrato, pitch shift) | no. Delay times are fixed in the chip |

## Tested in the emulator

- The fast emulator gives the same output as the slow one (`boss_reverb.py`) on all 40 new programs.
- All 512 settings make sound. A loud six-string chord does not clip at the output in any of the new settings.
- The unchanged v3 programs are byte for byte the same.
- A patch change while a chord rings can give up to 5 dB extra for a moment. v3 does the same.

Repeat it: `python -I tools/check_fx4.py`.

## Tried and dropped

- Octave down: fills the whole chip and only follows one note. The synth's own tone an octave down is better.
- Clean tremolo, ring modulator, compressor: they need a real multiply.
- Pitch shift, moving chorus or flanger: the delay times are fixed in the chip. Not without help from the CPU.
