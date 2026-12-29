# A Roland GR-50 plays a seagull, with no seagull in it

![Three spectrograms: a real seagull, the Roland GR-50 playing it, and the GR-50 playing it with saw and square only](seagull-roland-gr-50.png)

**[Watch and listen (12 seconds)](https://cdn.jsdelivr.net/gh/yuyoi/GR50-Rosetta-OS@main/docs/seagull-roland-gr-50.mp4)**: the real bird, then the GR-50, then the GR-50 with saw and square only.
Or the sound files: [real bird](https://cdn.jsdelivr.net/gh/yuyoi/GR50-Rosetta-OS@main/docs/seagull-real.wav) · [GR-50](https://cdn.jsdelivr.net/gh/yuyoi/GR50-Rosetta-OS@main/docs/seagull-gr-50.wav) · [GR-50, saw and square only](https://cdn.jsdelivr.net/gh/yuyoi/GR50-Rosetta-OS@main/docs/seagull-gr-50-saw-square-only.wav)

Both GR-50 takes are recordings of the real unit from 1989, not a simulation. No sample of the bird is in it. A PC looks at the recording
once, picks eight voices, and then steers them over plain MIDI while the notes sound.

| | |
|---|---|
| Length | 8 cries in 3.3 seconds |
| Voices | 8: four plain, two pairs multiplied with each other (ring modulation) |
| Sent to the synth | 3,144 bytes, sounds and steering together |
| The same thing as a 16 bit, 32 kHz sample | 211,200 bytes, 67 times more |
| Match with the bird, middle of the 8 cries | 6.5 dB, saw and square only 5.6 dB |

The dB number says how much stronger the matching part of the sound is than the error, over the whole spectrum. The last cries reach 8 to 10 dB, the first ones
about 5. So this is a likeness, not a copy: the bird's croak is messier, and the wind is missing. The ear cares more about the movement.

## How it works

1. **Pitch.** Every cry slides up, jumps and falls. That line is read from the recording and sent as pitch bend about every 7 ms, on two MIDI channels.
2. **The croak.** Two voices multiplied with each other give the rough start and end of each cry.
3. **Temporary memory.** The synth plays from a working copy of the tone in RAM, and that copy can be written over MIDI. Every cry gets its own
   volume curves, written in the 130 ms before it.

For the curious, on the GR-50: working copies start at `04 00 00`, one every 246 bytes. In each partial, byte 41 is the level and bytes 49 to 57 are the volume
envelope. On a note that is already sounding, level and hold level follow at once. Filter, pitch and wave are fixed when the note starts.

**The trap:** two SysEx messages back to back do not both arrive in the right place. Leave about 4 ms after each one.

## What it says about the D family

The third recording uses only what the sound chip makes by itself, its saw and its square. No stored waves, no changed ROM. That chip is Roland's LA32 (MB87136A), and
the GR-50 is not the only one that has it:

| Synth | Sound chip | Seagull |
|---|---|---|
| **GR-50** | LA32 | **played, on the real unit** |
| D-50, D-550 | LA32 | should work, not tried |
| D-10, D-20, D-110 | LA32 | should work, not tried |
| D-5 | same generation as the D-10, we have not checked the chip | not tried |
| MT-32 | LA32 | should work, not tried |
| D-70 | a different chip, no LA32 | this method does not carry over as it is |

**Proven: the chip can do it.** Whether each synth's own firmware takes the steering as fast as the GR-50 is still open, and the memory addresses can differ.
Got a D-50, D-110, D-10 or MT-32 and want to be the first? Open an issue.

Where this comes from: the GR-50's service manual names its chip and calls the sound part "D-10/D-20 section". The others are from the notes in [MAME](https://github.com/mamedev/mame)'s drivers.

## Good to know

- Our unit runs Rosetta OS 0.6 with our own wave chips. A stock GR-50 has not been tried. The second recording uses two short waves from a wave chip of ours that is not in this repo.
- The PC has to be there: the steering is live. The scripts are not in this repo yet.
- The bird: "Gull 1" by avphillips, pdsounds.org, public domain ([Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Gull_1.ogg)). First 3.3 seconds, below about 500 Hz filtered out.
- JSW picked the seagull and had the idea to look for the chip's temporary memory and play off it. Claude did the analysis, the steering and the recording.
