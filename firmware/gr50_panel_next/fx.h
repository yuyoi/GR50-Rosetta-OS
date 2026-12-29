// What the eight effect types really are. It depends on the effects chip (IC17), so there is one table per chip, for the phone (GET /fx) and the colour screen alike.
// The GR-50 keeps three numbers in a patch: type 0-7, time 0-7, level 0-7 (its own page shows type + 1, time + 1, level). c = level * 8 + time = 0-63.
#pragma once
#include <Arduino.h>
namespace fx {
enum How : uint8_t { SPLIT, TWO, THREE, ONE };                       // SPLIT: knob A = c / 4, knob B = c % 4 | TWO: A = time, B = level | THREE: A = time, B = level in 3 steps | ONE: A = c
struct Fx { const char* name; uint8_t type, lo, hi; How how; const char *a, *as, *b, *bs, *tip; int8_t def; };      // lo-hi = the part of c that belongs to it; a = "" = only four settings, knob B; as / bs = what the steps are called, "|" between them ("" = just numbers), def = the c it starts with when he picks it
struct Chip { const char* name; const Fx* f; int n; };
// Rosetta v3 (tools/build_fx3.py), from the programs: filter 110 Hz * 2^(0.4 k), delay_frames(), feedback 0 / 38 / 63 / 75 %, crush and drive in doublings, tone = one pole 1, 1/2, 1/4, 1/8
#define SHADES "Bright|Warm|Dark|Darkest"
static const Fx V3[] = {
  {"FILTER", 0, 0, 63, SPLIT, "Cutoff", "110 Hz|145 Hz|190 Hz|250 Hz|335 Hz|440 Hz|580 Hz|765 Hz|1.0 kHz|1.3 kHz|1.8 kHz|2.3 kHz|3.1 kHz|4.0 kHz|5.3 kHz|7.0 kHz", "Shape", "Low pass|Low pass, peak|Band|Band, peak", "Band shapes at a high cutoff get quiet.", 38},
  {"HALL", 1, 0, 63, THREE, "Length", "", "Hall", "Off, clean|Half|Full", "The clean sound is always in it.", 53},
  {"DELAY", 2, 0, 63, SPLIT, "Echo time", "40 ms|60 ms|80 ms|100 ms|120 ms|150 ms|180 ms|200 ms|230 ms|260 ms|300 ms|333 ms|375 ms|420 ms|460 ms|495 ms", "Repeats", "One|A few|More|Most", "The clean sound is always in it.", 45},
  {"LO-FI", 3, 0, 31, SPLIT, "Crush", "", "Tone", SHADES, "", 13},
  {"AMP", 3, 32, 39, SPLIT, "Dirt", "Less|Most", "Tone", SHADES, "Drive through a speaker filter. Mono.", 33},
  {"DRIVE", 3, 40, 63, SPLIT, "Dirt", "", "Tone", SHADES, "Mono.", 49},
  {"FLANGER", 4, 0, 63, ONE, "Position", "", nullptr, nullptr, "Stands still: every position is another colour. Moving needs a new OS.", 20},
  {"JUNO + HALL", 5, 0, 63, ONE, "Position", "", nullptr, nullptr, "Stands still: moving needs a new OS.", 30},
  {"JUNO 1", 6, 0, 63, ONE, "Position", "", nullptr, nullptr, "Stands still: moving needs a new OS.", 30},
  {"JUNO 2", 7, 0, 63, ONE, "Position", "", nullptr, nullptr, "Stands still: moving needs a new OS.", 30}};
// Rosetta v4, a CANDIDATE (tools/fx4_layout.py, docs/LANE_FX.md): types 1, 2, 3, 6, 7 and type 4 level 4-7 are the same as in v3. Two halves of a level (Time 1-4, 5-8) = knob A here
#define DIRT4 "Crunch|Drive|More|Full"
static const Fx V4[] = {
  {"FILTER", 0, 0, 63, SPLIT, "Cutoff", "110 Hz|145 Hz|190 Hz|250 Hz|335 Hz|440 Hz|580 Hz|765 Hz|1.0 kHz|1.3 kHz|1.8 kHz|2.3 kHz|3.1 kHz|4.0 kHz|5.3 kHz|7.0 kHz", "Shape", "Low pass|Low pass, peak|Band|Band, peak", "Band shapes at a high cutoff get quiet.", 38},
  {"HALL", 1, 0, 63, THREE, "Length", "", "Hall", "Off, clean|Half|Full", "The clean sound is always in it.", 53},
  {"DELAY", 2, 0, 63, SPLIT, "Echo time", "40 ms|60 ms|80 ms|100 ms|120 ms|150 ms|180 ms|200 ms|230 ms|260 ms|300 ms|333 ms|375 ms|420 ms|460 ms|495 ms", "Repeats", "One|A few|More|Most", "The clean sound is always in it.", 45},
  {"AMP", 3, 0, 7, SPLIT, "Kind", "Single|Double, left and right", "Dirt", DIRT4, "With a speaker behind it. Follows how hard you pick.", 1},
  {"AMP + ECHO", 3, 8, 15, SPLIT, "Echo", "375 ms|115 ms, slapback", "Dirt and echo", "Drive, short|Drive, long|Full, short|Full, long", "", 8},
  {"AMP + ROOM", 3, 16, 23, SPLIT, "Place", "Room|Hall", "Dirt and room", "Drive, a little|Drive, much|Full, a little|Full, much", "", 16},
  {"WAH", 3, 24, 27, SPLIT, "", "", "Pedal at", "630 Hz|900 Hz|1290 Hz|1830 Hz", "The pedal stands still. With drive.", 25},
  {"TALKING", 3, 28, 31, SPLIT, "", "", "Vowel", "oo|eh|ah|ee", "Drive through a mouth. Stands still.", 30},
  {"OLD AMP", 3, 32, 39, SPLIT, "Dirt", "Less|Most", "Tone", SHADES, "The amp of v3. Mono.", 33},
  {"DRIVE", 3, 40, 63, SPLIT, "Dirt", "", "Tone", SHADES, "Mono.", 49},
  {"VELCRO FUZZ", 4, 0, 7, SPLIT, "Echo", "No echo|Echo", "Splutter", "Smooth|Some|More|Most", "", 1},
  {"OCTAVE FUZZ", 4, 8, 15, SPLIT, "Echo on the left", "No echo|Echo", "Note", "Only the octave|A little|Some|Most", "One note at a time. Growls on chords.", 9},
  {"BOWED FUZZ", 4, 16, 23, SPLIT, "Echo", "No echo|Echo", "Fades in over", "1 s|0.5 s|0.25 s|0.13 s", "", 18},
  {"HOWL", 4, 24, 31, SPLIT, "Pitch", "Lower|Higher", "Feedback", "Some|More|Wild|Wildest", "", 24},
  {"DRONE FUZZ", 4, 32, 39, SPLIT, "Drone", "B and F#|E and B", "Rings", "Short|Longer|Long|Longest", "Tuned for drop B.", 33},
  {"BLOOM", 4, 40, 47, SPLIT, "Kind", "Normal|Slow and strong", "Overtone", "630 Hz|900 Hz|1290 Hz|1580 Hz", "Clean, a feedback note grows behind it.", 41},
  {"TREMOLO", 4, 48, 51, SPLIT, "", "", "Speed", "3 Hz|5 Hz|7 Hz|7 Hz, deep", "With drive.", 49},
  {"CHOPPER", 4, 52, 55, SPLIT, "", "", "Speed", "2 Hz|5 Hz|7 Hz|10 Hz", "With drive, the sound is cut up.", 53},
  {"WALL", 4, 56, 59, SPLIT, "", "", "Dirt", DIRT4, "Many guitars at once.", 57},
  {"BACKWARDS FUZZ", 4, 60, 63, SPLIT, "", "", "Dirt", DIRT4, "Every note comes in backwards.", 61},
  {"JUNO + HALL", 5, 0, 63, ONE, "Position", "", nullptr, nullptr, "Stands still: moving needs a new OS.", 30},
  {"JUNO", 6, 0, 63, ONE, "Position", "", nullptr, nullptr, "Stands still: moving needs a new OS.", 30},
  {"WIDE", 7, 0, 7, SPLIT, "Kind", "Dry|Roomy", "How wide", "A little|Some|More|Most", "", 2},
  {"PING-PONG", 7, 8, 15, SPLIT, "Echo", "187 and 375 ms|250 and 500 ms", "Repeats", "One|A few|More|Most", "", 9},
  {"SPRING", 7, 16, 23, SPLIT, "Size", "Small|Big", "Spring", "A little|A little, long|Much|Much, long", "", 17},
  {"GATED", 7, 24, 31, SPLIT, "Reverb", "Stops short|Backwards", "How much", "A little|Some|More|Most", "", 26},
  {"DRONE STRINGS", 7, 32, 39, SPLIT, "Drone", "B and F#|E and B", "How much", "A little|Some|More|Most", "Tuned for drop B.", 33},
  {"SHIMMER", 7, 40, 47, SPLIT, "Length", "Short|Long", "How much", "A little|Some|More|Most", "Good on single notes, weak on chords.", 41},
  {"BODY", 7, 48, 55, SPLIT, "Kind", "Normal|Stronger", "Body", "Banjo|Dobro|Little box|Old radio", "", 48},
  {"SHADOW", 7, 56, 63, SPLIT, "Kind", "Normal|Slower", "How loud", "Soft|Some|More|Most", "A soft flute behind the note. One note at a time.", 57}};
static const Fx ROLAND[] = {
  {"ROOM 1", 0, 0, 63, TWO, "Time", "", "Level", "0|1|2|3|4|5|6|7", "", 45}, {"ROOM 2", 1, 0, 63, TWO, "Time", "", "Level", "0|1|2|3|4|5|6|7", "", 45}, {"HALL 1", 2, 0, 63, TWO, "Time", "", "Level", "0|1|2|3|4|5|6|7", "", 45}, {"HALL 2", 3, 0, 63, TWO, "Time", "", "Level", "0|1|2|3|4|5|6|7", "", 45},
  {"PLATE", 4, 0, 63, TWO, "Time", "", "Level", "0|1|2|3|4|5|6|7", "", 45}, {"DELAY 1", 5, 0, 63, TWO, "Time", "", "Level", "0|1|2|3|4|5|6|7", "", 45}, {"DELAY 2", 6, 0, 63, TWO, "Time", "", "Level", "0|1|2|3|4|5|6|7", "", 45}, {"DELAY 3", 7, 0, 63, TWO, "Time", "", "Level", "0|1|2|3|4|5|6|7", "", 45}};
static const Chip CHIPS[] = {{"Roland's own", ROLAND, 8}, {"Rosetta v2 or v3", V3, 10}, {"Rosetta v4, not burned yet", V4, sizeof V4 / sizeof V4[0]}};
constexpr int NCHIPS = 3; static int chip = 1;                      // which one is in the box: set on the phone, More. The panel cannot see the chip
static const Fx& of(int type, int time, int level) { const Chip& k = CHIPS[chip]; int c = level * 8 + time; for (int i = 0; i < k.n; i++) if (k.f[i].type == type && c >= k.f[i].lo && c <= k.f[i].hi) return k.f[i]; return k.f[0]; }
static String step(const char* list, int i) { if (!list || !*list) return String(i + 1); for (; i && *list; list++) if (*list == '|') i--; const char* e = strchr(list, '|'); return e ? String(list).substring(0, e - list) : String(list); }
static String text(int type, int time, int level) {                 // "DELAY 333 ms, A few"
  const Fx& f = of(type, time, level); int c = level * 8 + time - f.lo, a = f.how == SPLIT ? c >> 2 : f.how == ONE ? c : time, b = f.how == SPLIT ? c & 3 : f.how == THREE ? (!level ? 0 : level < 5 ? 1 : 2) : level;
  return String(f.name) + " " + (*f.a ? step(f.as, a) + (f.b ? ", " : "") : String("")) + (f.b ? step(f.bs, b) : String(""));
}
static String js(const char* s) { return s ? String("\"") + s + "\"" : String("null"); }
static String json() {
  String o = String("{\"chip\":") + chip + ",\"chips\":[";
  for (int k = 0; k < NCHIPS; k++) { if (k) o += ","; o += String("{\"name\":") + js(CHIPS[k].name) + ",\"fx\":["; for (int i = 0; i < CHIPS[k].n; i++) { const Fx& f = CHIPS[k].f[i]; if (i) o += ","; o += String("{\"name\":") + js(f.name) + ",\"type\":" + (int)f.type + ",\"lo\":" + (int)f.lo + ",\"hi\":" + (int)f.hi + ",\"how\":" + (int)f.how + ",\"a\":" + js(f.a) + ",\"as\":" + js(f.as) + ",\"b\":" + js(f.b) + ",\"bs\":" + js(f.bs) + ",\"tip\":" + js(f.tip) + ",\"def\":" + (int)f.def + "}"; } o += "]}"; }
  return o + "]}";
}
}
