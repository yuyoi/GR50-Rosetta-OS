# Third party

| What | Where it is used | Licence |
|---|---|---|
| Guitar-TECHS recordings | `samples/set1`, `sounds/check_wet.npz`, `docs/sam-roland-gr-50.*` | CC BY 4.0, see [samples/CREDITS.txt](samples/CREDITS.txt) |
| "Gull 1" by avphillips, pdsounds.org ([Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Gull_1.ogg)) | `docs/sam-roland-gr-50.*` | public domain |
| MT-32 reverb interpreter by Sergey V. Mikayev | `tools/fx4_emu.c` is a C version of our Python port of it (`boss_reverb.py` in the PRO-E repo) | LGPL-2.1-or-later, that file too |
| NV3007 start-up list from [Arduino_GFX](https://github.com/moononournation/Arduino_GFX) | `firmware/*/nv3007_init.inc` | BSD, notice below |

Everything else here is MIT, see [LICENSE](LICENSE).

**Not included, install yourself:** LovyanGFX, the ESP32 Arduino core, LLVM (for the emulator), numpy + scipy, ffmpeg (for SAM Drop).

**Checked against, no code taken:** Munt (pitch word of the waves), MAME (checksums of the wave ROMs).

## Arduino_GFX (BSD)

Software License Agreement (BSD License). Copyright (c) 2012 Adafruit Industries. All rights reserved.

Redistribution and use in source and binary forms, with or without modification, are permitted provided that the following
conditions are met:

- Redistributions of source code must retain the above copyright notice, this list of conditions and the following disclaimer.
- Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the following
  disclaimer in the documentation and/or other materials provided with the distribution.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING,
BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT
SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS
INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING
NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
