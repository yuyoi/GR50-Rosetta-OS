// The colour screen: the GR-50's own two lines, big. Top line calm, bottom line (the patch name or the value) on the coloured bar.
// Under it the six strings, 6 to 1 like Roland's own page: the engine's real levels, nothing made up. Old ROMs don't send them, then they are not drawn.
#pragma once
#include "nv3007.h"
#include "theme.h"
#include "gr50.h"
namespace ui {
constexpr int W = 428, H = 142, CELL = 26, X0 = 6;
static Screen tft; static LGFX_Sprite pic; static bool ready = false; static uint32_t frames = 0;
static uint16_t rgb(uint32_t c) { return lgfx::color565(c >> 16, c >> 8 & 255, c & 255); }
// Roland's own six LCD symbols (ROM 0x25F1), 5 x 8 dots
static const uint8_t SYM[6][8] = {{0x1F, 0x1F, 0x0E, 0x04, 0x04, 0x0E, 0x1F, 0x1F}, {0x1F, 0x1F, 0x0E, 0x04, 0, 0, 0, 0}, {0, 0, 0, 0, 0x04, 0x0E, 0x1F, 0x1F}, {0, 0, 0x1F, 0x11, 0x11, 0x11, 0x1F, 0}, {0, 0, 0x1F, 0x15, 0x1F, 0x15, 0x1F, 0}, {0, 0, 0x1F, 0x1F, 0x1F, 0x1F, 0x1F, 0}};
static void line(const uint8_t* t, int mid, uint32_t col) {
  pic.setFont(&lgfx::fonts::FreeMonoBold24pt7b); pic.setTextSize(0.92f); pic.setTextDatum(lgfx::textdatum_t::middle_center); pic.setTextColor(rgb(col));
  for (int i = 0; i < 16; i++) {
    int x = X0 + i * CELL; uint8_t c = t[i];
    if (c < 6) { for (int r = 0; r < 8; r++) for (int d = 0; d < 5; d++) if (SYM[c][r] >> (4 - d) & 1) pic.fillRect(x + 3 + d * 4, mid - 16 + r * 4, 4, 4, rgb(col)); continue; }
    if (c <= 32) continue;
    char s[2] = {(char)(c == 0x7E ? '>' : c == 0x7F ? '<' : c), 0};  // the LCD has arrows in these two places
    pic.drawString(s, x + CELL / 2, mid);
  }
}
static void bar(int x0, int y, int w, int h, int r = 8) {
  for (int x = 0; x < w; x++) { int e = min(x, w - 1 - x), cut = e < r ? r - (int)sqrtf(r * r - (r - e) * (r - e)) : 0; pic.drawFastVLine(x0 + x, y + cut, h - 2 * cut, rgb(theme::ramp[(x0 + x) * 255 / W])); }
}
static void strings() {
  const auto& t = theme::t(); constexpr int Y = 116, HH = 18, N = 31;
  pic.setTextSize(1); pic.setFont(&lgfx::fonts::FreeSansBold9pt7b); pic.setTextDatum(lgfx::textdatum_t::middle_center); pic.setTextColor(rgb(t.dim));
  for (int k = 0; k < 6; k++) {
    int x = 4 + k * 71, s = 5 - k, l = gr50::r.level[s]; char n[2] = {(char)('1' + s), 0}; pic.drawString(n, x + 5, Y + HH / 2);
    pic.drawFastHLine(x + 14, Y + HH - 1, 50, rgb(t.dim)); if (l) bar(x + 14, Y, max(3, 50 * l / N), HH, 3);
  }
}
static void say(const char* a, const char* b) {
  const auto& t = theme::t(); pic.setTextSize(1); pic.setTextDatum(lgfx::textdatum_t::middle_center); pic.setFont(&lgfx::fonts::FreeSansBold18pt7b); pic.setTextColor(rgb(t.stop[t.n - 1])); pic.drawString(a, W / 2, 52);
  pic.setFont(&lgfx::fonts::FreeSansBold9pt7b); pic.setTextColor(rgb(t.dim)); pic.drawString(b, W / 2, 96);
}
static void draw() {
  const auto& t = theme::t(); pic.fillScreen(rgb(t.bg));
  if (gr50::rosetta()) { bool m = gr50::r.meters; int y = m ? 48 : 66, h = m ? 58 : 70; line(gr50::r.text, m ? 25 : 34, t.dim); bar(2, y, W - 4, h); line(gr50::r.text + 16, y + h / 2, t.ink); if (m) strings(); }
  else if (!gr50::alive()) say("ROSETTA GR-50", "Waiting for the GR-50");
  else say("ROSETTA GR-50", gr50::asks < 4 ? "Reading the screen" : "No answer. Is the back switch on MIDI?");
  tft.show(pic); frames++;
}
static void begin() {
  theme::load(); pic.setPsram(true); pic.setColorDepth(16); ready = pic.createSprite(W, H) != nullptr && tft.init();
  if (!ready) { Serial.println("screen: no memory or no driver"); return; }
  tft.setRotation(TFT_ROTATION); draw(); tft.setBrightness(TFT_BRIGHT);
}
static void poll() { static uint32_t at = 0; if (ready && gr50::dirty && millis() - at >= 25) { gr50::dirty = false; at = millis(); draw(); } }
}
