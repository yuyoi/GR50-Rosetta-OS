"""IC17 v2 in the emulator against her own recordings.   python tools/check_fx.py   Levels are given as the sound card would show them (wet full scale = +5.2 dB, clean = +12 dB, both from check_wet)."""
import sys,os,numpy as np,pickle; sys.dont_write_bytecode=True
from concurrent.futures import ProcessPoolExecutor; from scipy.signal import resample_poly
H=os.path.dirname(os.path.abspath(__file__)); R=os.path.join(H,'..'); sys.path.insert(0,os.environ.get('PROE_RE', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'Rosetta-E-Style-studio-and-Pro-E-mods', 're'))); import boss_reverb as BR
WET,DRY=10**(5.2/20),10**(12/20); N=lambda f:open(os.path.join(R,'build_rom',f),'rb').read()[:32768]
def run(a):
    f,mode,time,level,x=a; c=BR.Chip(N(f)); c.set_params(mode,time,level); q=np.clip(np.round(x/DRY*32768),-32768,32767).astype(int); o=np.array([c.frame(int(l),int(r))[::-1] for r,l in q],float); return o/32768*WET          # her jacks are swapped against the emulator's names
def lev(z,ms=50,fs=32000): n=fs*ms//1000; return ' '.join('%.0f'%(20*np.log10(abs(z[i:i+n]).max()+1e-6)) for i in range(0,len(z)-n+1,n))
def bands(z,fs=32000): Z=abs(np.fft.rfft(z*np.hanning(len(z))))**2; f=np.fft.rfftfreq(len(z),1/fs); t=Z.sum(); return ' '.join('%s %.0f'%(n,10*np.log10(Z[(f>=a)&(f<b)].sum()/t+1e-9)) for n,a,b in(('<1k',0,1000),('1-3k',1000,3000),('3-6k',3000,6000),('6k+',6000,16000)))
if __name__=='__main__':
    OLD,NEW='IC17_PROE_fx_v8.2c_for_W27C512.bin','IC17_GR50_fx_v2_for_W27C512.bin'; x=np.load(os.path.join(R,'sounds','check_wet.npz'))['x']; X=resample_poly(x,320,441,axis=0)
    w=np.array([abs(X[i:i+320]).max() for i in range(0,len(X)-320,320)]); on=[i for i in range(1,len(w)) if w[i]>.2 and w[max(0,i-60):i].max()<.2]; print('clean hits found at',[round(i/100,2) for i in on])
    hit=X[on[0]*320-640:on[0]*320+320*90].copy(); hit-=hit[:300].mean(0)
    ch=np.zeros((25600,2))                                     # six strings = the same hit at six pitches (a low E chord), 4 ms apart, and it rings longer than the real mute hit
    for j,k in enumerate((-17,-10,-5,-1,2,7)):
        r=2**(k/12); t=np.arange(25600)*r; t=np.where(t<1500,t,1500+(t-1500)%4000); ch[j*128:]+=np.c_[np.interp(t,np.arange(len(hit)),hit[:,0]),np.interp(t,np.arange(len(hit)),hit[:,1])][:25600-j*128]
    print('clean six string chord: %.1f dB'%(20*np.log10(abs(ch).max())))
    imp=np.zeros((24000,2)); imp[100]=(.35,.10); imp[12000]=(.02,.3)           # one click left-heavy, one right-heavy: does the clean stay on its side?
    jobs={('hit','HALL t5 l5','new'):(NEW,1,5,5,hit),('hit','HALL t4 l3','new'):(NEW,1,4,3,hit),('hit','HALL t5 l0','new'):(NEW,1,5,0,hit),('chord','HALL t7 l7','new'):(NEW,1,7,7,ch),
          ('imp','HALL t5 l5','old'):(OLD,1,5,5,imp),('imp','HALL t5 l5','new'):(NEW,1,5,5,imp),('imp','DELAY t5 l4','new'):(NEW,2,5,4,imp),('imp','DELAY t0 l0','new'):(NEW,2,0,0,imp)}
    with ProcessPoolExecutor(6) as ex: out=dict(zip(jobs,ex.map(run,jobs.values())))
    print('clean hit left :',lev(hit[:,0])); print('clean hit right:',lev(hit[:,1]))
    for k,o in out.items(): print('%-5s %-32s %s  left %s | right %s | loud avg %.0f | %s | clamp %.1f%%'%(*k,lev(o[:9600,0]) if k[0]=='chord' else lev(o[:,0]),lev(o[:9600,1]) if k[0]=='chord' else lev(o[:,1]),20*np.log10(np.sqrt((o[1600:8000]**2).mean())+1e-9),bands(o[1600:9600,0]),100*(abs(o)>WET*.999).mean()))
    a,b=out[('imp','HALL t5 l5','old')],out[('imp','HALL t5 l5','new')]; q=WET/DRY*1.25; tail=lambda z:z[400:11000]
    for i in(100,12000):
        dl=out[('imp','DELAY t5 l4','new')]; print('delay: click in L %.2f R %.2f | out L %.3f R %.3f (x2 would be %.3f %.3f)'%(*imp[i],*[abs(dl[i-2:i+4,c]).max() for c in(0,1)],imp[i][0]*WET/DRY*2,imp[i][1]*WET/DRY*2)); print('click in L %.2f R %.2f | new hall out L %.3f R %.3f (clean x1.25 would be %.3f %.3f)'%(*imp[i],*[b[i-2:i+4,c][np.argmax(abs(b[i-2:i+4,c]))]*1 for c in(0,1)],imp[i][0]*q,imp[i][1]*q))
    print('hall tail new / old: L %.3f R %.3f (wanted 1/1.5 = 0.667), same shape: %.4f'%(*[np.dot(tail(a)[:,c],tail(b)[:,c])/np.dot(tail(a)[:,c],tail(a)[:,c]) for c in(0,1)],np.corrcoef(tail(a)[:,0],tail(b)[:,0])[0,1]))
    pickle.dump(out,open(os.path.join(R,'sounds','check_fx.pkl'),'wb'))
