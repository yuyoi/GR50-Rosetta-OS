// Picks what the panel needs out of the GR-50's MIDI OUT. Plain C++, so the PC simulator runs the same code (tools/sim).
//   F0 7D 50 pos c.. F7                      from the Rosetta OS (tools/build_rosetta.py): pos 0-15 = top line, 16-31 = bottom line,
//                                            32-37 = how hard string 1-6 rings, 0-31 (from OS 0.2 on)
//   F0 7D 51 (low high ring) x 6 F7          string meter, only OS 0.7 (tools/build_07.py): low + 32 * high = 0-1023, ring changes when the string gave a new half wave
//   F0 41 dev 16 12 place data.. sum F7      its answers to our questions. 52 00 00 also holds the channel that changes patches (0-15, 16 = off)
//   9n note strength, En low high            what the strings play, for the tuner
#pragma once
#include <stdint.h>
struct Reader {
  uint8_t text[32], level[6]; bool meters = false; uint32_t got = 0; int ctl = -1;                // got = one bit per place that has arrived; ctl = -1 until it told us
  uint16_t raw[6] = {0}; uint8_t ring[6] = {0}; uint32_t rawN = 0, rawAt = 0;                                   // string meter: last reading, how many messages
  void (*onData)(uint32_t at, const uint8_t* d, int n) = nullptr; void (*onNote)(int ch, int note, int vel) = nullptr; void (*onBend)(int ch, int v) = nullptr;
  uint8_t b[300]; int n = 0; bool in = false; uint8_t st = 0, d0 = 0; bool half = false;
  Reader() { clear(); }
  void clear() { for (auto& c : text) c = ' '; for (auto& l : level) l = 0; got = 0; meters = false; }
  bool full() const { return got == 0xFFFFFFFFu; }
  bool feed(uint8_t c) {                                           // true = something we show has changed
    if (c >= 0xF8) return false;                                   // real-time bytes can sit inside anything
    if (c == 0xF0) { in = true; n = 0; st = 0; }
    if (!in) { channel(c); return false; }
    if ((c & 0x80) && c != 0xF0 && c != 0xF7) { in = false; channel(c); return false; }
    if (n < (int)sizeof b) b[n] = c;
    n++;
    if (c != 0xF7) return false;
    in = false; if (n > (int)sizeof b) return false;               // somebody else's long message
    if (n >= 6 && b[1] == 0x7D && b[2] == 0x50) { for (int i = 4, p = b[3]; i < n - 1 && p < 38; i++, p++) if (p < 32) { text[p] = b[i]; got |= 1u << p; } else { level[p - 32] = b[i] & 31; meters = true; } return true; }
    if (n == 22 && b[1] == 0x7D && b[2] == 0x51) { for (int i = 0; i < 6; i++) { raw[i] = b[3 + 3 * i] | b[4 + 3 * i] << 5; ring[i] = b[5 + 3 * i]; } rawN++; rawAt = millis(); return false; }
    if (n > 10 && b[1] == 0x41 && b[3] == 0x16 && b[4] == 0x12) {
      int sum = 0; for (int i = 5; i < n - 1; i++) sum += b[i]; if (sum & 127) return false;       // broken on the way
      uint32_t at = b[5] << 14 | b[6] << 7 | b[7]; if (onData) onData(at, b + 8, n - 10);
      if (at == 0x52u << 14 && n >= 12) { ctl = b[9]; return true; }
    }
    return false;
  }
 private:
  void channel(uint8_t c) {
    if (c & 0x80) { st = c < 0xF0 ? c : 0; half = false; return; }
    if (!st) return; uint8_t k = st >> 4; if (k == 0xC || k == 0xD) return;
    if (!half) { d0 = c; half = true; return; }
    half = false; if (k == 9 && onNote) onNote(st & 15, d0, c); else if (k == 8 && onNote) onNote(st & 15, d0, 0); else if (k == 0xE && onBend) onBend(st & 15, (d0 | c << 7) - 8192);
  }
};
