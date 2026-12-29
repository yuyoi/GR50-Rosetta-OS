// Tuner. The numbers are the pitch the GR-50's own engine sends out of MIDI OUT (note + pitch bend), nothing is guessed here.
// Normal (poly) patches send all strings on one channel: pluck ONE string at a time, the string levels tell which one it is.
// "All six" puts MIDI mode MONO in the playing patch while it is on (one byte, 50 01 0D), so every string has its own channel. It goes back by itself when it is switched off, the tab is left or the phone is gone.
#pragma once
#include <algorithm>
#include "syn.h"
namespace tune {
struct Tuning { const char* name; uint8_t n[6]; };                    // MIDI note of string 1 to 6 (60 = C4)
static const Tuning ALL[] = {{"Drop B", {61, 56, 52, 47, 42, 35}}, {"Drop C", {62, 57, 53, 48, 43, 36}}, {"C standard", {60, 55, 51, 46, 41, 36}}, {"Drop D", {64, 59, 55, 50, 45, 38}}, {"Standard E", {64, 59, 55, 50, 45, 40}}};
constexpr int N = 5; static int now = 0;
struct Heard { float note = 0; uint32_t at = 0, n = 0; }; static Heard h[6];     // one per string, note = MIDI note with cents behind the point
static int ch[16][3]; static uint32_t startAt[16] = {0};                // per channel: note (0 = none), bend (it stays from note to note), string | startAt = a note without a bend yet
static float ring_[6][8]; static uint32_t ringT[6][8]; static uint8_t ringN[6] = {0};      // the last 8 readings of a string and when they came 
static const uint8_t* patch() { return syn::have ? syn::sent : nullptr; }
static bool mono() { return patch() && patch()[141] == 1; }
static int loudest() { int b = -1; for (int i = 0; i < 6; i++) if (gr50::r.level[i] && (b < 0 || gr50::r.level[i] > gr50::r.level[b])) b = i; return b; }
static void middle(int s) {                                            // the middle of what came in the last 0.4 s, at least the last one
  float t[8]; int n = 0; for (int i = 0; i < min<int>(ringN[s], 8); i++) { int j = (ringN[s] - 1 - i) & 7; if (!i || millis() - ringT[s][j] < 400) t[n++] = ring_[s][j]; } if (!n) return;
  std::sort(t, t + n); float v = n & 1 ? t[n / 2] : (t[n / 2] + t[n / 2 - 1]) / 2; if (v != h[s].note) { h[s].note = v; h[s].n++; }
}
static void put(int c) {
  int* k = ch[c]; bool begins = startAt[c]; startAt[c] = 0; if (!k[0]) return; const uint8_t* p = patch(); int range = p && p[143] ? p[143] : 12;
  if (k[2] < 0 && !mono()) k[2] = loudest(); int s = k[2]; if (s < 0 || s > 5) { startAt[c] = millis() | 1; return; }      // the levels come a moment after the note: try again soon
  float v = k[0] - (p ? p[147 + 3 * s] - 24 : 0) + k[1] * range / 8192.0f; if (v < 20 || v > 100) return;
  static uint32_t born[6]; if (begins) born[s] = millis(); else if (gr50::r.level[s] <= 2 && millis() - born[s] > 1000) return;             // a string that dies away drifts up to 5 cents: the last good reading stays
  if (begins || (h[s].at && fabsf(v - h[s].note) > 0.6f)) ringN[s] = 0; ring_[s][ringN[s] & 7] = v; ringT[s][ringN[s] & 7] = millis(); if (++ringN[s] > 200) ringN[s] = 104; h[s].at = millis(); middle(s);
}
static void onNote(int c, int note, int vel) {
  if (!vel) { if (ch[c][0] == note) ch[c][0] = 0; return; }
  syn::loudAt = millis(); const uint8_t* p = patch(); int s = mono() && p ? (c - p[140]) & 15 : loudest(); if (s > 5) s = -1; ch[c][0] = note; ch[c][2] = s; startAt[c] = millis() | 1;
}
static void onBend(int c, int v) { ch[c][1] = v; put(c); }
static bool page() { return gr50::rosetta() && !memcmp(gr50::r.text, "MasterTune", 10); }      // Roland's own tuner page is open
static int newest() { int b = -1; for (int i = 0; i < 6; i++) if (h[i].at && (b < 0 || (int32_t)(h[i].at - h[b].at) > 0)) b = i; return b; }
static float cents(int s) { return (h[s].note - ALL[now].n[s]) * 100; }
static String noteName(int n) { static const char* K[] = {"C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"}; return String(K[(n % 12 + 12) % 12]) + (n / 12 - 1); }
static void begin() { gr50::r.onNote = onNote; gr50::r.onBend = onBend; Preferences p; p.begin("syn", true); now = constrain(p.getInt("tuning", 0), 0, N - 1); p.end(); }
static void poll() {
  for (int c = 0; c < 16; c++) if (startAt[c] && millis() - startAt[c] > 80) put(c);
  for (int s = 0; s < 6; s++) if (h[s].at && ringN[s] && millis() - h[s].at < 1000) middle(s);
  static bool was = false; bool on = page(); if (on != was) { was = on; if (on && !syn::checked && syn::quiet(300)) syn::readNow = true; for (auto& x : h) x = Heard(); }      // the patch's own MIDI settings are needed for the right note
  if (syn::strum && (syn::tab != 6 || !syn::phone())) { syn::strum = false; syn::ver++; }
}
static String json() { String s = "["; for (int i = 0; i < 6; i++) { if (i) s += ","; if (!h[i].at) s += "null"; else s += String("[") + (int)lroundf(cents(i) * 10) + "," + (unsigned long)(millis() - h[i].at) + "," + (int)lroundf(h[i].note * 100) + "]"; } return s + "]"; }
}
