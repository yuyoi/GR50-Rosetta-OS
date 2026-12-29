# GR-50 hardware notes

From the service manual, our own unit (old board type, OS 1.10) and the disassembled OS. "Not tried" means read from paper or code only.

## Chips

| Place | Chip | What it does |
|---|---|---|
| IC34 | 80C196KA, 12 MHz (MCS-96) | the CPU. Its A/D reads the level of every string |
| IC32 | Oki M75H016 | gate array that times the peaks of each string. The CPU works out the pitch |
| IC23 | LA32 | the synth, as in the D-10 / D-110 family, 32 voices |
| IC37 + IC36 | 2x 27C512, socketed | the OS. IC37 = "A EVEN", IC36 = "B ODD". Split a 128 KB image into even and odd bytes before burning |
| IC25 = A socket | HN62304BPC99, 512 KB | wave ROM, pages 0-127: attacks, drums, loops |
| IC24 = B socket | HN62304BPD10, 512 KB | wave ROM, pages 128-255: guitars, basses, pianos, winds |
| IC18 + IC17 | HG61H20R36F + 32 KB ROM | the effects chip and its programs. Same chip as in the PRO-E |
| IC33 | HG61H15B72F | banks, buttons, 16x2 screen |
| IC38 + IC35 | RAM with battery | 64 patches, 64 tones |

IC24, IC25 and IC17 hold the same data as the D-110's chips with the same Roland numbers (read from both and compared).

**Trap:** we mixed the two wave files up once, and the guitars played drums. Check a dump by its content, not its file name.

## Replacement chips

| Socket | Use | Watch out |
|---|---|---|
| IC37, IC36 | W27C512 | nothing to change |
| IC25, IC24 | W27E040 / 27C040 | pin 1 is not connected on the board, the new chip needs it on +5 V: tie pin 1 to pin 32 |
| IC17 | W27C512 with the 32 KB image twice | nothing to change |

![Which legs to tie together on the two GR-50 wave chips](wave-chips-pin-1.jpg)
*Pin 1 to pin 32 on both wave chips.*

No sound while the notes still show on the screen: look at IC17 first. Ours was loose in its socket.

## Full wet mod

Stock, the effect always lies on top of the clean sound. **Cut one leg of R64 and one leg of R60** and a sound with the effect on goes through the effects chip only. No wire needed.

![R60 and R64 on the GR-50 board, with the leg to cut marked](full-wet-mod.jpg)
*Cut at the red crosses, the end next to the printed names. R59, R61, R62 and R63 stay.*

Measured with a delay: nothing up front (-65 dB), only the echo after 0.35 s. With the effect switched off the sound is clean as before.

The catch: with the legs cut, Roland's own reverbs lose their clean sound too, and everything gets quieter. Effects chip v3 mixes the clean sound back in where it belongs and boosts every effect.

## ESP32 wiring

The ESP runs on the GR-50's own 5 V and talks over its MIDI lines at 31250 baud. Both wires share the lines with the MIDI jacks.

| From | To |
|---|---|
| CN5 pin 2 (+5 V, the old screen's plug) | ESP 5V |
| CN5 pin 1 (ground) | ESP GND |
| CPU MIDI out: input leg of Q7 | 1 k to GPIO 4, and 2.2 k from GPIO 4 to ground |
| GPIO 5 | 1N5819, stripe towards the ESP, to the left leg of R19 (the net of IC3 pin 6) |

![5 V and ground for the ESP32 from CN5 on the GR-50 board](wiring-power.jpg)
*Power: the +5 V pin is the front one at the little triangle, ground is right behind it. Measure before you connect.*

![Both MIDI wires between the GR-50 board and the ESP32-S3](wiring-midi.jpg)
*The two MIDI wires. The pink crosses are 5 V, stay off them.*

- **The switch on the back must be on MIDI.** On RRC the ESP can listen but not send.
- Don't send from the back MIDI IN and the phone at the same moment, nothing sorts out two senders.
- After an answer the GR-50 ignores a question for about 0.15 s.

Screen, SPI: SDA 13, SCL 14, CS 10, DC 11, RST 12, backlight 9. The screen board fits the stock window without milling. The stock 16x2 may come out, the OS doesn't wait for it.

![The eight wires from the screen to the ESP32-S3](wiring-screen.png)
*Screen to ESP, eight wires. The screen runs on 3V3. The ESP pin 5V is only for the power from CN5 above.*

## Memory map

| CPU address | What |
|---|---|
| 0x0000-0x7FFF | fixed ROM, same as file offset |
| 0x8000-0xBFFF | 16 KB window, bank register at port 0x0100. ROM bank n = file offset n * 0x4000. 0x10-0x13 = RAM, 0x30 / 0x31 = memory card |
| 0xC000-0xFFFF | RAM |

- Reset 0x2080. The main loop starts around 0x12C6. The pitch tracking lives in bank 3 (0xA65D and up).
- Wave list: file offset 0x8400, 256 entries of 12 bytes: name (8), page, length code, pitch word.
- OS 1.10 fills its empty space with random bytes, the same byte in both chips. That is how the builder knows a place is free.
- Notes over MIDI play the synth without a guitar, on channels 1, 2 and 10.

## SysEx

Roland ID 41, model 16. Every address is three 7-bit bytes.

| Address | What |
|---|---|
| 50 00 00 | the patch that is playing, 188 bytes |
| 51 00 00 + 188 * n | patch n |
| 08 00 00 + 256 * n | internal tone n, 246 bytes |
| 52 00 0D-12 | sensitivity of strings 1-6 (seen to work, not looked up in the manual) |
| 50 01 14 + 3 * string | Rosetta only: note start. 1 = FAST, 65 = SAFE, 3 = WILD. Roland's MIDI OUT on/off byte |

## Rosetta's extra messages

| Direction | Bytes | Meaning |
|---|---|---|
| ESP to GR-50 | FD | I'm here, send the whole screen |
| GR-50 to ESP | F0 7D 50 pos c.. F7 | 1 to 4 characters at pos 0-31, or string level 0-31 at pos 32-37 |
| ESP to GR-50 | F9 | OS 0.8: send the string meter for about 2 seconds |
| GR-50 to ESP | F0 7D 51 (low high ring) x 6 F7 | string meter, string 1 first, low + 32 * high = 0-1023 |

Until the first FD nothing extra is sent.
