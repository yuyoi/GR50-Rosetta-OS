// The CPU emulator (tools/emu/gr50emu_t.cpp, not changed) as a DLL, so it can run in steps next to the ESP code. Built and driven by tools/sim/gr50_sim.py
#define main emu_main
#include "../emu/gr50emu_t.cpp"
#undef main
#define X extern "C" __declspec(dllexport)
X int e_boot(const u8* r, const u8* mem) { memcpy(rom, r, sizeof rom); if (mem) { memcpy(ram, mem, sizeof ram); memcpy(bram, mem + sizeof ram, sizeof bram); } memset(lcd, ' ', 32); return 0; }      // mem = the battery memory of an earlier run
X int e_run(uint32_t us) { uint64_t end = now + us; static u32 fr = 0; while (now < end && !dead) { step(); u32 c0 = states(); clk += c0 / 6.0; fr += c0; now += fr / 6; fr %= 6; if (analog) circuit(); else if (pc == 0x12c6) guitar(); irq(); } return dead; }
X double e_ms() { return now / 1000.0; }
X void e_midi(const u8* b, int n) { if (rx.empty()) rxNext = now; rx.insert(rx.end(), b, b + n); }
X int e_waiting() { return (int)rx.size(); }
X int e_tx(u8* b, int most) { int n = 0; while (txEat < tx.size() && n < most) b[n++] = tx[txEat++].second; if (tx.size() > 1000000) { tx.erase(tx.begin(), tx.begin() + txEat); txEat = 0; } return n; }
X int e_tx1(double* t) { if (txEat >= tx.size() || tx[txEat].first + 320 > now) return -1; *t = tx[txEat].first / 1000.0; return tx[txEat++].second; }      // one byte, once it has really left the wire
X void e_key(int r, int b, int d) { if (d) key[r] &= ~(1 << b); else key[r] |= 1 << b; }
X void e_lcd(char* o) { memcpy(o, lcd, 32); }
X void e_mem(u8* o) { memcpy(o, ram, sizeof ram); memcpy(o + sizeof ram, bram, sizeof bram); }
X int e_peek(u32 a) { return a < 0x100 ? R[a] : a >= 0xc000 ? ram[a - 0xc000] : rom[a & 0x1ffff]; }
X void e_poke(u32 a, u8 v) { if (a < 0x100) R[a] = v; else if (a >= 0xc000) ram[a - 0xc000] = v; }
X void e_string(int k, const float* x, int n, double gain, double rate) { if (!analog) { analog = true; anT = now / 1e6; for (Str& z : S6) z.last = anT; } Str& z = S6[k - 1]; z.in.assign(x, x + n); z.gain = gain; z.rate = rate; z.t0 = now; }
X void e_pluck(int k, double peak, double decay, int note) { k--; pkN[k] = note; pkV[k] = peak; pkT[k] = decay; pkAt[k] = now; pkNew[k] = true; }
X void e_bleed(double a, double b) { bleed1 = a; bleed2 = b; }
X const char* e_state() { static char s[80]; snprintf(s, sizeof s, "pc %04x bank %x dead %d", pc, bank, dead); return s; }
