<p align="center"><a href="https://yuyoi.github.io/"><img src="https://yuyoi.github.io/img/rosetta-os-banner.png" width="100%" alt="Rosetta OS, new firmware for old gear: pixel art of the Hex Girl in a dragon hoodie"></a></p>

<p align="center"><a href="https://www.facebook.com/profile.php?id=61598448387037"><img src="https://img.shields.io/badge/Facebook-follow%20Rosetta%20OS-0866FF?logo=facebook&logoColor=white" alt="Follow Rosetta OS on Facebook"></a></p>

# GR-50 Rosetta OS: the Roland GR-50 guitar synth mod (custom firmware, faster tracking, own guitar waves, colour screen)

**Roland GR-50 / GR50** guitar synth from 1989 with new code in its program chips. Notes start sooner, a low B in drop B finally
plays, the sound chips hold our own guitar waves, and an ESP32-S3 inside the case adds a colour screen, Wi-Fi and a phone page.

![Roland GR-50 guitar synth with the Rosetta colour screen in its front panel, lid open](docs/roland-gr-50-rosetta-colour-screen.jpg)
*The first time the colour screen lit up in the front, still on USB power.*

> **Work in progress, one real unit so far.** Every line below says if it runs on that GR-50 or only on the PC. Keep your original chips.

> **Made by JunkSmithWizard (JSW / [yuyoi](https://github.com/yuyoi)) together with Claude (Anthropic's AI).** JSW: the idea, the
> direction, pulling, socketing and burning the chips, the wiring, the full wet mod, the string meter idea, and playing it. Claude:
> reverse engineering, firmware, emulator and tests.

**Legal:** no Roland code or ROM data in this repo. You dump your own chips and the tools patch them on your PC. Don't share dumps
or builds, share this repo.

![Inside the Roland GR-50: Rosetta chips with labels, ESP32-S3, antenna and wiring](docs/roland-gr-50-rosetta-inside.jpg)
*Inside: our OS, wave and effects chips with their labels, the ESP32-S3 in the middle, the antenna through the back.*

## SAM: drop in a sound, play it on the guitar

[![Five sounds, the real one above, the Roland GR-50 below](docs/sam-roland-gr-50.png)](https://cdn.jsdelivr.net/gh/yuyoi/GR50-Rosetta-OS@main/docs/sam-roland-gr-50.mp4)

**[Watch and listen (14 seconds)](https://cdn.jsdelivr.net/gh/yuyoi/GR50-Rosetta-OS@main/docs/sam-roland-gr-50.mp4)**: a seagull and four guitar sounds, each real first, then the GR-50. SAM Drop rebuilds a sound from up to four small waves in the chip and puts it in the synth as a normal patch. [How to use it](docs/SAM_DROP.md)

## Read this first

- **Only OS version 1.10 (Nov. 30, 1988) works.** The builder stops on any other version. 1.14 gave broken letters on the screen of our older board.
- Your OS chips are IC37 (even) and IC36 (odd), two 27C512 in factory sockets. A new OS is two W27C512 and no soldering.
- The wave chips and the effects chip are soldered in. Those parts of the mod need sockets.
- Without the ESP the GR-50 works as before on its own 16x2 screen. The new OS only sends extra data once an ESP asks for it.

## Status

| What | Status |
|---|---|
| OS 0.6: faster note start | **real unit**. How much faster was measured on the PC: 14.3 to 10.2 ms from pick to note, middle value ([details](docs/FAST_START.md)) |
| Drop B: open low B and C start and track | **real unit** for the open low B. Stock ignores them |
| Speed per string, saved in the patch: FAST, SAFE, WILD | FAST on the **real unit**, SAFE and WILD on the PC only |
| OS 0.8: new picks don't wait for the other strings' voices, plus a string meter | PC only, not burned. **Don't burn 0.7**, it can lose MIDI bytes |
| ESP32-S3 inside, colour screen in the stock window, phone page, patch files over Wi-Fi | **real unit** |
| New phone page: effects by name, undo, layers, tuner, set list, backup (`gr50_panel_next`) | PC only, against the real OS in the emulator |
| Nine guitar waves of our own in the drum wave chip | **real unit**, in a chip that also held drums we can't share. The guitars-only chip you can build here has not run in that socket yet |
| Six guitar patches on those waves (`patches/our_six_guitars.syx`) | **real unit** |
| Effects chip v3: filter, hall, delay, lo-fi / drive, flanger, Juno | **real unit**. Drive and delay are played in, the others not judged by ear yet |
| Full wet mod: two resistor legs, effect without the clean sound under it | **real unit**, measured |
| Effects chip v4: 40 new effects, amps, fuzzes, feedback, drones, gated and backwards reverb | PC only ([the list](docs/EFFECTS.md)) |
| [SAM Drop](docs/SAM_DROP.md): any sound file becomes a patch | sounds on the **real unit**, with a chip we can't share. The page runs against the emulator |
| Free SAM wave chip, learned from formulas only | PC only, not burned |
| GR-300 style glide | not started |

## Build the OS

You need Python 3 and a chip programmer (we use a T48).

1. Read both chips twice and compare. Save them as `dumps/os_v1.10/A_EVEN_IC37_v1.10.bin` and `dumps/os_v1.10/B_ODD_IC36_v1.10.bin`.
2. `python tools/build_rosetta.py` writes `build_rom/gr50_rosetta_A_EVEN.bin` (IC37) and `gr50_rosetta_B_ODD.bin` (IC36). This is 0.6, the version in our unit.
3. Burn them on two W27C512 and swap both chips. The version screen says `Rosetta 0.6/1.10`.

Going back is putting your own two chips in again.

## Guitar waves (needs sockets)

Our nine waves go in the A socket, IC25. **Roland's drums live there and go away.** The chip in the B socket stays Roland's, unless you want [SAM](docs/SAM_DROP.md).

1. `SET=set1 python tools/guitar_table.py` writes `build_rom/A_guitar_set1.bin` for a W27E040 / 27C040. Tie pin 1 to pin 32 (+5 V).
2. `SET=set1 python tools/build_rosetta.py` builds the OS with the matching wave list. Chip and OS belong together.
3. `patches/our_six_guitars.syx` holds the six patches. **It overwrites patches I-81 to I-86 and tones i-59 to i-64.** Save yours first.

   Over Wi-Fi: `python tools/gr50_net.py save patches/our_six_guitars.syx old_sounds.syx` saves the same places from your unit, then `python tools/gr50_net.py load patches/our_six_guitars.syx`. Any SysEx program can send it too.

(PowerShell: `$env:SET='set1'` first, then the command without `SET=set1`.)

## Effects chip (needs a socket)

Same chip as in the PRO-E, so it builds on the [PRO-E repo](https://github.com/yuyoi/Rosetta-E-Style-studio-and-Pro-E-mods), cloned next to this one.
**Catch:** the Hall is Roland's program from the PRO-E, so you need a dump of a PRO-E's reverb chip (its IC13). Without it there is no build yet.

1. In the PRO-E repo: `python re/gen_fx.py`. Copy `build/fx/IC13_fx_W27C512.bin` to `build_rom/IC17_PROE_fx_v8.2c_for_W27C512.bin` here.
2. `python tools/build_fx.py build`, then `python tools/build_fx3.py`. Burn `IC17_GR50_fx_v3_for_W27C512.bin`, it goes in IC17.
3. v3 is made for the [full wet mod](docs/HARDWARE.md#full-wet-mod). Factory patches need their effect numbers changed, `tools/make_bank.py` shows which.

## Colour screen and Wi-Fi

An ESP32-S3 N16R8, a 2.79" 428x142 NV3007 screen and four wires to the board. Wiring: [docs/HARDWARE.md](docs/HARDWARE.md#esp32-wiring).

![The colour screen in the stock window of the GR-50 front panel](docs/gr50-screen-in-stock-window.jpg)
*It fits the stock window, no milling.*

![Six views of the GR-50 colour screen: patch, effect name, tuner, big patch name, set list](docs/colour-screens.png)
*The new screen views: string bars, effect names, tuner, big patch name with set list. Drawn on the PC by the `gr50_panel_next` code, not photos.*

![The GR-50 phone page: play, effect, layers and tuner](docs/phone-page.png)
*The new phone page (`gr50_panel_next`), running against the real OS in the emulator.*

- Install arduino-cli, the ESP32 core and LovyanGFX, then `firmware/gr50_panel/build.ps1 -Port COMx`. Hold BOOT the first time.
- The panel makes its own Wi-Fi, `GR50`, page at http://192.168.4.1. Your router goes in at `/home`, new firmware at `/update`.
- That Wi-Fi is open: anyone in range can join it and change the firmware. Set `WIFI_PASS` in `config.h` to lock it.
- For `gr50_panel_next` run `python tools/sim/make_presets.py` first. It takes Roland's tones from your own dump, so don't share that build.

## Try it without a GR-50

`tools/emu/gr50emu.cpp` is a small emulator of the GR-50's computer: it boots the real OS with screen, buttons, MIDI and a model of the string inputs. It makes no sound. Needs your dump and LLVM.

- `clang++ -std=c++17 -O2 tools/emu/gr50emu.cpp -o tools/emu/gr50emu.exe`, then `python tools/emu/test_rosetta.py strings` and `legacy`
- `python tools/sim/gr50_sim.py`: the new phone page and the OS together, at http://127.0.0.1:8050. Needs your own bank as `patches/gr50_rosetta.syx`

## More

[Hardware, chips, wiring, memory map](docs/HARDWARE.md) · [How the notes got faster](docs/FAST_START.md) · [Effects v4](docs/EFFECTS.md) · [SAM Drop](docs/SAM_DROP.md) · [Third party](THIRD_PARTY.md)

Other synths with the same treatment: [Rosetta OS hub](https://yuyoi.github.io/). MIT licence, free, not for sale.
