// The colour screen: the GR-50's own two lines, big. Top line calm, bottom line (the patch name or the value) on the coloured bar.
// Under it the six strings, 6 to 1 like Roland's own page: the engine's real levels, nothing made up. Old ROMs don't send them, then they are not drawn.
// New in this copy: the real name of the effect under Roland's "Reverb Type = 3", a tuner on Roland's tuner page or the phone's Tune page, and a STAGE view (off until he picks it on the phone).
#pragma once
#include "nv3007.h"
#include "theme.h"
#include "gr50.h"
#include "fx.h"
#include "syn.h"
#include "tune.h"
#include "store.h"
namespace ui {
constexpr int W = 428, H = 142, CELL = 26, X0 = 6;
static Screen tft; static LGFX_Sprite pic; static bool ready = false; static uint32_t frames = 0; static int view = 0; static bool tuner = true;      // view 0 = the GR-50's two lines, 1 = STAGE; tuner = its tuner page in colour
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
static int fxPage() { const uint8_t* t = gr50::r.text; return memcmp(t, "COM", 3) ? 0 : !memcmp(t + 16, "Reverb Type", 11) ? 1 : !memcmp(t + 16, "Reverb Time", 11) || !memcmp(t + 16, "Reverb Level", 12) ? 2 : 0; }
static String fxText() {                                              // "" = we don't know enough yet
  if (syn::have) { const uint8_t* p = syn::ab ? syn::orig : syn::cur; return fx::text(p[16], p[17], p[18]); }
  if (fxPage() != 1) return ""; char b[17]; memcpy(b, gr50::r.text + 16, 16); b[16] = 0; int t = atoi(b + 13) - 1; String s; const auto& k = fx::CHIPS[fx::chip]; for (int i = 0; i < k.n; i++) if (k.f[i].type == t) s += (s.length() ? " / " : "") + String(k.f[i].name); return s;
}
static void fit(const String& s, int x, int y, int w, const lgfx::GFXfont* big, const lgfx::GFXfont* small) { pic.setTextSize(1); pic.setFont(big); if (pic.textWidth(s.c_str()) > w) pic.setFont(small); String t = s; while (t.length() > 3 && pic.textWidth(t.c_str()) > w) t = t.substring(0, t.length() - 1); pic.drawString(t.c_str(), x, y); }
static void tunerView() {
  const auto& t = theme::t(); int s = tune::newest(); const auto& T = tune::ALL[tune::now]; bool on = s >= 0 && millis() - tune::h[s].at < 4000; using D = lgfx::textdatum_t;
  pic.setTextSize(1); pic.setFont(&lgfx::fonts::FreeSansBold9pt7b); pic.setTextColor(rgb(t.dim)); pic.setTextDatum(D::middle_left);
  pic.drawString(T.name, 8, 13); pic.setTextDatum(D::middle_right); if (tune::page()) { String mt = syn::name(gr50::r.text, 16); mt.replace("=", " "); pic.drawString(mt.c_str(), W - 8, 13); }
  constexpr int CX = 292, HALF = 120, Y = 62; pic.drawFastHLine(CX - HALF, Y, 2 * HALF, rgb(t.dim)); for (int c = -50; c <= 50; c += 10) pic.drawFastVLine(CX + c * HALF / 50, Y - (c ? 5 : 20), c ? 11 : 41, rgb(c ? t.off : t.dim));
  if (on) {
    float c = tune::cents(s); bool ok = fabsf(c) <= 3; int x = CX + (int)lroundf(constrain(c, -50.f, 50.f) * HALF / 50);
    pic.setTextDatum(D::middle_center); pic.setFont(&lgfx::fonts::FreeSansBold24pt7b); pic.setTextSize(1.25f); pic.setTextColor(rgb(ok ? t.stop[t.n - 1] : t.stop[0])); pic.drawString(tune::noteName(T.n[s]).c_str(), 82, Y);
    if (ok) bar(CX - 26, Y - 20, 53, 41, 8); else pic.fillRoundRect(x - 5, Y - 20, 11, 41, 4, rgb(t.stop[t.n - 1]));
    pic.setTextSize(1); pic.setFont(&lgfx::fonts::FreeSansBold9pt7b); pic.setTextColor(rgb(t.dim)); String w = ok ? "In tune" : fabsf(c) > 60 ? String("Far off: hears ") + tune::noteName((int)lroundf(tune::h[s].note)) : String((int)lroundf(fabsf(c))) + (c < 0 ? " cents low, tune up" : " cents high, tune down"); pic.drawString(w.c_str(), CX, 98);
  } else { pic.setTextDatum(D::middle_center); pic.setFont(&lgfx::fonts::FreeSansBold9pt7b); pic.setTextColor(rgb(t.dim)); pic.drawString(tune::mono() ? "Strum" : "One string", 82, Y); pic.drawString(tune::mono() ? "all strings together" : "pluck one string at a time", CX, 98); }
  for (int i = 0; i < 6; i++) { int g = 5 - i, x = 4 + i * 71; bool seen = tune::h[g].at, good = seen && fabsf(tune::cents(g)) <= 3; if (good) bar(x, 114, 66, 24, 6); else pic.drawRoundRect(x, 114, 66, 24, 6, rgb(g == s && on ? t.stop[t.n - 1] : t.off)); pic.setTextDatum(D::middle_center); pic.setTextColor(rgb(good ? t.ink : t.dim)); String w = String(g + 1) + " " + tune::noteName(T.n[g]); pic.drawString(w.c_str(), x + 33, 126); }
}
static void stageView() {                                             // the name as big as it goes, two rows, then where, effect, next song
  const auto& t = theme::t(); using D = lgfx::textdatum_t; String n = syn::name(syn::have ? (syn::ab ? syn::orig : syn::cur) : gr50::r.text + 16, 16), a = n, b; int cut = -1; for (int i = 0; i < (int)n.length(); i++) if (n[i] == ' ' && (cut < 0 || abs(2 * i - (int)n.length()) < abs(2 * cut - (int)n.length()))) cut = i;
  if (cut > 0) { a = n.substring(0, cut); b = n.substring(cut + 1); b.trim(); }
  pic.setTextDatum(D::middle_center); pic.setTextColor(rgb(t.stop[t.n - 1])); pic.setFont(&lgfx::fonts::FreeSansBold24pt7b); pic.setTextSize(1); float z = min(b.length() ? 1.15f : 1.7f, 412.f / max(pic.textWidth(a.c_str()), pic.textWidth(b.c_str()))); pic.setTextSize(z);
  if (b.length()) { pic.drawString(a.c_str(), W / 2, 28); pic.drawString(b.c_str(), W / 2, 76); } else pic.drawString(a.c_str(), W / 2, 52);
  bar(2, 106, 66, 32, 6); pic.setTextSize(1); pic.setFont(&lgfx::fonts::FreeSansBold12pt7b); pic.setTextColor(rgb(t.ink)); pic.drawString((syn::label(syn::pn) ).c_str(), 35, 122);
  pic.setTextDatum(D::middle_left); pic.setTextColor(rgb(t.dim)); int nx = store::next(1); bool more = store::listN > 1 && nx >= 0 && store::list[nx] < 64 && syn::has(syn::bankHave, store::list[nx]);
  if (syn::ab) fit("ORIGINAL", 78, 122, 340, &lgfx::fonts::FreeSansBold12pt7b, &lgfx::fonts::FreeSansBold9pt7b);
  else if (more) { fit(fxText(), 78, 114, 340, &lgfx::fonts::FreeSansBold9pt7b, &lgfx::fonts::FreeSansBold9pt7b); fit("Next: " + syn::name(syn::m->bank[store::list[nx]], 16), 78, 131, 340, &lgfx::fonts::FreeSansBold9pt7b, &lgfx::fonts::FreeSansBold9pt7b); }
  else fit(fxText(), 78, 122, 340, &lgfx::fonts::FreeSansBold12pt7b, &lgfx::fonts::FreeSansBold9pt7b);
}
static bool tuning() { return gr50::rosetta() && ((tuner && tune::page()) || (syn::tab == 6 && syn::phone())); }
static bool onPlay() { return !memcmp(gr50::r.text, "Play", 4) || !memcmp(gr50::r.text, "PLAY", 4); }
static void draw() {
  const auto& t = theme::t(); pic.fillScreen(rgb(t.bg));
  if (tuning()) tunerView(); else if (view == 1 && gr50::rosetta() && syn::pn >= 0 && onPlay()) stageView();
  else if (gr50::rosetta()) { int f = fxPage(); String fs = f ? fxText() : String(""); bool m = gr50::r.meters || fs.length(); int y = m ? 48 : 66, h = m ? 58 : 70; line(gr50::r.text, m ? 25 : 34, t.dim); bar(2, y, W - 4, h); line(gr50::r.text + 16, y + h / 2, t.ink); if (fs.length()) { pic.setTextDatum(lgfx::textdatum_t::middle_center); pic.setTextColor(rgb(t.stop[t.n - 1])); fit(fs, W / 2, 124, W - 12, &lgfx::fonts::FreeSansBold12pt7b, &lgfx::fonts::FreeSansBold9pt7b); } else if (m) strings(); }
  else if (!gr50::alive()) say("ROSETTA GR-50", "Waiting for the GR-50");
  else say("ROSETTA GR-50", gr50::asks < 4 ? "Reading the screen" : "No answer. Is the back switch on MIDI?");
  tft.show(pic); frames++;
}
static void begin() {
  theme::load(); { Preferences p; p.begin("look", true); view = p.getInt("view", 0); tuner = p.getBool("tuner", true); fx::chip = constrain(p.getInt("fxchip", 1), 0, fx::NCHIPS - 1); p.end(); } pic.setPsram(true); pic.setColorDepth(16); ready = pic.createSprite(W, H) != nullptr && tft.init();
  if (!ready) { Serial.println("screen: no memory or no driver"); return; }
  tft.setRotation(TFT_ROTATION); draw(); tft.setBrightness(TFT_BRIGHT);
}
static void poll() {
  static uint32_t at = 0, was = 0; uint32_t k = syn::ver * 31 + store::ver * 977 + syn::bankVer * 4099 + view * 7 + tuning() * 3 + fx::chip * 11 + (syn::pn + 2) * 131071; if (tuning()) { int s = tune::newest(); if (s >= 0) k += tune::h[s].n * 65537 + (millis() - tune::h[s].at < 4000); } if (k != was) { was = k; gr50::dirty = true; }
  if (ready && gr50::dirty && millis() - at >= 25) { gr50::dirty = false; at = millis(); draw(); } }
}
