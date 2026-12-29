// The playing patch: what is in it, changing it from the phone, undo, compare, and the explicit Save.
// Rules: nothing goes to the GR-50 without a tap. The first change of a patch keeps the original. Patch memory is only written by save(), and what was in that place goes to the disk first.
// Measured in the CPU emulator (docs/LANE_MENUS.md): a write to the playing patch costs the strings nothing, but writes closer than 16 ms get lost while strings ring, so ours are 40 ms apart.
// After an answer the GR-50 is deaf for up to 100 ms (stock too): anything sent in that time is lost, so we wait 160.
// Every change is read back once he stops playing for a second. A message that got lost is sent again.
// A question (RQ1) makes a new note up to 0.2 s late, so we only ask when the strings have been silent for a while, or once at the first change of a patch we have not read yet.
#pragma once
#include <FFat.h>
#include <Preferences.h>
#include "gr50.h"
#include "presets.h"
namespace syn {
constexpr int PN = 188, TN = 246, HN = 64, GAP = 40, DEAF = 160;
constexpr uint32_t PLAYING = 0x50u << 14, BANK = 0x51u << 14, TONES = 8u << 14, TONEBUF = 4u << 14, SENS = (0x52u << 14) + 0x0D;
struct Mem { uint8_t bank[64][PN], tone[64][TN], draft[64][PN], hist[HN][PN], in[300], old[PN], file[266]; };
static Mem* m = nullptr; static bool disk = false;
static uint8_t cur[PN], sent[PN], orig[PN], loaded[12];                 // cur = as he wants it, sent = what the GR-50 holds, orig = as it was, loaded = which tone lies in each of the 12 sound places (group * 64 + number)
static int pn = -1; static bool have = false, checked = false, origOk = false, stale = false, ab = false, strum = false, panelEdit = false;      // checked = read from the GR-50 since the patch was chosen; ab = the original is playing; strum = tuner on all six
static uint64_t bankHave = 0, bankNew = 0, toneHave = 0, toneNew = 0, draftHave = 0;                    // Have = from the disk or read, New = read since the start
static uint32_t ver = 1, bankVer = 1, toneVer = 1, loudAt = 0, wroteAt = 0, seenAt = 0, visit = 0; static int hN = 0, hAt = 0; static long lastTag = -1; static uint32_t tagAt = 0; static bool readNow = false;
static uint8_t wroteV[PN], wroteTone[12]; static uint32_t wroteT[PN + 12] = {0}; static bool needBank = false; static uint8_t unsure[PN + 12] = {0}; static bool sensLook = false;      // unsure = sent, not read back yet (the number = tries, + 128 = it did not arrive, send it again)
static uint8_t sentAgain(uint8_t u) { return u & 128 ? (u & 127) + 1 : 1; }      // per place: what we wrote last and when (the 12 behind it: the tones)
static uint8_t sens[6], sensWant[6], sensOrig[6]; static bool sensHave = false; static int tab = 0, wantPc = -1; static String note; static uint32_t noteAt = 0, noteN = 0;
static void say(const String& s) { note = s; noteAt = millis(); noteN++; }
static bool phone() { return seenAt && millis() - seenAt < 3000; }
static bool quiet(uint32_t ms) { return millis() - loudAt > ms; }
static bool has(uint64_t v, int i) { return v >> i & 1; }
static int sOff(int k) { return 22 + 20 * (k >> 1) + 9 * (k & 1); }         // k = 0-11: string 1 sound 1, string 1 sound 2, string 2 ...
static uint8_t toneId(const uint8_t* p, int k) { return p[sOff(k)] << 6 | p[sOff(k) + 1]; }
static const uint8_t* toneData(int id) { return id < 192 ? PRESETS[id] : has(toneHave, id & 63) ? m->tone[id & 63] : nullptr; }
static String name(const uint8_t* p, int n) { String s; for (int i = 0; i < n; i++) s += (char)(p[i] < 32 || p[i] > 126 ? ' ' : p[i]); s.trim(); return s; }
static String toneName(int id) { const uint8_t* d = toneData(id); return d ? name(d, 10) : String(id >> 6 == 3 ? "i" : "?") + (id & 63); }
static String label(int n) { return String(n > 63 ? "C-" : "I-") + (1 + (n >> 3 & 7)) + (1 + (n & 7)); }
static void want(uint8_t* t) { memcpy(t, ab ? orig : cur, PN); if (strum) t[141] = 1; }      // what should be in the GR-50 now
static bool changed() { return have && memcmp(cur, orig, PN); }
static bool unsaved() { return have && pn >= 0 && pn < 64 && has(bankHave, pn) && memcmp(cur, m->bank[pn], PN); }
static int limit(int o) {                                            // the highest value a place may have, -1 = hands off
  if (o < 16) return 126; if (o < 19) return 7; if (o == 19) return 3; if (o >= PN) return -1;
  if (o < 140) { static const int8_t T[20] = {5, 3, 3, 63, 100, 14, 48, 100, 1, -1, 1, 3, 63, 100, 14, 48, 100, 1, -1, 1}; return T[(o - 20) % 20]; }
  int i = (o - 140) % 24; if (i < 6) { static const int8_t T[6] = {15, 1, 100, 24, -1, -1}; return T[i]; } return i % 3 == 0 ? 127 : i % 3 == 1 ? 48 : 65;
}
static bool okValue(int o, int v) { int l = limit(o); if (l < 0 || v < 0 || v > l || (o < 16 && v < 32)) return false; return o < 146 || (o >= 164 && o < 170) || (o - 140) % 24 % 3 != 2 || v == 0 || v == 1 || v == 3 || v == 65; }      // FAST SAFE WILD off
// ---- questions, one at a time
enum { IDLE, PATCH, BANKN, TONEN, SENSE, OLD, CHECK, TOOLS, TLOOK };
static int asking = IDLE, askK = 0, inN = 0, inGot = 0, tries = 0; static uint32_t inAt = 0, inT = 0, askVisit = 0; static uint8_t inMark[40]; static void (*toolsDone)(bool) = nullptr; static void (*toolsNext)() = nullptr;
static int frame(uint8_t* f, uint8_t cmd, uint32_t at, const uint8_t* d, int n) { const uint8_t h[8] = {0xF0, 0x41, 0x10, 0x16, cmd, (uint8_t)(at >> 14 & 127), (uint8_t)(at >> 7 & 127), (uint8_t)(at & 127)}; memcpy(f, h, 8); memcpy(f + 8, d, n); int s = 0; for (int i = 5; i < 8 + n; i++) s += f[i]; f[8 + n] = -s & 127; f[9 + n] = 0xF7; return n + 10; }
static bool write(uint32_t at, const uint8_t* d, int n, int gap = GAP) { uint8_t f[280]; int z = frame(f, 0x12, at, d, n); wroteAt = millis(); return gr50::put(f, z, true, gap); }
static void question() { uint8_t f[16], n[3] = {(uint8_t)(inN >> 14), (uint8_t)(inN >> 7 & 127), (uint8_t)(inN & 127)}; int z = frame(f, 0x11, inAt, n, 3); inGot = 0; memset(inMark, 0, sizeof inMark); inT = millis(); gr50::question = gr50::put(f, z, true, 0); }
static void ask(int what, int k, uint32_t at, int n) { asking = what; askK = k; inAt = at; inN = n; tries = 0; askVisit = visit; question(); }
// ---- history
static void remember(long tag) {                                       // before a change. One finger movement (same tag) = one step
  if (tag > 0 && tag == lastTag && millis() - tagAt < 30000) { tagAt = millis(); return; }
  lastTag = tag; tagAt = millis(); if (hAt == HN) { memmove(m->hist[0], m->hist[1], (HN - 1) * PN); hAt--; } memcpy(m->hist[hAt++], cur, PN); hN = hAt;
}
static uint8_t redo_[PN]; static bool redoOk = false;
static void take(const uint8_t* p) { for (int i = 0; i < PN; i++) cur[i] = p[i]; ver++; }
static const char* undo() { if (!hAt) return "Nothing to undo"; ab = false; if (hAt == hN) { memcpy(redo_, cur, PN); redoOk = true; } hAt--; take(m->hist[hAt]); lastTag = -1; return nullptr; }
static const char* redo() { if (hAt >= hN) return "Nothing to redo"; ab = false; hAt++; if (hAt == hN) { if (!redoOk) return "Nothing to redo"; take(redo_); } else take(m->hist[hAt]); lastTag = -1; return nullptr; }
static const char* back() { if (!changed()) return "Nothing has changed"; remember(-1); ab = false; take(orig); return nullptr; }
static const char* draft() { if (pn < 0 || pn > 63 || !has(draftHave, pn)) return "No old changes for this patch"; remember(-1); ab = false; take(m->draft[pn]); draftHave &= ~(1ull << pn); return nullptr; }
static const char* set(const String& w, long tag) {                    // w = pairs of place and value, 2 + 2 hex digits
  if (!have) return "Still reading the patch"; if (!w.length() || w.length() % 4 || w.length() > 4 * PN) return "Not understood"; if (ab) return "The original is playing. Go back to your version first";
  auto hx = [&](int i) { int c = w[i]; return c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : -999; };
  for (int k = 0; k < 2; k++) {                                       // first look at all of it, then do all of it
    if (k) remember(tag);
    for (unsigned i = 0; i < w.length(); i += 4) { int o = hx(i) * 16 + hx(i + 1), v = hx(i + 2) * 16 + hx(i + 3); if (o < 0 || v < 0 || !okValue(o, v)) return "That value is not possible"; if (k) cur[o] = v; }
  }
  ver++; return nullptr;
}
static const char* compare() { if (!ab && !changed()) return "Nothing has changed"; ab = !ab; ver++; return nullptr; }
// ---- another patch is playing
static void toDisk(const char* f, const uint8_t* d, size_t n) { if (!disk) return; File h = FFat.open(f, "w"); if (h) { h.write(d, n); h.close(); } }
static bool fromDisk(const char* f, uint8_t* d, size_t n) { if (!disk || !FFat.exists(f)) return false; File h = FFat.open(f, "r"); if (!h) return false; bool ok = h.size() == n && h.read(d, n) == n; h.close(); return ok; }
static void fresh(const uint8_t* p) { memcpy(cur, p, PN); memcpy(sent, p, PN); memcpy(orig, p, PN); for (int k = 0; k < 12; k++) loaded[k] = toneId(p, k); have = true; }
static void start(int n) {                                             // a patch we know from the bank
  fresh(m->bank[n]);                                                   // he chose it on the GR-50 itself while we were writing? Then our last writes may have hit the new patch: they count as "holds the wrong thing", poll() looks and puts them right
  for (int i = 0; i < PN; i++) if (wroteT[i] && millis() - wroteT[i] < 3000) sent[i] = wroteV[i];
  for (int k = 0; k < 12; k++) if (wroteT[PN + k] && millis() - wroteT[PN + k] < 3000) loaded[k] = wroteTone[k];
}
static void arrive(int n) {
  if (pn >= 0 && pn < 64 && changed() && (!has(bankHave, pn) || unsaved())) { memcpy(m->draft[pn], cur, PN); draftHave |= 1ull << pn; }
  pn = n; visit++; have = checked = origOk = stale = ab = strum = panelEdit = readNow = false; memset(unsure, 0, sizeof unsure); hN = hAt = 0; redoOk = false; lastTag = -1; ver++;
  needBank = false; if (n >= 0 && n < 64) { if (has(bankHave, n)) start(n); else for (uint32_t t : wroteT) if (t && millis() - t < 3000) needBank = true; }
}
static const char* go(int n) { if (n < 0 || n > 127) return "No such patch"; if (!gr50::alive()) return "The GR-50 is not answering"; if (gr50::r.ctl < 0) return "Still asking the GR-50 for its control channel"; if (gr50::r.ctl > 15) return "Control Channel is off in the GR-50's System menu"; wantPc = n; return nullptr; }
static void watchText() {                                              // the GR-50's own screen tells which patch it is, and what its own buttons change
  static uint8_t old[32]; const uint8_t* t = gr50::r.text; if (!gr50::rosetta()) { if (pn >= 0 && !gr50::alive()) { arrive(-1); } return; } if (!memcmp(old, t, 32)) return;
  bool star = false; int n = -1; if ((t[12] == 'I' || t[12] == 'C') && (t[13] == '-' || t[13] == '*') && t[14] >= '1' && t[14] <= '8' && t[15] >= '1' && t[15] <= '8') { n = (t[12] == 'C') * 64 + (t[14] - '1') * 8 + t[15] - '1'; star = t[13] == '*'; }
  if (n >= 0) {
    if (n != pn || (panelEdit && !star)) arrive(n);
    bool page = !memcmp(t, "COM", 3) || !memcmp(t, "INT", 3) || !memcmp(t, "EXT", 3);
    if (star && page && (!panelEdit || memcmp(old + 16, t + 16, 16))) {      // something moved on an edit page
      char b[17]; memcpy(b, t + 16, 16); b[16] = 0; int o = !strncmp(b, "Reverb Type =", 13) ? 16 : !strncmp(b, "Reverb Time =", 13) ? 17 : !strncmp(b, "Reverb Level=", 13) ? 18 : !strncmp(b, "Velo Curve  =", 13) ? 19 : 0, v = o ? atoi(b + 13) - (o != 18) : 0;
      if (millis() - wroteAt < 400 || ab || !o || !have || !okValue(o, v)) stale = true;      // the text may be the echo of our own write, or a page without a plain number: read it when it is quiet
      else if (cur[o] != v && cur[o] == sent[o]) { cur[o] = sent[o] = v; ver++; }
    }
    panelEdit = star;
  } else if (!memcmp(t, "Patch Write", 11)) { if (t[19] == 'I' && t[21] >= '1' && t[21] <= '8' && t[22] >= '1' && t[22] <= '8') bankNew &= ~(1ull << ((t[21] - '1') * 8 + t[22] - '1')); }
  memcpy(old, t, 32);
}
// ---- saving. save() only notes the wish, poll() does it: read the place, keep it on the disk, write, read back, compare
static int saveTo = -1; static bool saving = false, savedOk = false; static uint8_t saveData[PN]; static int oldN = 0; constexpr int OLDS = 40;
static const char* save(int n) { if (!have) return "Still reading the patch"; if (n < 0 || n > 63) return "Only I-11 to I-88"; if (saving) return "Still saving"; if (ab) return "The original is playing. Go back to your version first"; if (!disk) return "No disk in the panel, so the old patch could not be kept"; saveTo = n; saving = true; savedOk = false; memcpy(saveData, cur, PN); say("Saving to " + label(n)); return nullptr; }
static String oldName(int i) { return String("/old") + i + ".bin"; }    // 1 byte: which place it came from, then the 188
static bool keepOld(int n, const uint8_t* p) {
  File h = FFat.open(oldName(oldN), "w"); if (!h) return false; uint8_t b = n; bool ok = h.write(&b, 1) == 1 && h.write(p, PN) == PN; h.close(); if (!ok) return false;
  Preferences q; q.begin("syn", false); oldN = (oldN + 1) % OLDS; q.putInt("old", oldN); q.end(); return true;
}
static bool readOld(int i, int& n, uint8_t* p) { uint8_t b[PN + 1]; if (i < 0 || i >= OLDS || !fromDisk(oldName(i).c_str(), b, sizeof b)) return false; n = b[0] & 63; memcpy(p, b + 1, PN); return true; }
static const char* useOld(int i) { int n; uint8_t p[PN]; if (!have) return "Still reading the patch"; if (!readOld(i, n, p)) return "It is not there any more"; remember(-1); ab = false; take(p); return nullptr; }      // into the playing patch, not into the memory
static bool isNew(const uint8_t* a, const uint8_t* b, int n) { return memcmp(a, b, n) != 0; }
static uint32_t askAgain = 0;
static void failed() {
  int w = asking; asking = IDLE; askAgain = millis() + 2000; if (w == OLD || w == CHECK) { saving = false; say(w == OLD ? "Not saved: the GR-50 did not answer" : "The GR-50 did not answer after saving. Check " + label(saveTo)); }
  else if (w == TOOLS) { if (toolsDone) toolsDone(false); } else if (w == PATCH) say("The GR-50 did not answer");
}
static void arrived() {
  int w = asking, k = askK; const uint8_t* d = m->in; asking = IDLE; gr50::answering = false; gr50::qWait = millis() + DEAF;
  if (w == PATCH) {
    if (askVisit != visit) return; uint8_t t[PN]; memcpy(t, d, PN); bool hadIt = have; if (strum && have) t[141] = cur[141]; bool diff = !have || !origOk;
    for (int i = 0; i < PN; i++) {
      bool lost = unsure[i] && (unsure[i] & 127) < 4 && !stale && have && d[i] != sent[i]; unsure[i] = lost ? unsure[i] | 128 : 0;      // ours did not arrive: sent = d below makes it go out again
      if (!have || (cur[i] == sent[i] && !ab && !lost)) { diff |= cur[i] != t[i]; cur[i] = t[i]; }      // what he changed on the phone and has not gone out yet stays
    }
    memcpy(sent, d, PN); if (!origOk) for (int i = 0; i < PN; i++) if (!hadIt || !wroteT[i] || millis() - wroteT[i] > 4000 || wroteV[i] != d[i]) orig[i] = t[i];      // a stray write of ours is not "how it was"
    for (int j = 0; j < 12; j++) if (!unsure[PN + j] || stale) { loaded[j] = toneId(d, j); unsure[PN + j] = 0; } have = checked = origOk = true; stale = readNow = false; if (diff) ver++;
  } else if (w == BANKN || w == OLD) {
    if (!has(bankHave, k) || isNew(m->bank[k], d, PN)) { memcpy(m->bank[k], d, PN); bankVer++; } bankHave |= 1ull << k; bankNew |= 1ull << k;
    if (needBank && k == pn) { needBank = false; if (!checked) { start(k); ver++; } }
    if (w == OLD) { if (!keepOld(k, d)) { saving = false; say("Not saved: the disk is full, so the old patch could not be kept"); return; } asking = -2; }
  } else if (w == CHECK) {
    saving = false; savedOk = !isNew(d, saveData, PN); memcpy(m->bank[k], d, PN); bankVer++; toDisk("/bank.bin", m->bank[0], sizeof m->bank); if (savedOk) draftHave &= ~(1ull << k);
    say(savedOk ? "Saved to " + label(k) : "Not saved: the GR-50 holds something else there. Try again");
  } else if (w == TONEN) { if (!has(toneHave, k) || isNew(m->tone[k], d, TN)) { memcpy(m->tone[k], d, TN); toneVer++; } toneHave |= 1ull << k; toneNew |= 1ull << k; }
  else if (w == TLOOK) { const uint8_t* x = toneData(loaded[k]); if (x && isNew(x, d, 24) && (unsure[PN + k] & 127) < 4) { loaded[k] ^= 1; unsure[PN + k] |= 128; } else unsure[PN + k] = 0; }      // not the tone we sent: once more
  else if (w == SENSE) { memcpy(sens, d, 6); if (!sensHave) { memcpy(sensOrig, d, 6); memcpy(sensWant, d, 6); } sensHave = true; sensLook = false; ver++; }
  else if (w == TOOLS && toolsDone) toolsDone(true);
}
static void data(uint32_t at, const uint8_t* d, int n) {
  if (asking <= IDLE || at < inAt || at + n > inAt + inN) return; int o = at - inAt; memcpy(m->in + o, d, n); for (int i = o; i < o + n; i++) if (!(inMark[i >> 3] >> (i & 7) & 1)) { inMark[i >> 3] |= 1 << (i & 7); inGot++; } if (inGot >= inN) arrived();
}
static const char* setSens(int s, int v) { if (!sensHave) return "Still reading the sensitivities"; if (s < 0 || s > 5 || v < 0 || v > 7) return "That value is not possible"; sensWant[s] = v; ver++; return nullptr; }
static void begin(bool d) {
  disk = d; m = (Mem*)ps_malloc(sizeof(Mem)); if (!m) return; memset(m, 0, sizeof(Mem)); gr50::r.onData = data; Preferences p; p.begin("syn", true); oldN = p.getInt("old", 0); p.end();
  if (fromDisk("/bank.bin", m->bank[0], sizeof m->bank)) bankHave = ~0ull; if (fromDisk("/tone.bin", m->tone[0], sizeof m->tone)) toneHave = ~0ull;
}
static bool wants() { uint8_t t[PN]; want(t); if (memcmp(t, sent, PN)) return true; for (int k = 0; k < 12; k++) if (loaded[k] != toneId(t, k)) return true; return false; }
static bool sendNext() {                                               // the next piece that differs. true = something went out
  uint8_t t[PN]; want(t); int runs = 0; for (int i = 0; i < PN; i++) runs += t[i] != sent[i] && (!i || t[i - 1] == sent[i - 1]); int join = runs > 6 ? 8 : 0;      // many changes (compare, undo of a lot): short stretches between them go along
  // a sound's new number first, then its data: that is the order in which the GR-50 does it
  for (int i = 0; i < PN; i++) if (t[i] != sent[i]) { int e = i; for (int j = i; j < PN && j <= e + 1 + join; j++) if (t[j] != sent[j]) e = j; int n = e - i + 1; if (!write(PLAYING + i, t + i, n)) return false; memcpy(sent + i, t + i, n); for (int j = i; j < i + n; j++) { wroteV[j] = t[j]; wroteT[j] = millis() | 1; unsure[j] = sentAgain(unsure[j]); } return true; }
  for (int k = 0; k < 12; k++) { int id = toneId(t, k); if (loaded[k] == id) continue;
    if (loaded[k] >= 192 && !has(toneHave, loaded[k] & 63)) { ask(TONEN, loaded[k] & 63, TONES + 256 * (loaded[k] & 63), TN); return true; }      // what is in there now must be known, or undo could not bring it back
    const uint8_t* d = toneData(id); if (!d) { ask(TONEN, id & 63, TONES + 256 * (id & 63), TN); return true; }
    uint8_t b[TN]; memcpy(b, d, TN); if (!write(TONEBUF + TN * k, b, TN, 60)) return false; loaded[k] = id; wroteTone[k] = id; wroteT[PN + k] = millis() | 1; unsure[PN + k] = sentAgain(unsure[PN + k]); return true; }
  return false;
}
static int left(uint64_t v) { return 64 - __builtin_popcountll(v); }
static void poll() {
  if (!m) return; for (int i = 0; i < 6; i++) if (gr50::r.level[i] > 2) loudAt = millis(); watchText();
  static uint32_t bankOn = 1, toneOn = 1;                              // the lists go to the disk once they are complete and he isn't playing (writing stops the loop for a moment)
  if (quiet(3000) && asking == IDLE) { if (bankOn != bankVer && !left(bankNew)) { bankOn = bankVer; toDisk("/bank.bin", m->bank[0], sizeof m->bank); } else if (toneOn != toneVer && !left(toneNew)) { toneOn = toneVer; toDisk("/tone.bin", m->tone[0], sizeof m->tone); } }
  if (!gr50::alive()) { if (asking > IDLE) failed(); if (asking < 0) { saving = false; say("The GR-50 went away while saving. Check " + label(saveTo)); } asking = IDLE; checked = sensHave = false; bankNew = toneNew = 0; return; }
  if (asking <= IDLE) gr50::answering = gr50::question = false;
  if (!gr50::answering && (gr50::busy() || (int32_t)(millis() - gr50::qWait) < 0)) { if (asking > IDLE) inT = millis(); return; }
  if (asking > IDLE) {                                                 // the question is out. A file that comes in now waits for the answer
    gr50::answering = true; if (millis() - inT <= (uint32_t)(500 + inN)) return; gr50::answering = false; if (++tries < 3 && !gr50::busy()) question(); else failed(); return;
  }
  if (asking == -2) { if (write(BANK + PN * saveTo, saveData, PN, 200)) asking = -1; return; }      // the old one is safe: now the new one, then look
  if (asking < 0) { ask(CHECK, saveTo, BANK + PN * saveTo, PN); return; }
  if (gr50::metering() && (wantPc >= 0 || saving || needBank || toolsDone || readNow || sensLook || memcmp(sens, sensWant, 6) || (have && wants()))) return;      // the string meter is coming in: everything else waits until that has stopped
  if (wantPc >= 0) { int n = wantPc; wantPc = -1; memset(wroteT, 0, sizeof wroteT); if (const char* e = gr50::patch(n)) say(e); else if (n == pn) arrive(n); gr50::qWait = millis() + 120; return; }
  if (saving) { ask(OLD, saveTo, BANK + PN * saveTo, PN); return; }
  if ((int32_t)(millis() - askAgain) < 0) return;
  if (needBank && pn >= 0) { ask(BANKN, pn, BANK + PN * pn, PN); return; }
  if ((have && !checked && wants()) || (readNow && pn >= 0)) { ask(PATCH, 0, PLAYING, PN); return; }
  if (have && checked && sendNext()) return;
  if (sensHave) for (int s = 0; s < 6; s++) if (sens[s] != sensWant[s]) { if (write(SENS + s, sensWant + s, 1, 100)) { sens[s] = sensWant[s]; sensLook = true; } return; }
  if (sensLook) { ask(SENSE, 0, SENS, 6); return; }                    // read back: if one got lost, the line above sends it again
  if (toolsDone) { if (toolsNext) toolsNext(); return; }                // the backup asks its own questions (store.h)
  if (!phone() || !gr50::rosetta()) return;
  if (pn >= 0 && (!checked || (stale && !ab)) && quiet(1000)) { ask(PATCH, 0, PLAYING, PN); return; }
  if (pn >= 0 && checked && !ab && quiet(1000) && millis() - wroteAt > 1000) {      // look at what we sent
    for (int k = 0; k < 12; k++) if (unsure[PN + k]) { ask(TLOOK, k, TONEBUF + TN * k, 24); return; }
    for (int i = 0; i < PN; i++) if (unsure[i]) { ask(PATCH, 0, PLAYING, PN); return; }
  }
  if (tab == 7 && !sensHave && quiet(1000)) { ask(SENSE, 0, SENS, 6); return; }
  static int f9N = 0; if (gr50::r.rawN || tab != 7) f9N = 0;
  if (tab == 7 && sensHave && f9N < 3 && millis() - gr50::f9 > 1200) { gr50::f9 = millis() | 1; f9N++; gr50::M.write((uint8_t)0xF9); return; }      // OS 0.7 then sends its string meter for 2 s. Three times without an answer = an older OS
  if (!quiet(4000)) return;                                            // the long lists only while he clearly isn't playing
  if (tab == 2 || tab == 1) for (int i = 0; i < 64; i++) if (!has(bankNew, i)) { ask(BANKN, i, BANK + PN * i, PN); return; }
  if (tab == 4 && have) for (int k = 0; k < 12; k++) { int i = toneId(cur, k); if (i >= 192 && !has(toneNew, i & 63)) { i &= 63; ask(TONEN, i, TONES + 256 * i, TN); return; } }      // the tones of this patch first
  if (tab == 4) for (int i = 0; i < 64; i++) if (!has(toneNew, i)) { ask(TONEN, i, TONES + 256 * i, TN); return; }
}
}
