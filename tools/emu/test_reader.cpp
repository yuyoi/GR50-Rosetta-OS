// The ESP's real reader.h fed with the emulated GR-50's MIDI OUT: every finished screen must match the LCD, and the meters the engine's levels (PEEK c340 c345).   test_reader < emulator output
#include <cstdio>
#include <cstring>
#include <cstdlib>
#include <string>
#include <iostream>
#include <vector>
#include <array>
#include <algorithm>
#include "../../firmware/gr50_panel/reader.h"
int main() {
  Reader r; std::string l, lcd, before; int looks = 0, wrong = 0, meters = 0, off = 0; std::vector<std::array<int, 6>> truth;
  while (std::getline(std::cin, l)) {
    if (l.rfind("PEEK c340:", 0) == 0) {                             // shown = what the engine had at one of the last 80 looks (or between two of them)
      std::array<int, 6> v; char* p = &l[10]; for (int& x : v) x = strtol(p, &p, 16) >> 2;
      truth.push_back(v); if (truth.size() <= 80 || !r.meters) continue;
      for (int s = 0; s < 6; s++) { bool ok = false; for (size_t g = 1; g <= 80 && !ok; g++) { int a = truth[truth.size() - g][s], b = truth[truth.size() - g - 1][s]; ok = r.level[s] >= std::min(a, b) - 1 && r.level[s] <= std::max(a, b) + 1; } meters++; off += !ok; }
    } else if (l.rfind("TXT", 0) == 0) { for (size_t i = l.find(':'); i != std::string::npos; i = l.find(':', i + 1)) r.feed(strtol(&l[i + 1], 0, 16)); }
    else if (l.rfind("LCD [", 0) == 0) { before = lcd; lcd = l.substr(5, 16) + l.substr(24, 16); }
    else if (l.rfind("TX", 0) == 0) { for (char* p = &l[l.find(':') + 1]; *p;) { char* e; long v = strtol(p, &e, 16); if (e == p) break; r.feed(v); p = e; }
      if (lcd != before) continue; looks++; bool ok = r.full(); for (int i = 0; i < 32; i++) { char c = r.text[i] < 8 ? '#' : r.text[i] < 32 || r.text[i] > 126 ? '?' : r.text[i]; if (c != lcd[i] && lcd[i] != '?') ok = false; } if (!ok) { wrong++; printf("LCD %s ESP %.32s\n", lcd.c_str(), (char*)r.text); } }
  }
  if (meters) { bool zero = true; for (int x : r.level) zero &= !x; printf("reader.h: %d meter readings, %d wrong, silent at the end: %s\n", meters, off, zero ? "yes" : "NO"); return off || !zero || meters < 1000; }
  printf("reader.h: %d finished screens, %d wrong, control channel %d\n", looks, wrong, r.ctl + 1); return wrong || looks < 50 || r.ctl != 0;
}
