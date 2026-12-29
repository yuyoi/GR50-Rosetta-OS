// What the panel keeps for him on its own disk: favourites, the set list, and backups of the whole GR-50 as ordinary .syx files.
#pragma once
#include "syn.h"
namespace store {
static uint8_t fav[16] = {0}, list[64]; static int listN = 0, at = -1; static uint32_t ver = 1;
static bool isFav(int n) { return fav[n >> 3] >> (n & 7) & 1; }
static void keep() { Preferences p; p.begin("syn", false); p.putBytes("fav", fav, 16); p.putBytes("list", list, listN); p.putInt("listn", listN); p.end(); ver++; }
static void load() { Preferences p; p.begin("syn", true); p.getBytes("fav", fav, 16); listN = constrain(p.getInt("listn", 0), 0, 64); if (listN && p.getBytes("list", list, 64) != (size_t)listN) listN = 0; p.end(); }
static void follow() { static int was = -9; if (syn::pn == was) return; was = syn::pn; if (at >= 0 && at < listN && list[at] == was) return; int f = -1; for (int k = 0; k < listN; k++) { int i = (max(at, 0) + k) % listN; if (list[i] == was) { f = i; break; } } if (f >= 0) at = f; }
static int next(int d) {                                              // the place in the list one further, or -1
  if (!listN) return -1; int i = at >= 0 && at < listN && list[at] == syn::pn ? at : -1; for (int k = 0; i < 0 && k < listN; k++) if (list[k] == syn::pn) i = k;
  return i >= 0 ? (i + d + listN) % listN : at >= 0 && at < listN ? at : d > 0 ? 0 : listN - 1;      // he is on a patch outside the list: back to where he was
}
// ---- backup: every place a full bank file has (tools/make_bank.py), 137 questions, about 40 s. Only on his tap
struct Part { uint32_t at; uint16_t len; uint8_t times; uint16_t step; };
static const Part PARTS[] = {{0x52u << 14, 19, 1, 0}, {(0x52u << 14) + 128, 24, 1, 0}, {(0x52u << 14) + 256, 250, 1, 0}, {5u << 14, 256, 4, 256}, {(3u << 14) + 128 + 16, 256, 1, 0}, {(3u << 14) + 384 + 16, 84, 1, 0}, {8u << 14, 246, 64, 256}, {0x51u << 14, 188, 64, 188}};
constexpr int STEPS = 1 + 1 + 1 + 4 + 1 + 1 + 64 + 64; static int step = -1; static File out; static String outName, last;
static bool place(int i, uint32_t& a, int& n, int& kind, int& k) { for (kind = 0; kind < 8; kind++) { if (i < PARTS[kind].times) { a = PARTS[kind].at + (uint32_t)PARTS[kind].step * i; n = PARTS[kind].len; k = i; return true; } i -= PARTS[kind].times; } return false; }
static void ask() { uint32_t a; int n, kind, k; if (place(step, a, n, kind, k)) syn::ask(syn::TOOLS, step, a, n); }
static void stop(const String& why) { if (out) out.close(); if (why.length()) { FFat.remove("/new.syx"); syn::say(why); } step = -1; syn::toolsDone = nullptr; syn::toolsNext = nullptr; }
static void got(bool ok) {
  uint32_t a; int n, kind, k; if (!ok || !place(step, a, n, kind, k)) { stop("No backup: the GR-50 did not answer"); return; }
  uint8_t f[280]; int z = syn::frame(f, 0x12, a, syn::m->in, n); if (out.write(f, z) != (size_t)z) { stop("No backup: the disk is full"); return; }
  if (kind == 7) { memcpy(syn::m->bank[k], syn::m->in, n); syn::bankHave |= 1ull << k; syn::bankNew |= 1ull << k; } else if (kind == 6) { memcpy(syn::m->tone[k], syn::m->in, n); syn::toneHave |= 1ull << k; syn::toneNew |= 1ull << k; }
  if (++step < STEPS) return;                                          // poll() in syn.h asks the next one when the GR-50 listens again
  out.close(); FFat.remove(outName); bool good = FFat.rename("/new.syx", outName); syn::bankVer++; syn::toneVer++; stop(""); syn::say(good ? "Backup made" : "No backup: the disk did not take the name"); ver++;
}
static bool goodName(const String& s) { if (!s.length() || s.length() > 24) return false; for (unsigned i = 0; i < s.length(); i++) { char c = s[i]; if (!(isalnum((unsigned char)c) || c == '-' || c == '_')) return false; } return true; }
static String path(const String& n) { return "/bk/" + n + ".syx"; }
static const char* backup(const String& name) {
  if (!syn::disk) return "No disk in the panel"; if (step >= 0) return "A backup is running"; if (syn::saving || syn::asking) return "One moment, the GR-50 is answering something else"; if (!gr50::alive()) return "The GR-50 is not answering"; if (!goodName(name)) return "Name: letters, numbers and - only";
  if (FFat.freeBytes() < 100000) return "The disk is full, delete an old backup first"; if (!FFat.exists("/bk")) FFat.mkdir("/bk"); if (FFat.exists(path(name))) return "That name is taken";
  out = FFat.open("/new.syx", "w"); if (!out) return "The disk did not take the file"; outName = path(name); step = 0; syn::toolsDone = got; syn::toolsNext = ask; return nullptr;
}
static const char* putBack(const String& name) {                      // the whole file goes to the GR-50, memory and all
  if (!goodName(name) || !FFat.exists(path(name))) return "That backup is not there"; if (step >= 0 || gr50::busy() || syn::saving) return "Still busy, one moment"; if (!gr50::alive()) return "The GR-50 is not answering";
  File f = FFat.open(path(name), "r"); if (!f) return "That backup is not there"; uint8_t b[512]; bool first = true, ok = true; gr50::hold = true; size_t n;
  while (ok && (n = f.read(b, sizeof b)) > 0 && n <= sizeof b) { ok = gr50::put(b, n, first, 60); first = false; } f.close(); if (!ok) gr50::qLen = gr50::qAt = 0; gr50::hold = false; return ok ? nullptr : "The file does not fit";
}
static void begin() { load(); }
static void poll() {
  follow(); static bool was = false; bool b = gr50::busy() && gr50::file; if (was && !b) { syn::bankNew = syn::toneNew = 0; syn::sensHave = false; syn::stale = true; } was = b;      // somebody sent a file: read everything again when there is time
}
}
