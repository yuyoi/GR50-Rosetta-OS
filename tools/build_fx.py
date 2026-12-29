"""GR-50 effects chip IC17, version 2: made for the full wet mod (R64 + R60 cut).   python -I tools/build_fx.py [build | check]
Starts from the PRO-E chip v8.2c (IC13_fx_W27C512.bin from gen_fx.py in the PRO-E repo, copied to build_rom/IC17_PROE_fx_v8.2c_for_W27C512.bin). Changed programs only:
  type 4 DRIVE, level 5-7: same dirt, output >> 3 instead of >> 6 = +18 dB (8 times).   level 4 (was 'almost nothing') = most dirt through a speaker-like filter after the clip, time 0-3 a bit less gain, 4-7 most.
  type 3 DELAY: the clean sound is mixed back in, left and right apart (x2, echo x1.25 as before), so the note comes first again. Time 0 + level 0 = clean + 40 ms echo off = clean.
  type 2 HALL (Roland's program, 39 of the 64 factory patches use it): clean x1.25 added in the last two steps before each output. The hall level now has 3 steps instead of 7: level 0 = clean only, 1-4 = hall x0.5, 5-7 = hall x1 (about what the old mix gave at level 4 and 7).
Everything else is byte for byte the same."""
import sys,os,hashlib; H=os.path.dirname(os.path.abspath(__file__)); R=os.path.join(H,'..'); PE=os.environ.get('PROE_RE', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'Rosetta-E-Style-studio-and-Pro-E-mods', 're')); sys.path.insert(0,PE); sys.dont_write_bytecode=True
import gen_fx as G; from gen_fx import Prog,ALL,gain
OLD=os.path.join(R,'build_rom','IC17_PROE_fx_v8.2c_for_W27C512.bin'); NEW=os.path.join(R,'build_rom','IC17_GR50_fx_v2_for_W27C512.bin'); OUT=3
SPK_IN,SPK_KEEP={1:ALL,3:ALL},{2:ALL,3:ALL}                 # one pole: z = 3/8 z + 5/8 x (about 5.5 kHz), three in a row
def drive(g,spk=False,o=OUT):
    p=Prog(); i=G.tone_pole(p,0x3FFF,0)+1
    for _ in range(g): p.wracc(i,3,load=True); p.mac(i,{0:ALL}); i+=1
    if spk:                                                   # same construct as gen_fx.pole_chain (proven on the PRO-E's chorus)
        scr=6
        for n in range(3):
            zw=0x100*(n+1); p.wracc(i,scr,load=True); p.mac(i,SPK_IN,clear=True); st,hh=p.half(i,3); j=st if hh==0 else st+1
            p.read(j,zw-1); p.mac(j,SPK_KEEP); st,hh=p.half(j,3); i,scr=st+1,zw
        p.wracc(i,scr); res=scr; i+=1; p.read(i,res)
    else: res=6; p.wracc(i,res,load=True)
    last=p.mac(i,gain(ALL,'R',o),clear=True); assert last<40,last; p.wrin(40,5); p.read(48,res); assert p.mac(48,gain(ALL,'L',o),clear=True)<55; return p.bytes()
def delay(k):
    p=Prog(); D=G.delay_frames(k); A,B=0x0A,0x0C
    p.wrin(0,1,load=True); p.mac(0,{0:ALL},clear=True); p.read(1,1); p.mac(1,{0:ALL}); p.wracc(2,A,load=True); p.mac(2,{0:ALL}); p.wracc(3,B)          # B = R x2 (the chip halves its inputs, so x4 here)
    p.wrin(32,2,load=True); p.mac(32,{0:ALL},clear=True); p.read(33,1); p.mac(33,{0:ALL}); fb={}
    for s in range(1,4):
        for e in G.FB[s]: fb[e]=fb.get(e,0)|(1<<s)
    p.read(34,0x4000-D); p.mac(34,fb); p.read(37,0x4000-D-1); p.mac(37,fb); p.wracc(40,0)
    on=ALL if k else 0xE; p.read(41,0x4000-D-224); p.mac(41,gain(on,'R'),clear=True); p.read(43,B); p.mac(43,{0:ALL})
    p.read(47,0x4000-D); p.mac(47,gain(on,'L'),clear=True)
    for s in range(49,53): p.read(s,2); p.mac(s,{0:ALL})
    return p.bytes()
def hall(old):
    """R out: sum written + loaded at 44, e0 there, e1 at 45; the clean R input lies at offset 4 (written at step 20). L out: the same at 53 / 54, but no raw L is kept anywhere (step 59 writes a mono mix over it), so steps 54 + 55 write the input to offset 6 and load it. Offset 6 is free: nothing reads 5 or 6, or 4 before step 20."""
    b=bytearray(old)
    for k in range(16):
        rd=[(i,b[k*256+4*i]|(b[k*256+4*i+2]&63)<<8) for i in range(64) if b[k*256+4*i+1]&6==2]; assert not [x for x in rd if x[1] in(5,6) or x[1]==4 and x[0]<=20],rd
        lev=k>>1; e0,e1=(0,0) if lev==0 else (0,ALL) if lev<5 else (ALL,0)
        for w,src in((44,4),(53,6)):
            o=k*256+w*4; st=[bytes(b[o+4*j:o+4*j+4]) for j in range(3)]; assert not st[0][1]&6 and not st[0][3]&0x10 and all(q[1]&6==6 and not q[1]&8 and q[1]&0x10 and q[3]&0x10 and not q[3]&8 for q in st[1:]),(k,w)
            p=Prog()
            for j,h0 in((1,e1),(2,ALL)): (p.read if w==44 else lambda i,o:p.wrin(i,o,load=True))(j,src); p.s[j].h[0][1]=h0; p.s[j].h[1][1]=ALL
            b[o:o+12]=G._set_masks(st[0],G._masks(st[0])[0],e0)+p.s[1].bytes()+p.s[2].bytes()
    return bytes(b)
def build():
    b=open(OLD,'rb').read(); assert hashlib.md5(b[:32768]).hexdigest()=='ddef6264a763a02630c0a7882b7f99cf' or b[:32768]==b[32768:]; r=bytearray(b[:32768])
    assert r[0x3800:0x4000]==b''.join(G.drive_program(8+j,G.DRIVE_PICK[j]) for j in range(8)) and r[0x2000:0x3000]==b''.join(G.delay_program(k) for k in range(16)),'the old chip is not what the source says'
    r[0x3800:0x4000]=drive(7,True)+drive(9,True)+b''.join(drive(g) for g in range(4,10)); r[0x2000:0x3000]=b''.join(delay(k) for k in range(16)); r[0x1000:0x2000]=hall(r[0x1000:0x2000]); return bytes(r)
if __name__=='__main__':
    r=build(); open(NEW,'wb').write(r*2); print(os.path.basename(NEW),hashlib.md5(r*2).hexdigest(),'changed bytes',sum(a!=b for a,b in zip(r,open(OLD,'rb').read())))
