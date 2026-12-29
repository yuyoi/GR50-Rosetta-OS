"""JSW's idea: the firmware measures the strings, no breakout box.   python tools/string_meter.py [seconds]        needs OS 0.8 in the unit
Asks the GR-50 (through the ESP) for its own level of all six strings, also of strings that play no note. Pick one string at a time: the table says how much every other string heard of it.
Changes nothing on the GR-50. Everything that came in is kept in sounds/string_meter/<time>.json"""
import json, os, sys, time, urllib.request; H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); import gr50_net as g, meter_lib as ML
def listen(secs, tell=print):
    g.post(b"\xfd\xf9", 0); n = int(g.get("/rx").decode().split("\n")[0]); t0 = asked = time.time(); raw = b""; lost = 0; told = False
    while time.time() - t0 < secs:
        if time.time() - asked > 1.2:
            asked = time.time()
            try: g.post(b"\xf9", 0)
            except Exception: pass                                   # the ESP was still sending: ask again in a moment
        end, h = g.get("/rx?from=%d" % n).decode().split("\n")[:2]; end = int(end); lost += max(0, end - n - len(h) // 2); raw += bytes.fromhex(h); n = end; time.sleep(.15)
        if not told and time.time() - t0 > 3 and not ML.decode(raw): told = True; tell("nothing comes back. Is OS 0.8 in the unit?")
    return raw, lost
def picks(M, start=60, quiet=25, gap=20):
    """cuts the messages into picks: one starts when a string jumps to at least `start`, and ends after `gap` messages without a string over `quiet`"""
    F = ML.fresh(M); out = []; on = None; low = 0
    for i, r in enumerate(F):
        top = max([v for v in r if v is not None], default=0)
        if on is None:
            if top >= start: on, low = i, 0
        else:
            low = low + 1 if top < quiet else 0
            if low >= gap: out.append((on, i)); on = None
    if on is not None: out.append((on, len(F)))
    return [ML.bleed(M[max(0, a - 1):b + 1]) for a, b in out]
def table(P):
    print("picked   level   what the other strings heard (dB under the picked one)\n string  0-1023 " + "".join("%8d" % k for k in range(1, 7)))
    for s, pk, d in P: print("   %d     %5d  " % (s, pk[s - 1]) + "".join("  picked" if k + 1 == s else "       -" if d[k] is None else "%8.0f" % d[k] for k in range(6)))
    for name, far in (("next to it", 1), ("two away", 2)):
        v = [d[k] for s, _, d in P for k in range(6) if abs(k + 1 - s) == far and d[k] is not None]
        if v: print("%-11s worst %.0f dB, middle %.0f dB   (ghost notes start around -12 dB in the emulator)" % (name, max(v), sorted(v)[len(v) // 2]))
if __name__ == "__main__":
    raw, lost = listen(float(sys.argv[1]) if len(sys.argv) > 1 else 40); M = ML.decode(raw); o = os.path.join(H, "..", "sounds", "string_meter"); os.makedirs(o, exist_ok=True)
    json.dump(dict(raw=raw.hex(), lost=lost), open(os.path.join(o, time.strftime("%Y-%m-%d_%H%M%S") + ".json"), "w")); print("%d readings, %d bytes missed" % (len(M), lost)); table(picks(M))
