// Picks the GR-50's screen text out of its MIDI OUT. Plain C++, so tools/emu/test_reader.cpp can run it on the PC against the emulator.
//   F0 7D 50 pos c.. F7                      from the Rosetta OS (tools/build_rosetta.py): pos 0-15 = top line, 16-31 = bottom line,
//                                            32-37 = how hard string 1-6 rings, 0-31 (from ROM 0.2 on)
//   F0 41 dev 16 12 52 00 00 tune ctl sum F7 the answer to our one question: which MIDI channel changes patches (0-15, 16 = off)
#pragma once
#include <stdint.h>
struct Reader {
  uint8_t text[32], level[6]; bool meters = false; uint32_t got = 0; int ctl = -1;                // got = one bit per place that has arrived; ctl = -1 until it told us
  uint8_t b[64]; int n = 0; bool in = false;
  Reader() { clear(); }
  void clear() { for (auto& c : text) c = ' '; for (auto& l : level) l = 0; got = 0; meters = false; }
  bool full() const { return got == 0xFFFFFFFFu; }
  bool feed(uint8_t c) {                                           // true = something we show has changed
    if (c >= 0xF8) return false;                                   // real-time bytes can sit inside anything
    if (c == 0xF0) { in = true; n = 0; }
    if (!in) return false;
    if ((c & 0x80) && c != 0xF0 && c != 0xF7) { in = false; return false; }
    if (n < (int)sizeof b) b[n] = c;
    n++;
    if (c != 0xF7) return false;
    in = false; if (n > (int)sizeof b) return false;               // somebody else's long message
    if (n >= 6 && b[1] == 0x7D && b[2] == 0x50) { for (int i = 4, p = b[3]; i < n - 1 && p < 38; i++, p++) if (p < 32) { text[p] = b[i]; got |= 1u << p; } else { level[p - 32] = b[i] & 31; meters = true; } return true; }
    if (n == 12 && b[1] == 0x41 && b[3] == 0x16 && b[4] == 0x12 && b[5] == 0x52 && !b[6] && !b[7]) { ctl = b[9]; return true; }
    return false;
  }
};
