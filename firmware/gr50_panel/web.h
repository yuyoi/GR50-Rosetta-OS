// The phone page: the GR-50's screen live, and all 64 patches one tap away.
//   POST /midi (file upload, ?gap=ms) = send a .syx or any MIDI bytes to the GR-50    GET /midi = how far it is    GET /rx?from=N = what the GR-50 sent, as hex (last 4 KB)
//   GET /s = the screen as JSON    POST /pc?n=0..127 = choose a patch    GET /screen.bmp = the colour screen    /home = the house router    /update = new firmware
#pragma once
#include <WebServer.h>
#include "gr50.h"
#include "ui.h"
#include "home.h"
#include "fwupdate.h"
extern WebServer http;
namespace web {
static const char PAGE[] PROGMEM = R"HTML(<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>GR-50 Rosetta</title>
<style>body{margin:0 auto;padding:14px;max-width:560px;background:#030A14;color:#7FA6D8;font:17px system-ui,sans-serif}
#a,#b{font:700 min(7.6vw,42px)/1.5 ui-monospace,monospace;white-space:pre;text-align:center}#b{background:linear-gradient(90deg,#4A82FF,#26AEFF,#55E6F5);color:#020812;border-radius:8px}
.g{display:grid;grid-template-columns:repeat(8,1fr);gap:6px;margin:16px 0}button{font:600 17px system-ui,sans-serif;padding:12px 0;border:0;border-radius:6px;background:#0C1A2C;color:#7FA6D8}button.on{background:#26AEFF;color:#020812}
#l{display:grid;grid-template-columns:repeat(6,1fr);gap:8px;margin-top:12px}#l div{height:14px;border-radius:4px;background:linear-gradient(90deg,#26AEFF,#55E6F5) no-repeat #0C1A2C;background-size:0 100%}#m{min-height:1.5em}a{color:#26AEFF}</style><div id=a> </div><div id=b> </div><div id=l hidden></div><p id=m></p><div class=g id=g></div><p><a href=/home>Wi-Fi</a> &nbsp; <a href=/update>Update</a></p>
<script>const $=i=>document.getElementById(i);let hold=0;const say=t=>{$('m').textContent=t;hold=Date.now()+4000};
for(let n=6;n;n--){const d=document.createElement('div');d.title='String '+n;$('l').append(d)}for(let n=0;n<64;n++){const b=document.createElement('button');b.textContent=''+(1+(n>>3))+(1+(n&7));b.onclick=()=>fetch('/pc?n='+n,{method:'POST',headers:{'X-Rosetta':'1'}}).then(async r=>{if(!r.ok)say(await r.text())}).catch(()=>say('Lost the connection'));$('g').append(b)}
async function go(){let w=300;try{const s=await(await fetch('/s')).json();$('a').textContent=s.a;$('b').textContent=s.b;$('l').hidden=!s.l;if(s.l){w=60;[...$('l').children].forEach((d,i)=>d.style.backgroundSize=s.l[5-i]*100/31+'% 100%')}const p=/^Play.*I-([1-8])([1-8])/.exec(s.a),k=p?(p[1]-1)*8+(p[2]-1):-1;[...$('g').children].forEach((b,i)=>b.className=i==k?'on':'');if(Date.now()>hold)$('m').textContent=s.m}catch(e){$('m').textContent='Lost the connection'}setTimeout(go,w)}go()</script></html>)HTML";
static const char HOME[] PROGMEM = R"HTML(<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>GR-50 Wi-Fi</title>
<style>body{background:#030A14;color:#7FA6D8;font:17px/1.5 system-ui,sans-serif;max-width:30em;margin:1em auto;padding:0 1em}input,button{font:inherit;width:100%;box-sizing:border-box;margin:.3em 0;padding:.6em;border-radius:6px;border:1px solid #26AEFF;background:#0C1A2C;color:#fff}a{color:#26AEFF}</style>
<h2>Home Wi-Fi</h2><p>Now: <b>__STATE__</b></p><form method=post action=/home><input type=hidden name=do value=join><input name=name placeholder="Router name" maxlength=32 autocapitalize=off autocorrect=off required><input name=key type=password placeholder="Router password" maxlength=64><button>Join this router</button></form>
<form method=post action=/home><input type=hidden name=do value=wps><button>Join with the router's WPS button</button></form><form method=post action=/home><input type=hidden name=do value=forget><button>Forget the router</button></form><p>2.4 GHz only. <a href=/>Back</a> <a href=/home>Refresh</a> <a href=/scan>What does the antenna hear?</a></p></html>)HTML";
static String js(const uint8_t* t) { String s; for (int i = 0; i < 16; i++) { char c = t[i]; if (c == '"' || c == '\\') s += '\\'; if (c < 32) s += "\\u25aa"; else s += c == 0x7E ? '>' : c == 0x7F ? '<' : c; } return s; }
static String levels() { if (!gr50::r.meters) return "null"; String s = "["; for (int i = 0; i < 6; i++) { if (i) s += ','; s += gr50::r.level[i]; } return s + "]"; }     // string 1 first
static void begin() {
  http.on("/", [] { http.send_P(200, "text/html", PAGE); });
  http.on("/s", [] {
    const char* m = !gr50::alive() ? "Waiting for the GR-50" : !gr50::rosetta() ? "No answer. Is the back switch on MIDI? (Or it still has the stock ROMs)" : "";
    http.sendHeader("Cache-Control", "no-store"); http.send(200, "application/json", "{\"a\":\"" + js(gr50::r.text) + "\",\"b\":\"" + js(gr50::r.text + 16) + "\",\"m\":\"" + m + "\",\"l\":" + levels() + ",\"ctl\":" + gr50::r.ctl + ",\"in\":" + gr50::nIn + "}");
  });
  http.on("/pc", HTTP_POST, [] {
    if (http.header("X-Rosetta") != "1") { http.send(403, "text/plain", "Not from our own page"); return; }
    const char* why = http.arg("n").length() ? gr50::patch(http.arg("n").toInt()) : "Which patch?"; http.send(why ? 409 : 200, "text/plain", why ? why : "ok");
  });
  http.on("/midi", HTTP_GET, [] { http.sendHeader("Cache-Control", "no-store"); http.send(200, "application/json", String("{\"sent\":") + gr50::qAt + ",\"of\":" + gr50::qLen + ",\"rx\":" + gr50::lgN + "}"); });
  static const char* bad = nullptr; static bool first = true;
  http.on("/midi", HTTP_POST, [] {
    const char* w = http.header("X-Rosetta") != "1" ? "Not from our own page" : first ? "No file" : bad; first = true;
    http.send(w ? 409 : 200, "text/plain", w ? w : "sending");
  }, [] {
    if (!http.header("Content-Type").startsWith("multipart/")) return;      // a bare body has no upload() behind it: reading it restarted the ESP
    HTTPUpload& u = http.upload(); if (http.header("X-Rosetta") != "1") return;
    if (u.status == UPLOAD_FILE_START) { first = true; bad = gr50::busy() ? "Still sending the last one" : nullptr; gr50::hold = !bad; if (http.hasArg("gap")) gr50::qGap = constrain(http.arg("gap").toInt(), 0, 1000); }
    else if (u.status == UPLOAD_FILE_WRITE && !bad) { if (gr50::put(u.buf, u.currentSize, first)) first = false; else { bad = "Too big, 64 KB at most"; gr50::qLen = gr50::qAt = 0; } }
    else if (u.status == UPLOAD_FILE_END || u.status == UPLOAD_FILE_ABORTED) { if (u.status == UPLOAD_FILE_ABORTED && !bad) gr50::qLen = gr50::qAt = 0; gr50::hold = false; }
  });
  http.on("/pins", [] { http.sendHeader("Cache-Control", "no-store"); http.send(200, "text/plain", gr50::busy() ? String("Still sending, one moment") : gr50::pins()); });
  http.on("/volts", [] { http.sendHeader("Cache-Control", "no-store"); http.send(200, "text/plain", gr50::busy() ? String("Still sending, one moment") : gr50::volts()); });
  http.on("/flip", HTTP_POST, [] {
    if (http.header("X-Rosetta") != "1") { http.send(403, "text/plain", "Not from our own page"); return; }
    gr50::rxFlip = http.arg("on") == "1"; gr50::M.end(); gr50::port(); http.send(200, "text/plain", gr50::rxFlip ? "upside down" : "normal");
  });
  http.on("/rx", [] {
    size_t end = gr50::lgN, at = http.hasArg("from") ? (size_t)http.arg("from").toInt() : 0; if (at > end) at = end; if (end - at > gr50::LOG) at = end - gr50::LOG;
    String s; s.reserve((end - at) * 2 + 16); s += String(end) + "\n"; static const char* H = "0123456789abcdef"; for (; at < end && gr50::lg; at++) { uint8_t c = gr50::lg[at % gr50::LOG]; s += H[c >> 4]; s += H[c & 15]; }
    http.sendHeader("Cache-Control", "no-store"); http.send(200, "text/plain", s);
  });
  http.on("/screen.bmp", [] {
    if (!ui::ready) { http.send(503, "text/plain", "No screen"); return; }
    constexpr uint32_t N = ui::W * ui::H * 2; uint8_t h[66] = {'B', 'M'}; auto put = [&](int o, uint32_t v) { for (int i = 0; i < 4; i++) h[o + i] = v >> 8 * i; };
    put(2, 66 + N); put(10, 66); put(14, 40); put(18, ui::W); put(22, -ui::H); h[26] = 1; h[28] = 16; put(30, 3); put(34, N); put(54, 0xF800); put(58, 0x07E0); put(62, 0x001F);
    http.setContentLength(66 + N); http.send(200, "image/bmp", ""); http.client().write(h, 66); static uint8_t row[ui::W * 2]; const uint8_t* p = (const uint8_t*)ui::pic.getBuffer();
    for (int y = 0; y < ui::H; y++, p += sizeof row) { for (int x = 0; x < (int)sizeof row; x += 2) { row[x] = p[x + 1]; row[x + 1] = p[x]; } http.client().write(row, sizeof row); }
  });
  http.on("/scan", [] { http.sendHeader("Cache-Control", "no-store"); http.send(200, "text/plain", home::scan()); });
  http.on("/home", HTTP_GET, [] { String p = FPSTR(HOME); p.replace("__STATE__", home::state()); http.sendHeader("Cache-Control", "no-store"); http.send(200, "text/html", p); });
  http.on("/home", HTTP_POST, [] {
    String what = http.arg("do"), name = http.arg("name"), key = http.arg("key");
    if (what == "join" && (!name.length() || name.length() > 32 || key.length() > 64)) { http.send(400, "text/plain", "Name 1 to 32 letters, password up to 64"); return; }
    http.sendHeader("Location", "/home"); http.send(303, "text/plain", "ok"); delay(150);
    if (what == "wps") home::wps(); else if (what == "forget") home::forget(); else if (what == "join") home::set(0, name, key);
  });
}
}
