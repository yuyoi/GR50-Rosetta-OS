"""Cuts single notes out of the Guitar-TECHS recordings (CC BY 4.0, samples/CREDITS.txt) for the note start test.  python -I tools/emu/cut_notes.py OUTFOLDER
Every note: 48 kHz mono float32, 60 ms before the string is let go to 700 ms after, high-passed at 40 Hz, scaled to 1 V peak to peak right after the pick. list.json: file, note, true period in ms measured from the string itself just after the pick, where the pick is, which strings can play it."""
import json, os, sys, wave
import numpy as np, mido
from scipy.signal import butter, sosfiltfilt, resample_poly
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "samples", "guitar_techs", "P1_techniques", "P1_techniques"); OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True); OPEN = [64, 59, 55, 50, 45, 40]; L = []
def load(p):
    w = wave.open(p); n, c, b = w.getnframes(), w.getnchannels(), w.getsampwidth(); r = np.frombuffer(w.readframes(n), np.uint8).reshape(-1, b)
    x = (r[:, -1].astype(np.int8).astype(np.float32) * 65536 + r[:, -2] * 256.0 + (r[:, -3] if b > 2 else 0)) / 8388608; return w.getframerate(), x.reshape(-1, c)[:, 0]
for kind in ("PalmMute", "Vibrato", "Bendings"):
    sr, x = load(os.path.join(R, "audio", "directinput", "directinput_%s.wav" % kind)); x = sosfiltfilt(butter(2, 40, "high", fs=sr, output="sos"), x).astype(np.float32); t = 0; ev = []
    for m in mido.MidiFile(os.path.join(R, "midi", "midi_%s.mid" % kind)):
        t += m.time
        if m.type == "note_on" and m.velocity: ev.append((t, m.note, m.channel))
    if sr != 48000: x = resample_poly(x, 48000 // 300, sr // 300).astype(np.float32); sr = 48000
    for i, (t, n, ch) in enumerate(ev):
        if any(0 < abs(u - t) < 0.75 for u, *_ in ev[max(0, i - 4):i] + ev[i + 1:i + 5]) or sum(u == t for u, *_ in ev) > 1: continue
        a = int((t - 0.15) * sr); s = x[max(0, a):a + int(1.1 * sr)]
        if len(s) < sr or a < 0: continue
        e = np.sqrt(np.convolve(s ** 2, np.ones(48) / 48, "same")); quiet = np.median(e[:int(0.05 * sr)]); top = e[:int(0.5 * sr)].max(); hit = np.nonzero(e > max(top * 0.08, quiet * 4))[0]      # the pick: 1 ms loudness passes 8 % of the top
        if not len(hit) or quiet > top * 0.05 or not 0.06 * sr < hit[0] < 0.35 * sr: continue
        r = np.abs(s[hit[0]:hit[0] + int(0.03 * sr)]); o = hit[0] + int(np.nonzero(r > 0.35 * r.max())[0][0]); y = s[o - int(0.06 * sr):o + int(0.7 * sr)]; f = 440 * 2 ** ((n - 69) / 12); z = s[o + int(0.012 * sr):o + int(0.012 * sr + 4.1 * sr / f)];      # vibrato and bends move: the true pitch is the one right after the pick, 12 ms on, 3 periods
        lags = np.arange(int(sr / f / 1.09), int(sr / f * 1.09) + 2); ac = np.array([np.dot(z[:-l], z[l:]) / np.sqrt(np.dot(z[:-l], z[:-l]) * np.dot(z[l:], z[l:])) for l in lags]); k = int(ac.argmax())
        if ac[k] < 0.9 or not 0 < k < len(ac) - 1: continue
        d = (ac[k - 1] - ac[k + 1]) / (2 * (ac[k - 1] - 2 * ac[k] + ac[k + 1])); y = y / np.ptp(y[int(0.06 * sr):int(0.11 * sr)]); f = "%s_%03d_n%d.f32" % (kind, i, n); y.astype(np.float32).tofile(os.path.join(OUT, f))
        L.append(dict(file=f, kind=kind, note=n, period=float((lags[k] + d) / sr * 1000), pick=60.0, strings=[ch + 1] if kind == "Vibrato" else [q + 1 for q in range(6) if 0 <= n - OPEN[q] <= 15]))
json.dump(L, open(os.path.join(OUT, "list.json"), "w")); print(len(L), "notes", {k: sum(q["kind"] == k for q in L) for k in ("PalmMute", "Vibrato", "Bendings")}, "note", min(q["note"] for q in L), "to", max(q["note"] for q in L), "- string/note pairs", sum(len(q["strings"]) for q in L))
