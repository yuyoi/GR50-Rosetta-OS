"""Our own guitar waves in the A chip (IC25, the old drums). B (IC24) stays Roland's original.
WAV files -> build_rom/IC25_guitar_waves.bin (512 KB for a W27E040) + the entries for the OS wave table.
  python -I tools/make_waves.py test                    checks the coder against Roland's own data
  python -I tools/make_waves.py list                    the wave list entries that live in the A chip
  python -I tools/make_waves.py build NAME,file.wav,ROOTKEY[,loop] ...
One page = 2048 samples (4 KB). A wave is 1, 2, 4 .. 128 pages, starting on a multiple of its own size. 128 pages = 8.19 s at 32 kHz.
ROOTKEY = MIDI note that was played (60 = C4). Pitch word: 20480 = plays at 32 kHz on key 60, 4096 per octave (from Munt, checked in 'test' only for range)."""
import sys,os,wave,array,math
R=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..'); D=os.path.join(R,'dumps'); T=0x8400
ORD=[0,9,1,2,3,4,5,6,7,10,11,12,13,14,15,8]
def split(v):                    # 16-bit log word -> the two bytes as they lie in the chip
    s=c=0
    for u,o in enumerate(ORD):
        if v>>(15-u)&1:
            if o<8: s|=1<<(7-o)
            else: c|=1<<(15-o)
    return s,c
def join(s,c):
    v=0
    for u,o in enumerate(ORD): v|=((s>>(7-o) if o<8 else c>>(15-o))&1)<<(15-u)
    return v
def lin(v): m=2.0**(-(32787-(v&32767))*2/4096); return -m if v&32768 else m
def log(x):
    a=abs(x); v=0 if a<=0 else round(32787+2048*math.log2(a)); return min(32767,max(0,v))|(32768 if x<0 else 0)
def table():
    m=open(os.path.join(R,'build_rom','gr50_rosetta_merged.bin'),'rb').read(); return [(i,m[T+12*i:T+12*i+8].decode('latin1').strip(),*m[T+12*i+8:T+12*i+12]) for i in range(256)]
def size(l): return 1<<((l>>4)&7)
def readwav(p):
    with wave.open(p,'rb') as w:
        ch,sw,sr=w.getnchannels(),w.getsampwidth(),w.getframerate(); b=w.readframes(w.getnframes())
    if sw==2: a=array.array('h',b); k=32768
    elif sw==3: a=[int.from_bytes(b[i:i+3],'little',signed=True) for i in range(0,len(b),3)]; k=1<<23
    else: raise SystemExit(p+': use a 16 or 24 bit WAV')
    x=[sum(a[i:i+ch])/ch/k for i in range(0,len(a),ch)]
    if sr!=32000:                # windowed sinc, low-pass at the lower of the two rates
        r=32000/sr; f=min(1,r); N=24; o=[]
        for n in range(int(len(x)*r)):
            c=n/r; i0=int(c); s=0.0; W=int(N/f)
            for i in range(max(0,i0-W+1),min(len(x),i0+W+1)):
                t=c-i; q=f*t; s+=x[i]*f*(1 if q==0 else math.sin(math.pi*q)/(math.pi*q))*(0.5+0.5*math.cos(math.pi*t/(W+1)))
            o.append(s)
        x=o
    return x
if __name__=='__main__':
    cmd=sys.argv[1] if len(sys.argv)>1 else 'test'
    if cmd=='test':
        assert all(join(*split(v))==v for v in range(65536)); print('bit order there and back: all 65536 words OK')
        for n in ('IC24_wave_R15179880','IC25_wave_R15179878'):
            d=open(os.path.join(D,n+'_from_GR50.bin'),'rb').read(); bad=0
            for i in range(0,len(d),2):
                if split(log(lin(join(d[i],d[i+1]))))!=(d[i],d[i+1]): bad+=1
            print(n,'Roland data decoded and coded again, words that differ:',bad,'of',len(d)//2)
        x=[0.9*math.sin(2*math.pi*220*k/32000)*math.exp(-k/40000) for k in range(65536)]; y=[lin(log(v)) for v in x]
        print('test tone, noise under the signal: %.0f dB'%(10*math.log10(sum(v*v for v in x)/sum((a-b)**2 for a,b in zip(x,y)))))
    elif cmd=='list':
        for i,n,p,l,lo,hi in table():
            if p<128: print(f'{i:3} {n:9} page {p:3} pages {size(l):3} {size(l)*2048/32000:.2f} s','loop' if l&128 else '    ','root key %.1f'%(60+(20480-(hi<<8|lo))*12/4096))
    elif cmd=='build':
        rom=bytearray(b'\0'*524288); items=[]
        for a in sys.argv[2:]:
            q=a.split(','); x=readwav(q[1]); n=1
            while n*2048<len(x) and n<128: n*=2
            items.append((n,q[0][:8],x[:n*2048],float(q[2]),len(q)>3))
        items.sort(key=lambda t:-t[0]); page=0
        for n,name,x,root,loop in items:
            if page+n>128: raise SystemExit(f'{name}: no room, {page} of 128 pages used and it needs {n}')
            g=0.98/max(1e-9,max(map(abs,x)))
            for k in range(n*2048): rom[page*4096+2*k:page*4096+2*k+2]=bytes(split(log(x[k]*g if k<len(x) else 0.0)))
            w=round(20480+(60-root)*4096/12); print(f'{name:8} page {page} pages {n} ({n*2048/32000:.2f} s, {len(x)/32000:.2f} s used) entry {bytes((page,(n.bit_length()-1)<<4|8|(128 if loop else 0),w&255,w>>8)).hex(" ")}'); page+=n
        p=os.path.join(R,'build_rom','IC25_guitar_waves.bin'); open(p,'wb').write(rom); print(p,page,'of 128 pages used')
