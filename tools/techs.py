"""Guitar-TECHS player 1: finds the single notes in a recording.   python tools/techs.py [Bendings Harmonics ...]"""
import sys,os,numpy as np; from scipy.io import wavfile; from scipy.signal import resample_poly
A=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','samples','guitar_techs','P1_techniques','P1_techniques','audio')
def load(t,src='micamp'):
    sr,x=wavfile.read(os.path.join(A,src,f'{src}_{t}.wav')); k={'int16':32768.,'int32':2147483648.}.get(str(x.dtype),1.); x=x.astype(np.float64)/k; return sr,(x if x.ndim==1 else x.mean(1)),x.shape,x.dtype
def env(x,sr,ms=10): n=int(sr*ms/1000); m=len(x)//n; return np.sqrt(np.mean(x[:m*n].reshape(m,n)**2,1)+1e-14),n
def onsets(x,sr,gap=.35):
    e,n=env(x,sr); d=20*np.log10(e); top=np.percentile(d,99); o=[]
    for i in range(3,len(d)-4):
        if d[i+1:i+4].max()-d[i-3:i].mean()>9 and d[i+1:i+4].max()>top-26 and (not o or (i-o[-1])*n/sr>gap): o.append(i)
    return [max(0,int(i*n)) for i in o]
def pitch(s,sr,lo=70,hi=1500):
    s=s-s.mean(); w=s*np.hanning(len(s)); c=np.fft.irfft(abs(np.fft.rfft(w,4*len(s)))**2); h=np.fft.irfft(abs(np.fft.rfft(np.hanning(len(s)),4*len(s)))**2); a,b=int(sr/hi),int(sr/lo); c=c[:b+2]/c[0]/(h[:b+2]/h[0]); g=c[a:b]
    if g.max()<.3: return 0,g.max()
    k=next(i for i in range(1,len(g)-1) if g[i]>.88*g.max() and g[i]>=g[i-1] and g[i]>=g[i+1]) if any(g[i]>.88*g.max() and g[i]>=g[i-1] and g[i]>=g[i+1] for i in range(1,len(g)-1)) else int(np.argmax(g)); i=k+a; p=(c[i-1]-c[i+1])/(2*(c[i-1]-2*c[i]+c[i+1])+1e-12); return sr/(i+p),g.max()
key=lambda f: 69+12*np.log2(f/440) if f else 0
def track(s,sr,win=.05,hop=.025): return np.array([key(pitch(s[i:i+int(win*sr)],sr)[0]) for i in range(0,len(s)-int(win*sr),int(hop*sr))])
def notes(t,src='micamp'):
    sr,x,sh,dt=load(t,src); on=onsets(x,sr); R=[]
    for a,b in zip(on,on[1:]+[len(x)]):
        s=x[a:min(b,a+int(4.2*sr))]; e,n=env(s,sr); db=20*np.log10(e/e.max()); u=np.where(db>-20)[0][-1]*n/sr; m=s[int(.15*sr):int(.45*sr)]
        if len(m)<sr*.2: continue
        f,c=pitch(m,sr); q=abs(np.fft.rfft(m*np.hanning(len(m))))**2; fr=np.fft.rfftfreq(len(m),1/sr); R.append(dict(at=a/sr,key=key(f),c=c,peak=20*np.log10(abs(s).max()+1e-9),ring=u,bright=(q*fr).sum()/q.sum(),len=len(s)/sr))
    return sr,x,R,(sh,dt)
if __name__=='__main__':
    for t in sys.argv[1:] or ['Bendings','Harmonics','PinchHarmonics','PalmMute','Vibrato']:
        sr,x,R,i=notes(t); fl=np.percentile(20*np.log10(env(x,sr)[0]),3); print(f'\n{t}: {sr} Hz {i[0]} {i[1]}, {len(x)/sr:.0f} s, peak {20*np.log10(abs(x).max()):.1f} dB, quietest {fl:.0f} dB, {len(R)} notes')
        if len(R)<75:
            for n,r in enumerate(R): print(f"{n:3} at {r['at']:6.2f} key {r['key']:5.1f} clear {r['c']:.2f} peak {r['peak']:5.1f} rings {r['ring']:.1f} s bright {r['bright']:5.0f}",end='\n' if n%2 else '   |  ')
        else: print(' '.join(f"{n}:{r['key']:.0f}/{r['ring']:.1f}/{r['bright']:.0f}" for n,r in enumerate(R)))
