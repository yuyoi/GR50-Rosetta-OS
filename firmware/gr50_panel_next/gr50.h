// The two wires to the GR-50: what its screen says, and changing patches from the phone.
#pragma once
#include "config.h"
#include "reader.h"
namespace gr50 {
static HardwareSerial& M = Serial1; static Reader r; static uint32_t lastRx = 0, askAt = 0, nIn = 0, asks = 0; static bool dirty = true;
static bool alive() { return lastRx && millis() - lastRx < 1500; }   // the GR-50 sends a sign of life about 3 times a second
static bool rosetta() { return r.full(); }                           // only our OS sends its screen
// ---- anything the PC or phone wants to send: up to 64 KB, out at MIDI speed, a pause after every F7. Our own questions wait until it is done
constexpr size_t QMAX = 65536, LOG = 4096; static uint8_t *q = nullptr, *lg = nullptr; static size_t qLen = 0, qAt = 0, lgN = 0; static uint32_t qWait = 0, qGap = 60, gapNow = 60, qFree = 0;      // gapNow = for what is going out now: files 60 ms or what the sender asked, our own small messages less
static bool hold = false, file = false, question = false, answering = false;                                                     // hold = the file is still coming in, file = what goes out now is one, question = what goes out now asks something, answering = it is out and the answer is on its way (the GR-50 hears nothing then, so nothing else may start)
static bool busy() { return hold || qAt < qLen; }
static bool put(const uint8_t* p, size_t n, bool first, int gap = -1) { if (!q) return false; if (first) { if (qAt < qLen) return false; qLen = qAt = 0; file = hold; gapNow = gap < 0 ? qGap : gap; } if (qLen + n > QMAX) return false; memcpy(q + qLen, p, n); qLen += n; return true; }
// OS 0.7 loses a byte now and then while it sends its string meter (F9, 2 s). If that byte was a 0 the checksum still fits, and the GR-50 stores everything behind it one place off.
// So: no message starts until the meter has stopped (300 ms without an answer = this OS has no meter)
static uint32_t f9 = 0;
static bool metering() { return f9 && millis() - f9 < (r.rawN && (int32_t)(r.rawAt - f9) >= 0 ? 2300u : 300u); }
static void pump() {
  while (!hold && qAt < qLen && (int32_t)(millis() - qWait) >= 0) {
    if ((metering() || answering) && (!qAt || q[qAt - 1] == 0xF7)) return;
    if (M.availableForWrite() < 1) return;                         // the port takes it at 31250 baud
    uint8_t c = q[qAt++]; M.write(c); uint32_t now = micros(); if ((uint32_t)(qFree - now) > 1000000) qFree = now; qFree += 320;      // qFree = when the last byte has really left. More than 1 s ahead = it is old: after 36 quiet minutes the signed test took it for the future, and the next file hung for up to half an hour
    if (c == 0xF7 && question) { question = false; answering = true; }
    if (c == 0xF7) { qWait = millis() + (int32_t)(qFree - now) / 1000 + 1 + gapNow; }
  }
}
static bool rxFlip = false;                                          // true = the wire is on the far side of a transistor, the signal comes upside down
static void port() { M.setRxBufferSize(2048); M.begin(31250, SERIAL_8N1, PIN_MIDI_RX, PIN_MIDI_TX); if (MIDI_TX_INVERT) M.setTxInvert(true); if (rxFlip) M.setRxInvert(true); }
static void begin() { q = (uint8_t*)ps_malloc(QMAX); lg = (uint8_t*)ps_malloc(LOG); port(); }
// Which pin is a wire on? Percent of the time high, first with a weak pull down, then up: 0/100 = nothing there, 100/100 = something holds it high (a MIDI line at rest), 0/0 = held low
static String pins() {
  static const uint8_t P[] = {4, 5, 6, 7, 15, 16, 17, 18, 8, 3, 46, 1, 2, 42, 41, 40, 39, 38, 47, 21}; String s; M.end();
  for (uint8_t p : P) { int hi[2]; for (int k = 0; k < 2; k++) { pinMode(p, k ? INPUT_PULLUP : INPUT_PULLDOWN); delay(2); int n = 0; for (int i = 0; i < 400; i++) { n += digitalRead(p); delayMicroseconds(100); } hi[k] = n / 4; } pinMode(p, INPUT); s += String(p) + ": " + hi[0] + "/" + hi[1] + "\n"; }
  port(); return s;
}
// How high does the line on the RX pin swing? The GR-50 is asked for its screen first, so there is something to see
static String volts() {
  M.write((uint8_t)0xFD); M.flush(); M.end(); analogSetPinAttenuation(PIN_MIDI_RX, ADC_11db); int lo = 9999, hi = 0; long sum = 0; int n = 0; uint32_t t = millis();
  while (millis() - t < 150) { int v = analogReadMilliVolts(PIN_MIDI_RX); if (v < lo) lo = v; if (v > hi) hi = v; sum += v; n++; }
  port(); return String("lowest ") + lo + " mV, highest " + hi + " mV, average " + sum / n + " mV, " + n + " samples\n";
}
static void askChannel() { static const uint8_t q[] = {0xF0, 0x41, 0x10, 0x16, 0x11, 0x52, 0, 0, 0, 0, 2, 0x2C, 0xF7}; M.write(q, sizeof q); }
static void poll() {
  static bool was = false; pump();
  while (M.available()) { uint8_t c = M.read(); nIn++; if (lg && c < 0xF8) lg[lgN++ % LOG] = c; lastRx = millis() ? millis() : 1; if (r.feed(c)) dirty = true; }
  bool now = alive(); if (now != was) { was = now; dirty = true; asks = 0; if (!now) { r.clear(); r.ctl = -1; } }
  if (now && !busy() && !metering() && (int32_t)(millis() - qWait) >= 0 && millis() - askAt > (r.ctl > 15 ? 5000 : 700) && (!r.full() || r.ctl < 0 || r.ctl > 15)) {   // until everything is in: FD = send the whole screen
    askAt = millis(); if (!r.full()) { M.write((uint8_t)0xFD); if (++asks == 4) dirty = true; } else askChannel(); }
}
static const char* patch(int n) {                                    // 0-63 = I-11 to I-88, 64-127 = the card's. null = sent
  if (n < 0 || n > 127) return "No such patch"; if (!alive()) return "The GR-50 is not answering"; if (busy()) return "Still loading patches, one moment";
  if (r.ctl < 0) return "Still asking the GR-50 for its control channel"; if (r.ctl > 15) return "Control Channel is off in the GR-50's System menu";
  uint8_t m[2] = {(uint8_t)(0xC0 | r.ctl), (uint8_t)n}; M.write(m, 2); return nullptr;
}
}
