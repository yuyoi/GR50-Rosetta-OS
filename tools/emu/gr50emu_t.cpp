// Small GR-50 emulator: 80C196KA core + ROM banks + RAM + LCD + MIDI UART. Enough to boot the OS and test our patches on the PC.
// NOT modelled: the LA chip, pitch chip and reverb (reads give FF/RAM), exact instruction timing (about 1 us per instruction), HSI/HSO pins.
// Real strings: "string N FILE GAIN [rate]" plays a recording (raw float32, mono) into string N through a model of the pitch circuit (schematic p10: low pass IC44/45, peak finders IC46/47, level hold IC48, pitch chip IC32).
//   GUESSED in that model: pitch chip status bit 4 = "positive peak" (the OS reads no level then), a new half wave overwrites an unread one, noise floor 3 mV. "guess HISS HUM READ" changes them (volts after the first filter, 50 Hz hum; READ 1 = levels at the other half wave, 2 = at both). "watch 1" prints every note on/off and pitch change with its time, "watch 2" every half wave too (string, time, length, polarity, level), every level reading and pick; "watch 3" every pass of the main loop.
//   gr50emu rom.bin script.txt        script lines:  run MS | key ROW BIT 0/1 | midi HEX.. | lcd | gaps | tx | note TEXT | touched LO HI | regs
//                                                        | pluck STRING(1-6) PEAK(0-255) DECAY_MS PITCH | peek LO HI | poke ADDR VAL | txt (MIDI OUT with times)
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cstdint>
#include <cmath>
#include <vector>
#include <string>
#include <deque>
#include <fstream>
#include <sstream>
#include <iostream>
#include <algorithm>
typedef uint8_t u8; typedef uint16_t u16; typedef uint32_t u32; typedef int32_t s32; typedef int16_t s16; typedef int8_t s8;
static u8 rom[0x20000], ram[0x4000], bram[0x10000], R[256]; static u8 rd[0x10000], wr[0x10000]; static u16 wpc[0x10000];
static u16 pc = 0x2080, bank = 0; static bool Z, N, V, VT, C, I, ST; static u8 &IM = R[8];
static u8 pend = 0, pend1 = 0, mask1 = 0, spstat = 0, rxbuf = 0, key[3] = {0xff, 0xff, 0xff}, wsr = 0; static uint64_t now = 0;       // now = microseconds
static uint64_t txDone = 0, adDone = 0, rxNext = 0; static u16 adres = 0; static u8 adch = 0; static std::deque<u8> rx; static std::vector<std::pair<uint64_t, u8>> tx;
static char lcd[33]; static std::vector<u8> lbuf; static int cursor = 0; static u32 lcdWrites = 0, txEat = 0; static bool noirq = false, dead = false; static u32 badBank = 0;
static double pkV[6], pkT[6]; static int pkN[6]; static uint64_t pkAt[6];                    // the guitar. The pitch chip is missing, so this plays the engine's part: at the top of the main loop, silence and 5 ms "pick seen" (re9), then pitch C310, velocity C330 and level C320
static u8 env(int s) { if (s > 5 || pkV[s] <= 0) return 0; double t = (now - pkAt[s]) / 1000.0, v = pkV[s]; for (; t > pkT[s] && v > 1; t -= pkT[s]) v /= 2; v *= 1 - t / pkT[s] / 2; return v < 1 ? 0 : (u8)v; }
static bool pkNew[6]; static void guitar() { for (int s = 0; s < 6; s++) if (pkV[s] > 0) { u8 e = env(s) / 2; if (pkNew[s] || now - pkAt[s] < 5000) { pkNew[s] = false; ram[0x320 + s] = 0; R[0xe9] |= 1 << s; continue; }      // always at least one silent pass
    R[0xe9] &= ~(1 << s); if (!ram[0x320 + s]) { ram[0x330 + s] = (u8)(pkV[s] / 2); ram[0x310 + 2 * s] = 0; ram[0x311 + 2 * s] = pkN[s]; } ram[0x320 + s] = e; if (!e) pkV[s] = 0; } }
// ---- the pitch circuit. One step = 1/192000 s; volts; levels: 5 V = 255
static const double RATE = 192000; static bool analog = false; static int watch = 0;
struct Str { std::vector<float> in; double rate = 48000, gain = 0; uint64_t t0 = 0; double v1 = 0, p = 0, lx = 0, xa = 0, xb = 0, e = 0, last = 0; int pol = -1; bool pend = false, ovf = false; u16 val = 0; u8 ppol = 0; } S6[6];
static u8 oldLv[6]; static u16 oldPer[6]; static u32 rng = 1; static double anT = 0;
static double hiss = 0.003, hum = 0; static int polRead = 0; static double noise() { rng = rng * 1664525u + 1013904223u; return ((rng >> 8) / 16777216.0 - 0.5) * 2; }
static void event(int k, int pol, double t) { Str& q = S6[k]; if (pol == q.pol) return; double d = (t - q.last) * 1.5e6; q.pol = pol; q.last = t; q.val = d > 65535 ? 65535 : (u16)d; q.ovf = d > 65535; q.ppol = pol; q.pend = true; pend1 |= 0x20; if (watch > 1) printf("HW %d %.3f %u %d %.0f\n", k + 1, t * 1000, q.val, pol, std::min(255.0, q.e * 51)); }
static double bleed1 = 0, bleed2 = 0;                    // JSW's idea: every pickup coil also hears the strings next to it (bleed1) and two away (bleed2), as a share of their signal
static void circuit() {
  static const double C3[6] = {1e-9, 1.5e-9, 1.8e-9, 2.2e-9, 3.3e-9, 3.9e-9}, C4[6] = {10e-9, 15e-9, 18e-9, 22e-9, 33e-9, 39e-9}; double h = 1 / RATE; static double ON[6], HOLD = 0; if (!HOLD) { HOLD = 1 - exp(-h / 22e-6); for (int k = 0; k < 6; k++) ON[k] = 1 - exp(-h / (1e3 * C4[k])); }
  for (; anT * 1e6 < (double)now; anT += h) { double coil[10] = {0}; for (int k = 0; k < 6; k++) { Str& q = S6[k]; if (q.in.empty()) continue; double at = (anT - q.t0 / 1e6) * q.rate; size_t i = (size_t)std::max(0.0, at); if (at >= 0 && i + 1 < q.in.size()) coil[k + 2] = q.gain * (q.in[i] + (q.in[i + 1] - q.in[i]) * (at - i)); }
    for (int k = 0; k < 6; k++) { Str& q = S6[k]; if (q.in.empty() && !bleed1) continue; double x = (noise() * hiss + hum * sin(anT * 314.159)) / 6.67 + coil[k + 2] + bleed1 * (coil[k + 1] + coil[k + 3]) + bleed2 * (coil[k] + coil[k + 4]);
    q.v1 -= h * (x / 27e3 + q.p / 180e3) / C3[k]; q.p += h * (q.v1 - q.p) / (18e3 * C4[k]); double d = q.p - q.lx, leak = h / (220e3 * C4[k]), on = ON[k]; q.lx = q.p;      // low pass, gain 6.7 | two caps that follow the peaks: 1k while charging, 220k otherwise
    q.xa += d; q.xa -= q.xa * leak; q.xb += d; q.xb -= q.xb * leak; if (q.xa < 0) { q.xa -= q.xa * on; event(k, 0, anT); } if (q.xb > 0) { q.xb -= q.xb * on; event(k, 1, anT); }
    if (q.xa > q.e) q.e += (q.xa - q.e) * HOLD; if ((anT - q.last) * 1.5e6 > 65535 && !q.ovf) { q.ovf = true; q.val = 65535; q.pend = true; pend1 |= 0x20; } } }
}
static void look() { for (int k = 0; k < 6; k++) { u8 l = ram[0x320 + k]; u16 p = ram[0x300 + 2 * k] | ram[0x301 + 2 * k] << 8; if (!l != !oldLv[k]) printf("%s %d %.3f %u %d\n", l ? "ON" : "OFF", k + 1, now / 1000.0, p, l); else if (l && p != oldPer[k]) printf("PER %d %.3f %u\n", k + 1, now / 1000.0, p); oldLv[k] = l; oldPer[k] = p; } }
static uint64_t gapAt = 0; static bool gapOpen = false; static u32 gapW = 0, gapN = 0, gapMax = 0, gapDirty = 0, gapIrq = 0; static bool inIrq = false, gapHit = false; static u16 irqSp = 0; static uint64_t irqAt = 0, irqT = 0; static uint64_t gapSum = 0;      // from the last character (0x300) to its position (0x380): the real screen loses letters if anything of ours runs in between
static u32 timer() { return (u32)(now * 3 / 4); }
static void die(const char* w, int v) { printf("STOP: %s %x at pc %04x bank %x\n", w, v, pc, bank); dead = true; }
static u8 *win(u16 a, bool w) {                                      // 8000-BFFF
  u32 o = a - 0x8000; if (bank < 8) return w ? nullptr : &rom[bank * 0x4000 + o]; if (bank >= 0x10 && bank < 0x14) return &bram[(bank - 0x10) * 0x4000 + o];
  static u8 ff; ff = 0xff; if (bank != 0x30 && bank != 0x31) badBank++; return w ? nullptr : &ff;
}
static u8 r8(u16 a) {
  if (a < 0x100) switch (a) {
    case 0: case 1: return 0; case 2: return (adDone ? 8 : 0) | adch | (adres & 0xc0); case 3: return adres >> 8; case 6: return 0; case 7: return rxbuf; case 9: return pend;
    case 0xa: return timer(); case 0xb: return timer() >> 8; case 0xc: case 0xd: return 0; case 0xe: return 0xff; case 0x11: { u8 s = spstat; spstat &= ~0x60; return s; }
    case 0x12: return pend1; case 0x13: return mask1; case 0x14: return wsr; case 0x15: return 0; case 0x16: return 0; case 0x17: return 0; default: return R[a]; }
  if (analog && a >= 0xc00 && a < 0xc0e) { if (a >= 0xc0c) { for (int k = 0; k < 6; k++) if (S6[k].pend) return a & 1 ? 0 : k | (polRead == 2 ? 0 : S6[k].ppol ^ polRead) << 4 | S6[k].ovf << 5; return 0xff; } Str& q = S6[(a - 0xc00) / 2]; if (a & 1) { q.pend = false; return q.val >> 8; } return q.val; }
  if (a < 0x1000) { if (a == 0x380) return 0; if (a == 0x21c) return key[0]; if (a == 0x21a) return key[1]; if (a == 0x216) return key[2]; return 0xff; }
  if (a < 0x8000) return rom[a]; if (a < 0xc000) return *win(a, false); rd[a] = 1; return ram[a - 0xc000];
}
static void place(int at) { for (u8 c : lbuf) { int p = (at & 0x40 ? 16 : 0) + (at & 0x3f); if ((at & 0x3f) < 16) lcd[p] = c >= 32 && c < 127 ? c : c < 8 ? '#' : '?'; at++; } lbuf.clear(); cursor = at; }
static void w8(u16 a, u8 v) {
  if (a < 0x100) { switch (a) {
    case 0xf: R[0xf] = v; if (v & 0x80 && (v & 7) < 6) S6[v & 7].e = 0; return; case 0: case 1: return; case 2: adch = v & 7; adDone = now + 25; return; case 7: txDone = now + 320; tx.push_back({now, v}); return; case 9: pend = v; return; case 0xa: case 0xb: return;
    case 0x11: R[0x11] = v; return; case 0x12: pend1 = v; return; case 0x13: mask1 = v; return; case 0x14: wsr = v; return; default: R[a] = v; return; } }
  if (a >= 0x1000 && !inIrq) gapW++;
  if (a == 0x300) { gapAt = now; gapOpen = true; gapW = 0; gapHit = false; irqT = 0; } else if (a == 0x380 && gapOpen) { u32 g = (u32)(now - gapAt - irqT); if (gapHit) gapIrq++; gapOpen = false; gapN++; gapSum += g; gapMax = std::max(gapMax, g); if (gapW) gapDirty++; }
  if (watch > 3 && a >= 0x200 && a < 0xc00 && a != 0x300 && a != 0x380) printf("CHIP %.3f %04x %02x pc %04x\n", now / 1000.0, a, v, pc);
  if (a < 0x1000) { if (a == 0x100) bank = v; else if (a == 0x300) { lbuf.push_back(v); lcdWrites++; } else if (a == 0x380) { if (v & 0x80) place(v & 0x7f); else if (v == 1) { memset(lcd, ' ', 32); lbuf.clear(); } else if (v & 0x40) lbuf.clear(); else if (!lbuf.empty()) place(cursor); } return; }
  if (a < 0x8000) { die("write to ROM", a); return; } if (a < 0xc000) { if (u8* p = win(a, true)) *p = v; return; }
  if (watch > 1 && a >= 0xc21a && a < 0xc220) printf("LV %d %.3f %d\n", a - 0xc219, now / 1000.0, v); if (watch > 1 && a >= 0xc232 && a < 0xc238) printf("PICK %d %.3f\n", a - 0xc231, now / 1000.0); if (watch > 2 && a == 0xc340) printf("LOOP %.3f\n", now / 1000.0);
  if (!(pc >= 0x1100 && pc <= 0x1108) && !(pc >= 0x2247 && pc <= 0x2251) && !(pc >= 0x227c && pc <= 0x2286)) { if (!wr[a]) wpc[a] = pc; wr[a] = 1; } ram[a - 0xc000] = v;
}
static u16 r16(u16 a) { a &= ~1; if (a == 0xa) return timer(); return r8(a) | r8(a + 1) << 8; }
static void w16(u16 a, u16 v) { a &= ~1; if (a == 0x18) { R[0x18] = v; R[0x19] = v >> 8; return; } w8(a, v); w8(a + 1, v >> 8); }
static u16 sp() { return R[0x18] | R[0x19] << 8; } static void push(u16 v) { u16 s = sp() - 2; w16(0x18, s); w16(s, v); } static u16 pop() { u16 s = sp(), v = r16(s); w16(0x18, s + 2); return v; }
static u8 f8() { return r8(pc++); } static u16 f16() { u16 a = f8(); return a | f8() << 8; }
static u16 psw() { return (Z << 15 | N << 14 | V << 13 | VT << 12 | C << 11 | I << 9 | ST << 8) | IM; } static void setpsw(u16 p) { Z = p >> 15 & 1; N = p >> 14 & 1; V = p >> 13 & 1; VT = p >> 12 & 1; C = p >> 11 & 1; I = p >> 9 & 1; ST = p >> 8 & 1; IM = p; }
struct Op { bool imm; u32 v; u16 a; };                                // last operand: immediate value or address
static int eaX = 0, lastOp = 0, lastN = 0; static u16 lastAt = 0;      // clock counts (80C196KB book, states of 1/6 us, no wait states): extra states of the operand, last opcode, shift count
static Op ea0(int mode, bool word); static Op ea(int mode, bool word) { u16 at = pc; bool odd = mode && r8(at) & 1; Op o = ea0(mode, word); bool x = !o.imm && o.a >= 0x200; eaX = mode == 0 ? 0 : mode == 1 ? word : mode == 2 ? (x ? 4 : 2) + odd : (x ? 5 : 2) + odd; return o; }
static Op ea0(int mode, bool word) {
  if (mode == 0) return {false, 0, f8()}; if (mode == 1) return {true, word ? (u32)f16() : f8(), 0};
  u8 r = f8(); u16 b = r16(r & 0xfe);
  if (mode == 2) { if (r & 1) w16(r & 0xfe, b + (word ? 2 : 1)); return {false, 0, b}; }
  if (r & 1) return {false, 0, (u16)(b + f16())}; return {false, 0, (u16)(b + (s8)f8())};
}
static u32 get(const Op& o, bool w) { return o.imm ? o.v : w ? r16(o.a) : r8(o.a); }
static u32 zn(u32 v, bool w) { v &= w ? 0xffff : 0xff; Z = !v; N = v >> (w ? 15 : 7) & 1; return v; }
static u32 add(u32 a, u32 b, u32 c, bool w, bool keepZ = false) { u32 m = w ? 0xffff : 0xff, s = w ? 0x8000 : 0x80, r = a + b + c; bool oz = Z; C = r > m; V = (~(a ^ b) & (a ^ r) & s) != 0; if (V) VT = true; r = zn(r, w); if (keepZ) Z = Z && oz; return r; }
static u32 sub(u32 a, u32 b, u32 c, bool w, bool keepZ = false) { return add(a, ~b & (w ? 0xffff : 0xff), c, w, keepZ); }
static void step() {
  noirq = false; u16 at = pc; u8 op = f8(); int m = op & 3; lastOp = op; lastAt = at; eaX = 0; lastN = 0;
  auto cnt = [&](u8 c) { return lastN = c < 16 ? c : r8(c) & 31; };
  if (op >= 0x20 && op < 0x30) { int d = (op & 7) << 8 | f8(); if (d & 0x400) d -= 0x800; if (op >= 0x28) push(pc); pc += d; return; }
  if (op >= 0x30 && op < 0x40) { u8 v = r8(f8()); s8 d = f8(); if ((v >> (op & 7) & 1) == (op >= 0x38)) pc += d; return; }
  if (op >= 0x40 && op < 0xc0) {
    bool w; int g = op >> 2;
    if (op < 0x60) { w = op < 0x50; Op o = ea(m, w); u8 s = f8(), d = f8(); u32 b = get(o, w), a = w ? r16(s) : r8(s), r = 0;
      switch (g & 3) { case 0: r = zn(a & b, w); C = V = 0; break; case 1: r = add(a, b, 0, w); break; case 2: r = sub(a, b, 1, w); break;
        case 3: r = a * b; if (w) { d &= 0xfc; w16(d, r); w16(d + 2, r >> 16); } else w16(d, r); return; } w ? w16(d, r) : w8(d, r); return; }
    if (op < 0xa0) { w = op < 0x70 || (op >= 0x80 && op < 0x90); Op o = ea(m, w); u8 d = f8(); u32 b = get(o, w), a = w ? r16(d) : r8(d), r = 0; bool hi = op >= 0x80;
      switch ((g & 3) | (hi ? 4 : 0)) { case 0: r = zn(a & b, w); C = V = 0; break; case 1: r = add(a, b, 0, w); break; case 2: r = sub(a, b, 1, w); break;
        case 3: r = a * b; if (w) { d &= 0xfc; w16(d, r); w16(d + 2, r >> 16); } else w16(d, r); return;
        case 4: r = zn(a | b, w); C = V = 0; break; case 5: r = zn(a ^ b, w); C = V = 0; break; case 6: sub(a, b, 1, w); return;
        case 7: if (w) { d &= 0xfc; u32 n = r16(d) | (u32)r16(d + 2) << 16; if (!b) { V = VT = 1; return; } u32 q = n / b; V = q > 0xffff; if (V) VT = 1; w16(d, q); w16(d + 2, n % b); }
                else { u32 n = r16(d); if (!b) { V = VT = 1; return; } u32 q = n / b; V = q > 0xff; if (V) VT = 1; w8(d, q); w8(d + 1, n % b); } return; }
      w ? w16(d, r) : w8(d, r); return; }
    bool ext = g == 0x2b || g == 0x2f; w = op < 0xb0 && !ext; Op o = ea(m, w); u8 d = f8(); u32 b = get(o, w);
    switch (g) { case 0x28: w16(d, b); break; case 0x29: w16(d, add(r16(d), b, C, true, true)); break; case 0x2a: w16(d, sub(r16(d), b, C, true, true)); break; case 0x2b: w16(d, b); break;
      case 0x2c: w8(d, b); break; case 0x2d: w8(d, add(r8(d), b, C, false, true)); break; case 0x2e: w8(d, sub(r8(d), b, C, false, true)); break; case 0x2f: w16(d, (u16)(s16)(s8)b); break; }
    return; }
  if (op >= 0xd0 && op < 0xe0) { s8 d = f8(); bool t = false; switch (op & 7) { case 0: t = ST; break; case 1: t = C && !Z; break; case 2: t = N || Z; break; case 3: t = C; break; case 4: t = VT; if (true) VT = false; break; case 5: t = V; break; case 6: t = N; break; case 7: t = Z; break; }
    if (op < 0xd8) t = !t; if ((op & 7) == 2) { bool le = N || Z; t = op == 0xda ? le : !le; } if (t) pc += d; return; }
  switch (op) {
    case 0x00: f8(); return; case 0x01: { u8 d = f8(); w16(d, 0); Z = 1; N = C = V = 0; return; } case 0x11: { u8 d = f8(); w8(d, 0); Z = 1; N = C = V = 0; return; }
    case 0x02: { u8 d = f8(); w16(d, zn(~r16(d), true)); C = V = 0; return; } case 0x12: { u8 d = f8(); w8(d, zn(~r8(d), false)); C = V = 0; return; }
    case 0x03: { u8 d = f8(); w16(d, sub(0, r16(d), 1, true)); return; } case 0x13: { u8 d = f8(); w8(d, sub(0, r8(d), 1, false)); return; }
    case 0x05: { u8 d = f8(); w16(d, sub(r16(d), 1, 1, true)); return; } case 0x15: { u8 d = f8(); w8(d, sub(r8(d), 1, 1, false)); return; }
    case 0x07: { u8 d = f8(); w16(d, add(r16(d), 1, 0, true)); return; } case 0x17: { u8 d = f8(); w8(d, add(r8(d), 1, 0, false)); return; }
    case 0x06: { u8 d = f8() & 0xfc; s16 v = r16(d); w16(d + 2, v < 0 ? 0xffff : 0); Z = !v; N = v < 0; C = V = 0; return; } case 0x16: { u8 d = f8() & 0xfe; s8 v = r8(d); w8(d + 1, v < 0 ? 0xff : 0); Z = !v; N = v < 0; C = V = 0; return; }
    case 0x08: case 0x09: case 0x0a: case 0x18: case 0x19: case 0x1a: { u8 c = f8(); int n = cnt(c); u8 d = f8(); bool w = op < 0x10; u32 v = w ? r16(d) : r8(d), top = w ? 0x8000 : 0x80; int k = op & 3; bool sgn = v & top; ST = 0; C = 0; V = 0;
      for (int i = 0; i < n; i++) { if (k == 1) { C = (v & top) != 0; v = v << 1 & (top * 2 - 1); if (((v & top) != 0) != sgn) { V = VT = 1; } } else { ST = ST || C; C = v & 1; v >>= 1; if (k == 2 && sgn) v |= top; } } zn(v, w); w ? w16(d, v) : w8(d, v); return; }
    case 0x0c: case 0x0d: case 0x0e: { u8 c = f8(); int n = cnt(c); u8 d = f8() & 0xfc; u32 v = r16(d) | (u32)r16(d + 2) << 16; bool sgn = v >> 31; ST = C = V = 0;
      for (int i = 0; i < n; i++) { if (op == 0x0d) { C = v >> 31; v <<= 1; if ((v >> 31) != (u32)sgn) V = VT = 1; } else { ST = ST || C; C = v & 1; v >>= 1; if (op == 0x0e && sgn) v |= 0x80000000u; } } Z = !v; N = v >> 31; w16(d, v); w16(d + 2, v >> 16); return; }
    case 0x0f: { u8 c = f8(), d = f8() & 0xfc; u32 v = r16(d) | (u32)r16(d + 2) << 16; int n = 0; while (n < 31 && !(v >> 31)) { v <<= 1; n++; } w8(c, n); Z = !v; N = v >> 31; C = 0; w16(d, v); w16(d + 2, v >> 16); return; }
    case 0xc0: { u8 a = f8(), s = f8(); w16(a, r16(s)); return; } case 0xc2: case 0xc3: { Op o = ea(m, true); u8 s = f8(); w16(o.a, r16(s)); return; }
    case 0xc4: { u8 a = f8(), s = f8(); w8(a, r8(s)); return; } case 0xc6: case 0xc7: { Op o = ea(m, false); u8 s = f8(); w8(o.a, r8(s)); return; }
    case 0xc1: { u8 c = f8(), p = f8() & 0xfc; u16 n = r16(c), s = r16(p), t = r16(p + 2); while (n--) { w16(t, r16(s)); s += 2; t += 2; } w16(p, s); w16(p + 2, t); return; }
    case 0xc5: { u8 a = f8() & 0xfc, b = f8() & 0xfc; uint64_t y = r16(a) | (u32)r16(a + 2) << 16, x = r16(b) | (u32)r16(b + 2) << 16; u32 r = x - y; C = x >= y; Z = !r; N = r >> 31; V = ((x ^ y) & (x ^ r)) >> 31 & 1; if (V) VT = 1; return; }
    case 0xc8: case 0xc9: case 0xca: case 0xcb: { Op o = ea(m, true); push(get(o, true)); return; } case 0xcc: { u8 a = f8(); w16(a, pop()); return; } case 0xce: case 0xcf: { Op o = ea(m, true); w16(o.a, pop()); return; }
    case 0xe0: { u8 r = f8(); s8 d = f8(); u8 v = r8(r) - 1; w8(r, v); if (v) pc += d; return; } case 0xe1: { u8 r = f8(); s8 d = f8(); u16 v = r16(r) - 1; w16(r, v); if (v) pc += d; return; }
    case 0xe3: pc = r16(f8()); return; case 0xe7: { u16 d = f16(); pc += d; return; } case 0xef: { u16 d = f16(); push(pc); pc += d; return; }
    case 0xf0: pc = pop(); return; case 0xf2: push(psw()); setpsw(0); noirq = true; return; case 0xf3: setpsw(pop()); noirq = true; return;
    case 0xf4: push(psw()); setpsw(0); push(mask1 << 8 | wsr); mask1 = 0; noirq = true; return; case 0xf5: { u16 v = pop(); wsr = v; mask1 = v >> 8; setpsw(pop()); noirq = true; return; }
    case 0xf8: C = 0; return; case 0xf9: C = 1; return; case 0xfa: I = 0; noirq = true; return; case 0xfb: I = 1; noirq = true; return; case 0xfc: VT = 0; return; case 0xfd: return;
    case 0xfe: { u8 o2 = f8(); m = o2 & 3; bool w; int k = o2 & 0xfc;
      if (k == 0x4c || k == 0x5c) { w = k == 0x4c; Op o = ea(m, w); u8 s = f8(), d = f8(); s32 r = w ? (s16)get(o, 1) * (s16)r16(s) : (s8)get(o, 0) * (s8)r8(s); w16(d, r); if (w) w16((d & 0xfc) + 2, r >> 16); return; }
      if (k == 0x6c || k == 0x7c) { w = k == 0x6c; Op o = ea(m, w); u8 d = f8(); s32 r = w ? (s16)get(o, 1) * (s16)r16(d) : (s8)get(o, 0) * (s8)r8(d); w16(d, r); if (w) w16((d & 0xfc) + 2, r >> 16); return; }
      if (k == 0x8c || k == 0x9c) { w = k == 0x8c; Op o = ea(m, w); u8 d = f8(); s32 b = w ? (s16)get(o, 1) : (s8)get(o, 0); s32 n = w ? (s32)(r16(d & 0xfc) | (u32)r16((d & 0xfc) + 2) << 16) : (s16)r16(d); if (!b) { V = VT = 1; return; }
        s32 q = n / b, r = n % b; if (w) { d &= 0xfc; w16(d, q); w16(d + 2, r); V = q > 32767 || q < -32767; } else { w8(d, q); w8(d + 1, r); V = q > 127 || q < -127; } if (V) VT = 1; return; }
      pc = at; die("bad FE opcode", o2); return; }
    default: pc = at; die(op == 0xff ? "ran into empty ROM / reset opcode" : "bad opcode", op); }
}
static int states() { int op = lastOp, g = op >> 2 & 3; bool taken2 = pc != (u16)(lastAt + 2), taken3 = pc != (u16)(lastAt + 3);
  if (op < 0x20) { if ((op & 7) == 0 || (op >= 8 && op < 0x0b) || (op >= 0x18 && op < 0x1b)) return op == 0 ? 3 : 6 + lastN; if (op >= 0x0c && op < 0x10) return 7 + lastN; return (op & 7) == 6 ? 4 : 3; }
  if (op < 0x28) return 7; if (op < 0x30) return 13; if (op < 0x40) return taken3 ? 9 : 5;
  if (op < 0x60) return (g == 3 ? op < 0x50 ? 14 : 10 : 5) + eaX; if (op < 0x80) return (g == 3 ? op < 0x70 ? 14 : 10 : 4) + eaX; if (op < 0xa0) return (g == 3 ? op < 0x90 ? 24 : 16 : 4) + eaX; if (op < 0xc0) return 4 + eaX;
  if (op == 0xc1) return 60; if (op == 0xc5) return 7; if (op < 0xc8) return 4 + eaX; if (op < 0xcc) return 8 + eaX; if (op < 0xd0) return 11 + eaX; if (op < 0xe0) return taken2 ? 8 : 4; if (op == 0xe0) return taken3 ? 9 : 5; if (op == 0xe1) return taken3 ? 10 : 6;
  if (op == 0xe3 || op == 0xe7) return 7; if (op == 0xef) return 13; if (op == 0xf0) return 14; if (op == 0xf2) return 8; if (op == 0xf3) return 10; if (op == 0xf4 || op == 0xf5) return 18; if (op == 0xfe) return 20 + eaX; return 2; }
#include <map>
static bool prof = false; struct Fr { u32 key; u16 sp; double t0; double kids; }; static std::vector<Fr> cs; struct Pf { double incl = 0, self = 0; u32 n = 0; }; static std::map<u32, Pf> pf; static double pT0 = 0, clk = 0; static u32 loops = 0;
static void pfPop() { Fr f = cs.back(); cs.pop_back(); double d = clk - f.t0; Pf& q = pf[f.key]; q.incl += d; q.self += d - f.kids; q.n++; if (!cs.empty()) cs.back().kids += d; }
static void profile(u16 spB) { if (!prof) return; if (pc == 0x12c6) loops++; while (!cs.empty() && sp() > cs.back().sp) pfPop(); if ((lastOp >= 0x28 && lastOp < 0x30) || lastOp == 0xef) cs.push_back({(u32)(pc >= 0x8000 && pc < 0xc000 ? bank << 16 : 0) | pc, sp(), clk, 0}); (void)spB; if (watch == 5 && !cs.empty() && ((lastOp >= 0x28 && lastOp < 0x30) || lastOp == 0xef)) printf("CALL %.3f %*s%05x\n", now / 1000.0, (int)cs.size() * 2, "", cs.back().key); }
static void irq() {
  static uint64_t lastT = 0; uint64_t t = timer() >> 16; (void)t; static u32 ov = 0; u32 o2 = (u32)((now * 3 / 4) >> 16); if (o2 != ov) { ov = o2; pend |= 1; } (void)lastT;
  if (txDone && now >= txDone) { txDone = 0; spstat |= 0x20; pend1 |= 1; }
  if (adDone && now >= adDone) { adDone = 0; adres = analog && adch == 6 ? ((u16)std::min(1023.0, ((R[0xf] & 7) < 6 ? S6[R[0xf] & 7].e : 0) / 5 * 1024) << 6) : adch <= 2 ? 0x9000 : adch == 4 || adch == 5 ? 0xffc0 : 0; pend |= 2; }
  if (!rx.empty() && now >= rxNext) { rxbuf = rx.front(); rx.pop_front(); spstat |= 0x40; pend1 |= 2; rxNext = now + 320; }
  if (inIrq && sp() == irqSp) { inIrq = false; irqT += now - irqAt; }
  if (!I || noirq) return; if (!inIrq && ((pend1 & mask1) || (pend & IM))) { inIrq = true; irqSp = sp(); irqAt = now; gapHit = true; }
  u8 a = pend1 & mask1, b = pend & IM;
  for (int i = 7; i >= 0; i--) if (a >> i & 1) { pend1 &= ~(1 << i); now += 3; clk += 3; push(pc); pc = rom[0x2030 + 2 * i] | rom[0x2031 + 2 * i] << 8; if (prof) cs.push_back({0xF000000u | pc, sp(), clk, 0}); return; }
  for (int i = 7; i >= 0; i--) if (b >> i & 1) { pend &= ~(1 << i); now += 3; clk += 3; push(pc); pc = rom[0x2000 + 2 * i] | rom[0x2001 + 2 * i] << 8; if (prof) cs.push_back({0xF000000u | pc, sp(), clk, 0}); return; }
}
int main(int n, char** v) {
  if (n < 3) return 1; std::ifstream f(v[1], std::ios::binary); f.read((char*)rom, sizeof rom); if (f.gcount() != sizeof rom) { puts("ROM must be 128 KB"); return 1; }
  memset(lcd, ' ', 32); std::ifstream s(v[2]); std::string l;
  while (!dead && std::getline(s, l)) { std::istringstream q(l); std::string c; if (!(q >> c) || c[0] == '#') continue;
    if (c == "run") { double ms; q >> ms; uint64_t end = now + (uint64_t)(ms * 1000); static u32 fr = 0; while (now < end && !dead) { step(); { u32 c0 = states(); clk += c0 / 6.0; profile(0); fr += c0; } now += fr / 6; fr %= 6; if (analog) { circuit(); if (watch) look(); } else if (pc == 0x12c6) guitar(); irq(); } }
    else if (c == "key") { int r, b, d; q >> r >> b >> d; if (d) key[r] &= ~(1 << b); else key[r] |= 1 << b; }
    else if (c == "midi") { std::string h; if (rx.empty()) rxNext = now; while (q >> h) rx.push_back(strtol(h.c_str(), 0, 16)); }
    else if (c == "lcd") printf("LCD [%.16s] [%.16s]  t=%.1f ms pc=%04x writes=%u\n", lcd, lcd + 16, now / 1000.0, pc, lcdWrites);
    else if (c == "tx") { printf("TX %u bytes:", (unsigned)(tx.size() - txEat)); for (size_t i = txEat; i < tx.size(); i++) printf(" %02x", tx[i].second); txEat = tx.size(); puts(""); }
    else if (c == "note") { std::string r; std::getline(q, r); printf("---%s\n", r.c_str()); }
    else if (c == "touched") { u32 lo, hi; std::string a, b; q >> a >> b; lo = strtol(a.c_str(), 0, 16); hi = strtol(b.c_str(), 0, 16); printf("untouched runs >= 48 in %04x-%04x:", lo, hi); for (u32 i = lo; i <= hi;) { if (rd[i] | wr[i]) { i++; continue; } u32 j = i; while (j <= hi && !(rd[j] | wr[j])) j++; if (j - i >= 48) printf(" %04x-%04x", i, j - 1); i = j; } puts(""); }
    else if (c == "pluck") { int k; double pv, d; q >> k >> pv >> d; k--; if (k >= 0 && k < 6) { int note = 0; q >> note; pkN[k] = note; pkV[k] = pv; pkT[k] = d; pkAt[k] = now; pkNew[k] = true; } }
    else if (c == "string") { int k; std::string fn; double g, r = 48000; q >> k >> fn >> g; q >> r; if (r <= 0) r = 48000; if (!analog) { analog = true; anT = now / 1e6; for (Str& z : S6) z.last = anT; } std::ifstream w(fn, std::ios::binary); std::vector<char> b((std::istreambuf_iterator<char>(w)), {}); Str& z = S6[k - 1]; z.in.resize(b.size() / 4); memcpy(z.in.data(), b.data(), z.in.size() * 4); z.gain = g; z.rate = r; z.t0 = now; printf("START %d %.3f\n", k, now / 1000.0); }
    else if (c == "prof") { int x; q >> x; if (x) { pf.clear(); cs.clear(); loops = 0; pT0 = clk; prof = true; } else { prof = false; double T = clk - pT0; printf("PROF %.1f ms, %u loops\n", T / 1000, loops); for (auto& k : pf) printf("FN %07x n %.2f incl %.4f self %.4f\n", k.first, k.second.n / (double)loops, k.second.incl / loops / 1000, k.second.self / loops / 1000); } }
    else if (c == "who") { std::string a, b; q >> a >> b; u32 lo = strtol(a.c_str(), 0, 16), hi = strtol(b.c_str(), 0, 16); for (u32 i = lo; i <= hi; i++) if (rd[i] | wr[i]) printf("WHO %04x read %d written %d by %04x\n", i, rd[i], wr[i], wpc[i]); }
    else if (c == "bleed") q >> bleed1 >> bleed2;
    else if (c == "watch") q >> watch; else if (c == "guess") q >> hiss >> hum >> polRead;
    else if (c == "peek") { std::string a, b; q >> a >> b; u32 lo = strtol(a.c_str(), 0, 16), hi = strtol(b.c_str(), 0, 16); printf("PEEK %04x:", lo); for (u32 i = lo; i <= hi; i++) printf(" %02x", i < 0x100 ? R[i] : i >= 0xc000 ? ram[i - 0xc000] : 0); puts(""); }
    else if (c == "poke") { std::string a, b; q >> a >> b; u32 i = strtol(a.c_str(), 0, 16); u8 x = strtol(b.c_str(), 0, 16); if (i < 0x100) R[i] = x; else if (i >= 0xc000) ram[i - 0xc000] = x; }
    else if (c == "txt") { printf("TXT"); for (size_t i = txEat; i < tx.size(); i++) printf(" %.3f:%02x", tx[i].first / 1000.0, tx[i].second); txEat = tx.size(); puts(""); }
    else if (c == "gaps") printf("GAPS %u, average %.2f, longest %u steps, with other writes in between: %u, hit by an interrupt: %u\n", gapN, gapN ? (double)gapSum / gapN : 0.0, gapMax, gapDirty, gapIrq);
    else if (c == "regs") printf("pc %04x bank %x sp %04x mask %02x/%02x I %d wsr %x oddbank %u r5a %02x\n", pc, bank, sp(), IM, mask1, I, wsr, badBank, R[0x5a]);
    fflush(stdout); }
  return dead ? 2 : 0;
}
