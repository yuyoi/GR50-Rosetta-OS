"""The colour screen in every state, drawn by the same code as in the panel, on one sheet to look at.   python tools/sim/look_screen.py [sheet.png]        PC only, a few seconds"""
import io, os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path.insert(0, HERE); import test_panel as T; from test_panel import *
from PIL import Image, ImageDraw
def main(out):
    tidy(); build(); T.ROM = "0.7"; pics = []; b = Bench(62, tab=1); P7 = None
    def pic(say, b=None): b = b or main.b; r = b.p.req("/screen.bmp"); pics.append((say, Image.open(io.BytesIO(r[1])).convert("RGB")))
    main.b = b; pic("GR-50 text (as today)"); [b.ring(k, None, .5) for k in (6, 4, 2)]; b.run(250); pic("three strings ring"); b.run(6000)
    def page(first, what, n=40):
        b.u.key(first)
        for _ in range(n):
            if what in b.u.lcd()[1]: b.run(700); return
            b.u.key("AUP")
        raise AssertionError("no page " + what + str(b.u.lcd()))
    def press(k, what):
        for _ in range(8):
            b.u.key(k); b.run(700)
            if what in b.u.lcd()[0]: return
        raise AssertionError("no page " + what + str(b.u.lcd()))
    for w in ("Reverb Type", "Reverb Time", "Reverb Level"): page("COM", w); pic(w)
    b.post("/cfg", chip=2); page("COM", "Reverb Type"); pic("the same patch, set to the v4 chip"); b.set([(16, 4), (17, 6), (18, 1)]); b.run(900); pic("v4: octave fuzz"); b.post("/cfg", chip=1); b.run(300); pic("v3: flanger"); b.post("/act", do="back"); b.run(900)
    press("PLAY", "MasterTune"); b.run(3000); pic("GR-50's tuner page, nothing plucked"); b.u.string(5, pluck(hz(OPEN[5] + .21), 3), .5); b.run(900); pic("string 5, 21 cents high"); b.run(3500); b.u.string(4, pluck(hz(OPEN[4]), 3), .5); b.run(900); pic("string 4 in tune"); b.run(3500); b.u.string(3, pluck(hz(OPEN[3] - 2), 3), .5); b.run(900); pic("string 3, two half steps low (3 or more: the GR-50 hears nothing)")
    b.run(4000); press("PLAY", "Play I"); b.tab = 6; b.run(600); b.post("/act", do="strum"); b.run(600); pic("all six at once, waiting"); [b.u.string(k, pluck(hz(OPEN[k] + c / 100), 3), .5) for k, c in ((1, 1), (2, -20), (3, 0), (4, 2), (5, 30), (6, -1))]; b.run(1300); pic("all six at once"); b.tab = 1; b.run(5000)
    b.post("/cfg", view=1); b.run(600); pic("Big name"); b.post("/pc", n=1); b.run(4000); pic("Big name, two words"); b.post("/list", set="013e05"); b.tab = 2; b.run(90000); b.tab = 1; b.run(600); pic("Big name, set list"); b.set([(18, 2)]); b.run(400); b.post("/act", do="ab"); b.run(500); pic("Big name, comparing"); b.post("/act", do="ab"); [b.ring(k, None, .5) for k in (6, 3)]; b.run(200); pic("Big name, strings"); press("COM", "COM"); pic("Big name on, but in a menu"); b.end()
    q = Unit("stock"); d = os.path.join(TMP, "look%d" % os.getpid()); p = Panel(q, d); p.run(700); pics.append(("Roland's own OS", Image.open(io.BytesIO(p.req("/screen.bmp")[1])).convert("RGB"))); p.run(6000); pics.append(("Roland's own OS, later", Image.open(io.BytesIO(p.req("/screen.bmp")[1])).convert("RGB")))
    shutil.rmtree(d, ignore_errors=True); w, h = pics[0][1].size; C = 3; R = -(-len(pics) // C); s = Image.new("RGB", (C * (w + 12), R * (h + 30)), (70, 70, 70)); g = ImageDraw.Draw(s)
    for i, (t, m) in enumerate(pics): x, y = i % C * (w + 12) + 6, i // C * (h + 30); g.text((x, y + 8), t, fill=(255, 255, 255)); s.paste(m, (x, y + 24))
    s.save(out); print(len(pics), "pictures on", out)
if __name__ == "__main__": main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(TMP, "screens.png"))
