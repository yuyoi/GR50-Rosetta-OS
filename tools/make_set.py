"""Our guitar set for the A chip from Guitar-TECHS player 1 (CC BY 4.0): cut, drive, loop, 32 kHz.   python tools/make_set.py [NAME ...]
Writes samples/set1/NAME.wav + NAME.txt (line for make_waves.py build)."""
import sys,os,struct,wave; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import numpy as np; from techs import A,env,onsets,pitch,key,track; from scipy.signal import resample_poly; from fractions import Fraction
import make_guitar as G
OUT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','samples',os.environ.get('SET','set1')); SR=32000; HR=G.HR
#  name: (recording, source, which note, kind, pages, drive, mid boost, seconds of vibrato turns)
SET={'VibLead':('Vibrato','directinput',52,'loop',16,6,9,4),'VibHigh':('Vibrato','directinput',102,'loop',16,5,6,4),'VibClean':('Vibrato','micamp',29,'loop',16,0,0,4),
 'BendUp':('Bendings','directinput',88,'shot',32,6,9,0),'Squeal':('PinchHarmonics','directinput',53,'shot',16,7,8,0),'Chime':('Harmonics','micamp',13,'shot',16,0,0,0),
 'Chug':('PalmMute','directinput',7,'shot',8,6,7,0),'PickHit':('Vibrato','directinput',52,'shot',4,6,9,0),'MuteCln':('PalmMute','micamp',88,'shot',4,0,0,0)}
BITE={'VibLead':(190,10),'BendUp':(200,8),'PickHit':(180,8),'Squeal':(150,2),'Chug':(75,7),'VibHigh':(200,5)}      # low cut Hz, bite dB after the drive
# set 2 shares the chip with drums: shorter slots, stored at a lower rate (the speaker filter ends at 6 kHz anyway) -> (pages, rate)
TWO={'BendUp':(16,22000),'Squeal':(8,22000),'Chime':(8,20000),'Chug':(8,24000)} if os.environ.get('SET')=='set2' else {}
def seg(t,src,a,b):                       # only the seconds a..b of a big WAV, mono
    with open(os.path.join(A,src,f'{src}_{t}.wav'),'rb') as f:
        f.read(12); fmt=None
        while 1:
            i,n=struct.unpack('<4sI',f.read(8))
            if i==b'fmt ': fmt=f.read(n); tag,ch,sr,_,ba,bits=struct.unpack('<HHIIHH',fmt[:16]); tag=struct.unpack('<H',fmt[24:26])[0] if tag==0xFFFE else tag
            elif i==b'data': break
            else: f.seek(n+(n&1),1)
        N=n//ba; a=max(0,int(a*sr)); b=min(N,int(b*sr)) if b else N; f.seek(a*ba,1); r=f.read((b-a)*ba)
    if tag==3: x=np.frombuffer(r,'<f4').astype(float)
    elif bits==16: x=np.frombuffer(r,'<i2')/32768
    elif bits==24: u=np.frombuffer(r,np.uint8).reshape(-1,3).astype(np.int32); x=((u[:,0]<<8|u[:,1]<<16|u[:,2]<<24)>>8)/8388608
    else: x=np.frombuffer(r,'<i4')/2147483648
    return sr,x.reshape(-1,ch).mean(1)
def when(t,src,n):                        # start of note n (numbers from techs.py)
    s0='directinput' if t=='PinchHarmonics' else 'micamp'; sr,x=seg(t,s0,0,0); on=onsets(x,sr); L=[a/sr for a,b in zip(on,on[1:]+[len(x)]) if min(b,a+int(4.2*sr))-a-int(.15*sr)>=sr*.2]; at=L[n]
    sr,y=seg(t,src,at-.3,at+.3); e,m=env(y,sr,3); d=20*np.log10(e); g=[d[i+1:i+6].max()-d[max(0,i-12):i+1].mean() for i in range(12,len(d)-6)]; return max(0,at-.3)+(int(np.argmax(g))+12)*m/sr
def rs(x,a,b): f=Fraction(b,a).limit_denominator(4000); return resample_poly(x,f.numerator,f.denominator)
def make(name):
    t,src,n,kind,pages,g,mid,turns=SET[name]; pages,rate=TWO.get(name,(pages,SR)); at=when(t,src,n); N=pages*2048; sr,x=seg(t,src,at-.02,at+3.2)
    x=x-x.mean(); f0,_=pitch(x[int(.15*sr):int(.27*sr)],sr); h=rs(x,sr,HR)
    if kind=='loop':                      # even level first, so the loop has no step in loudness
        w=int(.06*HR); e=np.sqrt(np.convolve(h**2,np.ones(w)/w,'same'))+1e-5; h=h/e**.92
    if g: h=G.filt(G.fuzz(h,g,pad=True,mid=mid),('hp',BITE.get(name,(150,6))[0],.7),('pk',2300,.6,BITE.get(name,(150,6))[1]),pad=True)
    else: h=G.filt(h,('hp',70,.7),('pk',2600,.8,5),('lp',9000,.7),pad=True)
    y=rs(h,HR,SR)
    if kind=='loop':
        k=track(y[int(.3*SR):int(2.6*SR)],SR,.04,.01); k=np.where(abs(k-np.median(k))<2,k,np.median(k)); k-=np.polyval(np.polyfit(np.arange(len(k)),k,1),np.arange(len(k))); F=abs(np.fft.rfft(k*np.hanning(len(k)),4096)); fr=np.fft.rfftfreq(4096,.01); u=(fr>2.5)&(fr<8); vf=fr[np.argmax(F*u)]
        fd=int(.12*SR); best=(-1,)
        for a in range(int(.42*SR),int(.72*SR),160):
            Z=y[a-fd:a]; lo,hi=int(turns/vf*SR*.93),int(turns/vf*SR*1.07); Y=y[a+lo-fd:a+hi]
            if len(Y)<hi-lo+fd: continue
            c=np.correlate(Y,Z,'valid') if 0 else np.fft.irfft(np.fft.rfft(Y,65536)*np.conj(np.fft.rfft(Z,65536)))[:hi-lo]; E=np.cumsum(np.r_[0,Y**2]); c=c/np.sqrt((E[fd:fd+hi-lo]-E[:hi-lo])*np.sum(Z**2)+1e-12); j=int(np.argmax(c))
            if c[j]>best[0]: best=(c[j],a,lo+j)
        c,a,L=best; z=y[a:a+L].copy(); w=np.linspace(0,1,fd); z[-fd:]=(1-w)*z[-fd:]+w*y[a-fd:a]
        X=np.fft.rfft(z); Q=np.zeros(N//2+1,complex); m=min(len(X),int(len(Q)*.94)); Q[:m]=X[:m]; z=np.fft.irfft(Q,N)*N/L; z-=z.mean(); info='%.1f turns a second, ends match %.2f, %.2f s stretched to %.2f'%(vf,c,L/SR,N/SR)
        kk=track(np.tile(z,2),SR,.05,.02); root=float(np.median(kk)); info+=', swing %.0f cents'%((np.percentile(kk,97)-np.percentile(kk,3))*100)
    else:
        z=y[int(.012*SR):]; z=rs(z[:int(N*SR/rate)+400],SR,rate)[:N].copy() if rate!=SR else z[:N].copy(); z=np.r_[z,np.zeros(N-len(z))]; z[:32]*=np.linspace(0,1,32); d=int(N*(.3 if pages>4 else .5)); z[-d:]*=.5+.5*np.cos(np.linspace(0,np.pi,d)); root=float(key(f0))+12*np.log2(SR/rate); info='one shot, %.2f s at %d Hz'%(N/rate,rate)
        if name=='BendUp': kk=track(z[:int(1.5*SR)],SR,.05,.1); info+=', bend '+' '.join('%+.1f'%(v-root) for v in kk)
    z=z/abs(z).max()*.98; os.makedirs(OUT,exist_ok=True)
    with wave.open(os.path.join(OUT,name+'.wav'),'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((z*32767).round().astype('<i2').tobytes())
    open(os.path.join(OUT,name+'.txt'),'w').write(f'{name},samples/{os.path.basename(OUT)}/{name}.wav,{root:.4f}'+(',loop' if kind=='loop' else ''))
    X=abs(np.fft.rfft(z))**2; fr=np.fft.rfftfreq(N,1/SR); print(f'{name:8} {pages:2} pages, root {root:.2f}, centre {(X*fr).sum()/X.sum():.0f} Hz, crest {1/np.sqrt(np.mean(z**2)):.1f}, seam {abs(z[0]-z[-1])/abs(np.diff(z)).max():.2f} | {info}')
if __name__=='__main__':
    for n in sys.argv[1:] or SET: make(n)
