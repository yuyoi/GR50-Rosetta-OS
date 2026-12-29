"""Makes patches/gr50_rosetta.syx from Roland's factory bank (patches/factory_original.syx).   python -I tools/make_bank.py
The sounds stay the same; only the effect of each patch changes, because Reverb Type 1-8 means something else with our IC17 (PRO-E effects):
stock 1-5 (rooms, halls, plate) -> 2 Hall; stock 6-8 (delays) -> 3 Delay; the names below get an effect of their own. Control Channel = 1, so patches can be picked over MIDI."""
import os
P=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','patches'); FILTER,HALL,DELAY,DRIVE,FLANGER,JUNOREV,CHORUS=range(7)
OWN={**{n:(DRIVE,7) for n in ("Metal Feedbacker","Heavy Metal","Rockin 5th's","Massive !","Whiplash")},**{n:(DRIVE,5) for n in ("RockinHarmonics","Power Lead","V-sw Metalizer")},
     **{n:(CHORUS,5) for n in ("Soft Rhodes","Dyno Rhodes","Slow Strings","Obese Strings")},**{n:(JUNOREV,5) for n in ("D-50 Pad","D-50 Vox","Holy Mass","Requiem")},
     **{n:(FLANGER,5) for n in ("Poly Synth","Future Pad")},**{n:(FILTER,5) for n in ("Rubber Lead","Blip Riff")}}
def fix(m,d): d=bytes(d); s=m[5:8]+d; return m[:8]+d+bytes([(128-sum(s)%128)%128,0xF7])
out=[]; used=set(); on=0
for x in open(os.path.join(P,'factory_original.syx'),'rb').read().split(b'\xf0')[1:]:
    m=b'\xf0'+x; assert m[-1]==0xF7 and m[1:5]==b'\x41\x10\x16\x12'; d=bytearray(m[8:-2])
    if m[5]==0x51:
        assert len(d)==188; n=d[:16].decode().strip(); t=d[16]
        if n in OWN: d[16],d[18]=OWN[n]; used.add(n)
        else: d[16]=HALL if t<5 else DELAY
        m=fix(m,d)
    if m[5:8]==b'\x52\x00\x00': d[1]=0; m=fix(m,d)
    out.append(m)
assert used==set(OWN),set(OWN)-used
open(os.path.join(P,'gr50_rosetta.syx'),'wb').write(b''.join(out)); print(len(out),'messages,',sum(map(len,out)),'bytes')
