// The ESP firmware (everything but Wi-Fi and updates) as a DLL. Built and driven by tools/sim/gr50_sim.py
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
#include "web.h"
HardwareSerial Serial, Serial1; ESPClass ESP; FatShim FFat; WebServer http(80);
typedef void (*Tx)(const uint8_t*, uint32_t); static Tx cbTx;
#define X extern "C" __declspec(dllexport)
X uint32_t h_ms = 1000, h_baud = 31250;
namespace host { std::deque<uint8_t> rx; std::string root; long diskLeft = -1; void wait(uint32_t n) { h_ms += n; } void tx(const uint8_t* b, size_t n) { cbTx(b, (uint32_t)n); } }
X void h_setup(const char* root, Tx t) { host::root = root; cbTx = t; gr50::begin(); ui::begin(); bool disk = FFat.begin(true); syn::begin(disk); tune::begin(); store::begin(); web::begin(); http.heads.clear(); }
X void h_loop() { gr50::poll(); syn::poll(); tune::poll(); store::poll(); ui::poll(); }
X void h_rx(const uint8_t* b, uint32_t n) { host::rx.insert(host::rx.end(), b, b + n); }
X void h_disk(int left) { host::diskLeft = left; }
X void h_arg(const char* k, const char* v) { if (!k) { http.args.clear(); http.heads.clear(); } else http.args[k] = v; }
X void h_head(const char* k, const char* v) { http.heads[k] = v; }
X int h_req(const char* path, int post, const char* fname, const uint8_t* b, uint32_t n) {
  http.code = 0; http.out.clear(); http.disposition.clear(); auto i = http.routes.find(std::string(post ? "P" : "G") + path); if (i == http.routes.end()) i = http.routes.find(std::string("A") + path); if (i == http.routes.end()) return 404; auto& r = i->second;
  if (r.up && fname) { http.heads["Content-Type"] = "multipart/form-data"; auto& u = http.u; u.filename = fname; u.totalSize = u.currentSize = 0; u.status = UPLOAD_FILE_START; r.up();
    for (uint32_t o = 0; o < n; o += sizeof u.buf) { u.currentSize = min<size_t>(sizeof u.buf, n - o); memcpy(u.buf, b + o, u.currentSize); u.status = UPLOAD_FILE_WRITE; r.up(); u.totalSize += u.currentSize; }
    u.status = UPLOAD_FILE_END; r.up(); }
  r.f(); return http.code;
}
X uint32_t h_body(const char** p) { *p = http.out.data(); return (uint32_t)http.out.size(); }
X const char* h_type() { return http.type.c_str(); } X const char* h_disp() { return http.disposition.c_str(); }
