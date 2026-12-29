"""firmware/gr50_panel_next/presets.h = Roland's 3 x 64 built-in tones (a, b, r), taken from your own OS dump, so the panel can load them into the playing patch.   python -I tools/sim/make_presets.py
Why: a new tone NUMBER in the playing patch (50 00 00) is not heard until the tone's 246 bytes are in the playing tones too (04 00 00 + 246 * k, k = 2 * string + sound). The preset tones cannot be asked for over MIDI.
This is Roland's data: make it from your own dump and don't share it."""
import hashlib, os
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."); m = open(os.path.join(R, "dumps", "os_v1.10", "merged_v1.10.bin"), "rb").read(); assert hashlib.md5(m).hexdigest() == "da99d57ed7fc0d389cdc94546b0a26fd"
T = [m[o + 256 * i:o + 256 * i + 246] for o in (0x10000, 0x14000, 0x18000) for i in range(64)]; assert all(max(t) < 128 and min(t[:10]) >= 32 for t in T)
with open(os.path.join(R, "firmware", "gr50_panel_next", "presets.h"), "w", newline="\n") as f:
    f.write("// Made by tools/sim/make_presets.py from your own OS dump: Roland's tones a01-a64, b01-b64, r01-r64, 246 bytes each. Not for a public repo\n#pragma once\n#include <stdint.h>\nstatic const uint8_t PRESETS[192][246] PROGMEM = {\n")
    for t in T: f.write("{" + ",".join(map(str, t)) + "},\n")
    f.write("};\n")
print("presets.h: 192 tones,", 192 * 246, "bytes")
