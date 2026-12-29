"""Makes the guitar waves for the A chip in code (no recordings): string model -> fuzz -> speaker.   python tools/make_guitar.py
Writes samples/*.wav (32 kHz). Loops are exact: every partial makes a whole number of turns in the loop, the fuzz runs 8x oversampled."""
import os,wave,numpy as np
P=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','samples'); SR=32000; OS=8; HR=SR*OS; rng=np.random.default_rng(50)
def bq(f,kind,f0,q=0.7,db=0):          # biquad response at frequencies f
    w=2*np.pi*f0/HR; c,al=np.cos(w),np.sin(w)/(2*q); A=10**(db/40)
    b,a={'hp':([(1+c)/2,-(1+c),(1+c)/2],[1+al,-2*c,1-al]),'lp':([(1-c)/2,1-c,(1-c)/2],[1+al,-2*c,1-al]),'pk':([1+al*A,-2*c,1-al*A],[1+al/A,-2*c,1-al/A])}[kind]
    z=np.exp(-2j*np.pi*f/HR); return (b[0]+b[1]*z+b[2]*z*z)/(a[0]+a[1]*z+a[2]*z*z)
def filt(x,*st,pad=False):             # periodic signal: exact steady state. pad=True: a one-shot
    n=len(x); m=2*n if pad else n; X=np.fft.rfft(x,m); f=np.fft.rfftfreq(m,1/HR)
    for s in st: X=X*bq(f,*s)
    return np.fft.irfft(X,m)[:n]
def down(x):                           # to 32 kHz, brick wall at 15 kHz
    X=np.fft.rfft(x); n=len(x)//OS; Y=X[:n//2+1].copy(); Y[int(15000*n/SR):]=0; return np.fft.irfft(Y,n)/OS
def fuzz(x,g,asym=0.25,tight=110,pad=False,mid=9):
    x=filt(x,('hp',tight,.7),('pk',750,.7,mid),('lp',6500,.7),pad=pad); x=x/np.sqrt(np.mean(x[:len(x)//4]**2) if pad else np.mean(x**2))
    y=np.tanh(g*x+asym)-np.tanh(asym); y=filt(y,('hp',60,.7),('pk',1300,.8,3),pad=pad); y=np.tanh(1.6*y)
    return filt(y,('hp',85,.8),('pk',125,1,3),('pk',900,.8,3),('pk',2500,1.1,5),('lp',4800,.9),('lp',6200,.7),pad=pad)
def string(N,cyc,bright=1.0,pick=.13,inh=5e-5,spread=1,amp=1.0,damp=4200):
    M=N*OS; S=np.zeros(M//2+1,complex); f1=cyc*SR/N; n=1
    while n*f1<9000:
        k=n*cyc*np.sqrt(1+inh*n*n); a=amp*abs(np.sin(np.pi*n*pick))/n**bright*np.exp(-(n*f1/damp)**2)
        S[int(round(k))]+=a*np.exp(2j*np.pi*rng.random()); S[int(round(k))+(spread if n>1 else 0)]+=.45*a*np.exp(2j*np.pi*rng.random()); n+=1
    return np.fft.irfft(S,M)*M
def pluck(N,f1,d0,dn,pick,amp=1.0,bright=.9,noise=.5,inh=5e-5):
    t=np.arange(N*OS)/HR; x=np.zeros(N*OS); n=1
    while n*f1<9000:
        x+=amp*abs(np.sin(np.pi*n*pick))/n**bright*np.exp(-t*(d0+dn*n))*np.sin(2*np.pi*n*f1*np.sqrt(1+inh*n*n)*t+.3*n); n+=1
    b=rng.standard_normal(len(t))*np.exp(-t/.0025)*np.minimum(1,t/.0002); return x+noise*filt(b,('hp',1200,.7),('lp',5000,.7),pad=True)*4
def fade(x,ms_in,ms_out):
    x=x.copy(); a=int(HR*ms_in/1000); b=int(HR*ms_out/1000); x[:a]*=np.linspace(0,1,a); x[-b:]*=.5+.5*np.cos(np.linspace(0,np.pi,b)); return x
root=lambda hz:69+12*np.log2(hz/440)
out=[]
def put(name,x,hz,loop):
    x=down(x); x-=x.mean() if loop else 0; x=x/np.max(np.abs(x))*.98
    with wave.open(os.path.join(P,name+'.wav'),'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x*32767).round().astype('<i2').tobytes())
    X=np.abs(np.fft.rfft(x))**2; f=np.fft.rfftfreq(len(x),1/SR); seam=abs(x[0]-x[-1])/np.max(np.abs(np.diff(x))) if loop else abs(x[-1])
    print(f'{name:8} {len(x)/SR:.2f} s root {root(hz):.2f} centre {np.sum(f*X)/np.sum(X):5.0f} Hz crest {1/np.sqrt(np.mean(x**2)):.1f} seam {seam:.2f}'); out.append(f'{name},samples/{name}.wav,{root(hz):.4f}'+(',loop' if loop else ''))
hz=lambda c,N:c*SR/N
if __name__=='__main__':
    os.makedirs(P,exist_ok=True); L=32768; H=8192; Q=16384
    put('FuzzLow',fuzz(string(L,113),7),hz(113,L),1)
    put('FuzzHigh',fuzz(string(L,451,bright=.8,damp=6000),6,mid=6),hz(451,L),1)
    M=2*L*OS; u=.5-.5*np.cos(2*np.pi*np.arange(M)/M); t=np.arange(M)/M; s=string(2*L,225,damp=3500); s/=np.std(s)     # A2, the howl swells on the 3rd and 4th harmonic
    howl=np.sin(2*np.pi*675*t+.5*np.sin(2*np.pi*11*t))+.7*np.sin(2*np.pi*900*t+1); put('Feedback',fuzz(s*(1.1-.85*u)+howl*(.1+1.3*u),5),hz(225,2*L),1)
    put('PowerChd',fuzz(string(L,112)+string(L,168,amp=.9,pick=.15)+string(L,224,amp=.7,pick=.17),6,tight=90),hz(112,L),1)
    M=L*OS; t=np.arange(M)/M; vib=.9*np.sin(2*np.pi*6*t); sq=sum(a*np.sin(2*np.pi*225*k*t+k*vib/4+k) for k,a in((1,.25),(2,.15),(5,1),(6,.5),(10,.5),(11,.25),(15,.25))); put('Squeal',fuzz(sq,3.5,mid=3),hz(225,L),1)
    for nm,f1 in(('Chug1',110.),('Chug2',220.)):
        x=pluck(Q,f1,9,2.6,.09,noise=.7); T=np.arange(Q*OS)/HR; x+=.8*np.sin(2*np.pi*82*T)*np.exp(-T*28); y=fuzz(x,5,tight=130,pad=True); put(nm,fade(y*np.exp(-T*3.5),.3,70),f1,0)
    put('PickHit',fade(fuzz(pluck(H,220.,2,.5,.07,noise=1.4),5,pad=True),.3,110),220.,0)
    x=pluck(H,150.,45,10,.21,noise=1.6,inh=2e-3)+.6*pluck(H,233.,50,12,.17,noise=0,inh=2e-3); put('DeadNote',fade(fuzz(x,3.5,tight=160,pad=True),.3,60),220.,0)
    for nm,c in(('HexBuzz1',28),('HexBuzz2',113)):       # GR-300 idea: hard fuzz per string, saw with a pulse on top, 2 voices a hair apart
        M=H*OS; S=np.zeros(M//2+1,complex); n=1
        while n*c*SR/H<13000: S[n*c]+=1/n*(1-.55*np.exp(2j*np.pi*n*.31)); S[n*c+(1 if n>5 else 0)]+=.35/n; n+=1
        put(nm,filt(np.tanh(1.5*np.fft.irfft(S*-1j,M)*M/2),('pk',1800,.8,4),('lp',9000,.7)),hz(c,H),1)
    open(os.path.join(P,'build_list.txt'),'w').write('\n'.join(out)+'\n')
