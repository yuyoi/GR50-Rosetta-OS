# SAM Drop: any sound onto the guitar

Rosetta SAM (Artificial Wave Synthesis) rebuilds a sound from small stored waves instead of playing a recording. On the GR-50 one patch gets
up to four of them, each with its own volume curve, plus a pitch slide. SAM Drop does that by itself: drop in a sound file, listen, press one button, play it on the strings.
The sound then lives in the GR-50 as a normal patch. No PC while you play.

![Spectrograms of five sounds, the real one above, the Roland GR-50 below](sam-roland-gr-50.png)

**[Watch and listen (14 seconds)](https://cdn.jsdelivr.net/gh/yuyoi/GR50-Rosetta-OS@main/docs/sam-roland-gr-50.mp4)** · [sound only](https://cdn.jsdelivr.net/gh/yuyoi/GR50-Rosetta-OS@main/docs/sam-roland-gr-50.wav)

Every pair is the real sound first, then a real GR-50 from 1989. Nothing was tuned by hand, the program made all five. The gull has its background noise taken out, the program does that too.

![The SAM Drop page](sam-drop.png)

## What has run where

| Part | Status |
|---|---|
| Sounds made by the program | **real unit**, recorded above with **our first SAM chip**. Its waves were learned from sounds we can't share |
| The free SAM chip you build here | **PC only, not burned yet**. Same places, same size, other waves |
| The page and its buttons | against the real OS in the emulator, 17 checks. Not used on a real GR-50 yet |

On 14 test sounds on the PC the free chip came out between 0.8 dB worse and 4.1 dB better than ours.

How close it gets, in dB (how far the error lies under the sound in the spectrum, higher is closer):

| Sound | Free chip, PC | Our chip, real GR-50 |
|---|---|---|
| Seagull | 9.2 | 2.6 |
| Muted string | 11.2 | 5.1 |
| Lead vibrato | 8.5 | 6.9 |
| Harmonic | 16.0 | 13.6 |
| Pinch squeal | 11.4 | 6.2 |

## The free SAM chip

69 small waves of 16 turns with 48 overtones each, a sine, and a few noises. They were learned from 360 made-up instruments that are pure formulas
(strings, reeds, brass, voices, bells, organs, drive). No recording and nothing of Roland's went in. `tools/sam_free.py` holds the formulas, `tools/sam_free_waves.npz` the result.

**It goes in the B socket (IC24). Roland's guitars, basses, pianos and winds live there and go away while it sits there.** Factory patches that use them sound wrong. Your own chip back in = all back. The socket has to be soldered in first.

1. Build the OS as in the [README](../README.md#build-the-os). The chip needs its wave list, the OS itself doesn't change.
2. `python tools/sam_free.py build` writes `build_rom/B_sam_free.bin` (md5 `9f1c7821bed459d4be4a8710d73f1f84`).
3. Burn it on a W27E040. Tie pin 1 to pin 32 (+5 V), see [HARDWARE.md](HARDWARE.md#replacement-chips).

## The program

Needs Python 3 with numpy and scipy, [ffmpeg](https://ffmpeg.org) in the path, and the [ESP32 panel](../README.md#colour-screen-and-wi-fi) in the GR-50: the patch goes over Wi-Fi. Listening works without a GR-50.

1. Double-click `SAM Drop.bat`, or `python tools/sam_drop.py`. The page is http://127.0.0.1:8060 and only opens on that PC.
2. Drop in any sound file. The first 30 seconds are used, split into separate sounds. Click one or drag over a piece.
3. Listen: **Real**, **SAM**, **On the strings** (drop B). Choose octave, name and a place from I-41 to I-48.
4. **Put it on the guitar.** It writes that patch and one tone, i-1 to i-8. What was there is saved first, **Put the old sound back** restores it.

If `gr50.local` is not found, set the address: `SAM_UNIT=http://192.168.4.1 python tools/sam_drop.py`.

Only numbers, no page: `python tools/sam_drop_fit.py FILE` writes `sounds/sam/drop/NAME.wav`.

## Limits

- One patch = one sound, up to 4 seconds. No sentences, no drum loops.
- One slide with four points. A vibrato comes out as one bend, look at the lead above.
- Best on sounds with a clear note. Drums and rough bird cries get crunchy (snare and hi-hat 3 to 4 dB).

## How it works

Finds the note over time, fits the slide, then picks the four waves or noises that explain the sound best, in five or six different ways. Every try is played through a PC model of the sound chip (`tools/patch_lab.py`), and the closest one wins.

The model follows what we measured on the real unit, for example: a pitch curve starts 6.5 ms late, and a time value T lasts 5.23 ms x 2^(T/8).

## Credits

- Seagull: "Gull 1" by avphillips, pdsounds.org, public domain ([Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Gull_1.ogg)).
- Guitar sounds: Guitar-TECHS, CC BY 4.0, see [samples/CREDITS.txt](../samples/CREDITS.txt). Cut and driven by us, then played by the GR-50. The demo files stay under CC BY 4.0.
