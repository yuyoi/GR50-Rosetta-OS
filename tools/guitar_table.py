"""Our guitar set in the A chip: the ROM (build_rom/A_*.bin; SET=set1: guitars only, samples/set1. Without SET Roland's wave list stays. set2 and set3 need drum samples that are not in this repo) and the wave table entries for the OS (used by build_rosetta.py).   python tools/guitar_table.py
New waves sit where 'Loop 1' to 'Loop 9' were (158-166). The drum entries keep their pitch but point at a guitar kit, so nothing plays a random slice."""
import os,sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import make_waves as mw
R=mw.R; TB=0x8400; FIRST=158; SET=os.environ.get('SET','none'); S=os.path.join(R,'samples',SET); OUT={'set1':'A_guitar_set1.bin','set2':'A_guitar_drums_set2.bin','set3':'A_guitar_drums_set3.bin'}.get(SET)
ORDER=['VibLead','VibHigh','VibClean','BendUp','Squeal','Chime','Chug','PickHit','MuteCln']            # the nine named waves
if SET=='set1':                                               # guitars only (burned 2026-12-27), drum entries = a kit of guitar noises
    PAGE={'BendUp':(0,32),'VibLead':(32,16),'VibHigh':(48,16),'VibClean':(64,16),'Squeal':(80,16),'Chime':(96,16),'Chug':(112,8),'PickHit':(120,4),'MuteCln':(124,4)}
    LOOPS=[('BendSht',0,16),('ChugLp',112,8),('PickLp',120,4),('MuteLp',124,4),('BendLp',0,16),('HeldLp',16,16),('SquealLp',80,16),('SqlLp2',84,4),('ChimeLp',96,16),('ChimeLp2',100,4),('ChimeLp3',104,4),('ChugLp2',112,4),('ChugLp3',112,2),('PickLp2',120,2),('PickLp3',120,1),('LeadLp2',32,8),('HighLp2',48,8),('ClenLp2',64,8)]
    DR=dict(tail='VibHigh',low='Chug',ring='Chime',tick='PickHit',hit='MuteCln',kick='Chug')
elif SET=='set2':                                             # guitars + Judd Madden's drums (samples not included)
    PAGE={'VibLead':(0,16),'VibHigh':(16,16),'VibClean':(32,16),'BendUp':(48,16),'Squeal':(64,8),'Chime':(72,8),'Chug':(80,8),'Snare':(88,8),'Tom':(96,8),'Crash':(104,8),'Kick':(112,4),'PickHit':(116,4),'MuteCln':(120,4),'Hat':(124,2),'CrashLp':(126,2)}
    LOOPS=[('ChugLp',80,8),('PickLp',116,4),('MuteLp',120,4),('BendLp',48,16),('HeldLp',56,8),('SquealLp',64,8),('SqlLp2',68,4),('ChimeLp',72,8),('ChimeLp2',76,4),('ChugLp2',80,4),('ChugLp3',80,2),('PickLp2',116,2),('PickLp3',116,1),('LeadLp2',0,8),('HighLp2',16,8),('ClenLp2',32,8),('SnareLp',88,8),('TomLp',96,8)]
    DR=dict(tail='CrashLp',low='Tom',ring='Crash',tick='Hat',hit='Snare',kick='Kick')
else:                                                         # set 3: the drums as body + top (make_kit3.py), page 115 is free
    PAGE={'VibLead':(0,16),'VibHigh':(16,16),'VibClean':(32,16),'BendUp':(48,16),'Squeal':(64,8),'Chime':(72,8),'Chug':(80,8),'Snare':(88,4),'SnareTop':(92,4),'Tom':(96,4),'Kick':(100,4),'Crash':(104,8),'TomTop':(112,2),'KickTop':(114,1),'PickHit':(116,4),'MuteCln':(120,4),'Hat':(124,2),'CrashLp':(126,2)}
    LOOPS=[('ChugLp',80,8),('PickLp',116,4),('MuteLp',120,4),('BendLp',48,16),('HeldLp',56,8),('SquealLp',64,8),('SqlLp2',68,4),('ChimeLp',72,8),('ChimeLp2',76,4),('ChugLp2',80,4),('ChugLp3',80,2),('PickLp2',116,2),('LeadLp2',0,8),('HighLp2',16,8),('ClenLp2',32,8),('KickTop',114,1),('SnareTop',92,4),('TomTop',112,2)]
    DR=dict(tail='CrashLp',low='Tom',ring='Crash',tick='Hat',hit='Snare',kick='Kick')
def kit(n):
    n=n.rstrip('* 0123456789')
    if n in('HiHatLp','CrashLp','Ride Lp','ChinaLp','Noise'): return DR['tail']
    if n=='BsDrum': return DR['kick']
    if n in('TomTom','LoTimbl','TimpAtak','Timpani','Conga','MtHCnga'): return DR['low']
    if n in('Crash','Ride','Cup','China','Cowbell','Agogo'): return DR['ring']
    if n in('HiHat','Cabasa','Tambrin','Shot','RimShot','Bongo'): return DR['tick']
    return DR['hit']                                         # snares, claps, high timbale
code=lambda n: n.bit_length()-1
def lines(): return {l[0]:(l[1],float(l[2]),len(l)>3) for l in (open(os.path.join(S,n+'.txt')).read().split(',') for n in PAGE)}
def entries(table):                                          # table = 256 x (i, name, page, len, lo, hi) -> {i: 12 bytes}
    if SET=='none': return {}
    L=lines(); out={}; i=FIRST
    e=lambda name,p,n,loop,w,low=8: name[:8].ljust(8).encode()+bytes((p,(128 if loop else 0)|code(n)<<4|low,w&255,w>>8)); word=lambda k: round(20480+(60-k)*4096/12)
    for n in ORDER: out[i]=e(n,*PAGE[n],L[n][2],word(L[n][1])); i+=1
    for n,p,k in LOOPS:
        if i==180: i=181                                     # 180 lives in the B chip
        src=next(a for a in PAGE if PAGE[a][0]<=p<sum(PAGE[a])); out[i]=e(n,p,k,n!='BendSht' and not n.endswith('Top'),word(L[src][1])); i+=1      # BendSht = the bend in 1.02 s, in case the chip can't do 2.05 s
    assert i==186,i
    for i,n,p,l,lo,hi in table:
        if p<128 and i not in out and not n.startswith('JamLp'): k=kit(n); w=(hi<<8|lo)+(word(L[k][1])-20480 if SET!='set1' else 0); out[i]=e(n.ljust(8),*PAGE[k],bool(l&128),w,l&15)
    return out
def rom():
    if SET=='none': raise SystemExit('choose a set first: SET=set1')
    r=bytearray(bytes(mw.split(mw.log(0)))*262144); used=set()
    for n,(f,_,_) in lines().items():
        p,k=PAGE[n]; x=mw.readwav(os.path.join(R,f)); assert len(x)==k*2048 and p%k==0 and not used&set(range(p,p+k)),n; used|=set(range(p,p+k))
        for j,v in enumerate(x): r[p*4096+2*j:p*4096+2*j+2]=bytes(mw.split(mw.log(v)))
    assert len(used)==(127 if SET=='set3' else 128); return bytes(r)
if __name__=='__main__':
    import hashlib; r=rom(); p=os.path.join(R,'build_rom',OUT); open(p,'wb').write(r); print('A chip:',len(r),'bytes, md5',hashlib.md5(r).hexdigest()[:8])
