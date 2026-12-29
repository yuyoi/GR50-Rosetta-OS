// GR-50 Rosetta: colour screen + phone page, ESP32-S3 inside the GR-50. The GR-50's CPU sends its own screen text (our OS, tools/build_rosetta.py); this draws it.
// This is the copy with the new pages (sounds, effects, layers, strings, tuner, backup), not in the box yet: docs/LANE_MENUS.md. The one in the box is ../gr50_panel.
// Build with build.ps1. After the first flash, updates go over Wi-Fi at http://192.168.4.1/update
#include <WiFi.h>
#include <WebServer.h>
#include <FFat.h>
#include "config.h"
#include "gr50.h"
#include "fx.h"
#include "syn.h"
#include "tune.h"
#include "store.h"
#include "ui.h"
#include "home.h"
#include "fwupdate.h"
#include "web.h"
WebServer http(80);
static bool apUp = false, disk = false;                              // disk = 7.9 MB for patch and wave banks
void setup() {
  Serial.begin(115200);
  gr50::begin();
  ui::begin();                                                     // the screen first, Wi-Fi after
  disk = FFat.begin(true);                                         // true = a new, empty disk is formatted once
  syn::begin(disk); tune::begin(); store::begin();
  WiFi.persistent(false); home::load(); WiFi.setHostname("gr50"); WiFi.mode(WIFI_AP_STA);
  apUp = WiFi.softAP(WIFI_NAME, strlen(WIFI_PASS) ? WIFI_PASS : nullptr); WiFi.setSleep(false);
  web::begin(); fwupdate::begin(http); http.begin(); home::begin();
}
void loop() {
  gr50::poll(); syn::poll(); tune::poll(); store::poll(); ui::poll(); http.handleClient();
  home::serial(); home::poll(WiFi.softAPgetStationNum() > 0); fwupdate::poll(apUp);
  static uint32_t t = 0;
  if (millis() - t > 10000) { t = millis(); Serial.printf("version %s  disk %lu KB free  midi in %lu B  gr50 %s  rosetta %s  channel %d  home %s  heap %lu KB\n", fwupdate::VERSION, disk ? (unsigned long)(FFat.freeBytes() / 1024) : 0UL, (unsigned long)gr50::nIn, gr50::alive() ? "yes" : "no", gr50::rosetta() ? "yes" : "no", gr50::r.ctl + 1, home::state().c_str(), (unsigned long)ESP.getFreeHeap() / 1024); }
}
