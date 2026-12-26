# Builds the episode soundtrack: project's own Mandarin recordings + synthesized music and effects.
import subprocess,numpy as np,json,os
import pathlib
R=str(pathlib.Path(__file__).resolve().parents[4]/'offline_audio/words')+'/'
SR=44100
rng=np.random.default_rng(7)
path=lambda t:R+'_'.join(str(ord(c)) for c in t)+'.mp3'
def dec(p,af=None):
    c=['ffmpeg','-v','error','-i',p]+(['-af',af] if af else [])+['-ac','1','-ar',str(SR),'-f','f32le','-']
    return np.frombuffer(subprocess.run(c,capture_output=True,check=True).stdout,np.float32).copy()
def trim(x,th=.012):
    i=np.where(np.abs(x)>th)[0]; return x[max(0,i[0]-600):i[-1]+1800]
PITCH={'panda':.84,'wuwu':1.26,'crane':1.06}
def voice(t,who,cut=None):
    p=PITCH[who]; x=dec(path(t),f'rubberband=pitch={p}:formant=shifted:tempo={0.92 if who!="wuwu" else .95}')
    x=trim(x)
    if cut:
        # keep the first phrase only, up to the first pause
        e=np.convolve(np.abs(x),np.ones(900)/900,'same'); s=np.where(e>.02)[0][0]
        q=[i for i in range(s+6000,len(e)-3500,200) if e[i:i+3000].max()<.012]
        x=x[:q[0]+500]
    return x/np.abs(x).max()*.86
LINES=[ # start, speaker, text, source text, cut
 (2.7,'panda','太热了！',None),(4.7,'wuwu','今天比昨天更热。',None),
 (9.0,'panda','我们怎么去？',None),(10.9,'wuwu','别担心，我可以帮你。',None),
 (15.9,'wuwu','我想请你帮个忙。',None),(18.5,'crane','不行！','不行，我必须去，我还得帮李文还书呢。'),
 (25.4,'panda','他在哪儿呢？',None)]
DUR=31.0; N=int(DUR*SR); mix=np.zeros(N+SR); sp=np.zeros(N+SR)
out=[]
for t,w,txt,src in LINES:
    v=voice(src or txt,w,cut=bool(src)); i=int(t*SR); sp[i:i+len(v)]+=v
    env=[float(np.sqrt(np.mean(v[k:k+SR//30]**2))) for k in range(0,len(v),SR//30)]
    m=max(env); out.append(dict(t=t,d=round(len(v)/SR,3),who=w,zh=txt,env=[round(min(1,e/m*1.15),2) for e in env]))
    print(txt,w,round(len(v)/SR,2))
def lp(x,a): # one-pole lowpass, a may be array
    y=np.empty_like(x); s=0; a=np.broadcast_to(a,x.shape)
    for i in range(len(x)): s+=a[i]*(x[i]-s); y[i]=s
    return y
def add(x,t,g=1):
    i=int(t*SR); x=x[:N+SR-i]; mix[i:i+len(x)]+=x*g
def pluck(f,d=1.4):
    n=int(SR/f); b=rng.uniform(-1,1,n); b=(b+np.roll(b,1))/2; L=int(d*SR); y=np.empty(L); 
    for i in range(0,L,n):
        m=min(n,L-i); y[i:i+m]=b[:m]; b=.996*(b+np.roll(b,1))/2
    return y*np.exp(-np.arange(L)/SR*2.2)
P={k:440*2**((m-69)/12) for k,m in dict(D3=50,A3=57,D4=62,E4=64,G4=67,A4=69,B4=71,D5=74,E5=76,G5=79,A5=81).items()}
def tune(seq,t0,step,g):
    for i,n in enumerate(seq):
        if n!='-': add(pluck(P[n]),t0+i*step,g)
tune('D4 A4 D5 - E5 D5 A4 - G4 A4 D5 - B4 A4 G4 - D4 A4 D5 - E5 G5 E5 -'.split(),0.1,.29,.16)     # walk
tune('D3 - - A3 - - D3 - - A3 - - D3 - G4 - A4 -'.split(),7.3,.36,.24)                                # fire mountain
tune('A5 G5 E5 D5 - A4 B4 D5 E5 - G5 - E5 D5'.split(),14.1,.33,.13)                                    # palace
tune('A5 G5 E5 D5 B4 A4 G4 E4 D4'.split(),21.0,.13,.17)                                                # falling run
tune('D4 - - A4 - - D5 - - E5'.split(),24.4,.4,.17)
tune('D4 G4 A4 D5 E5 G5'.split(),28.0,.16,.2)
for t in np.arange(.5,6.6,.42):                                                                         # footsteps
    n=int(.06*SR); add(lp(rng.normal(size=n),.06)*np.exp(-np.arange(n)/SR*70),t,1.1)
def noise(d,a): return lp(rng.normal(size=int(d*SR)),a)
f=noise(6.6,.035); k=np.arange(len(f))/SR; f*=np.clip(k/.25,0,1)*np.clip((6.6-k)/.6,0,1)*(1+.35*np.sin(k*9)); add(f,7.0,.34) # fire
for t in rng.uniform(7.1,13.3,46):
    n=int(.018*SR); add(rng.normal(size=n)*np.exp(-np.arange(n)/SR*260),t,rng.uniform(.04,.16))
d=2.3; k=np.arange(int(d*SR))/SR; w=lp(rng.normal(size=len(k)),.02+.16*np.sin(np.pi*np.clip(k/d,0,1))**2)*np.sin(np.pi*np.clip(k/d,0,1))**1.3; add(w,19.9,1.25) # gust
k=np.arange(int(1.5*SR))/SR; add(np.sin(2*np.pi*np.cumsum(1500-700*k)/SR)*np.exp(-k*.8)*np.clip(k/.08,0,1)*np.clip((1.5-k)/.3,0,1),21.3,.07) # flying away
for h,g in((2093,.12),(3136,.08),(4186,.05)):
    k=np.arange(int(1.1*SR))/SR; add(np.sin(2*np.pi*h*k)*np.exp(-k*5),23.2,g) # star
duck=1-.55*np.clip(np.convolve(np.abs(sp),np.ones(6000)/6000,'same')*9,0,1)
y=np.tanh((mix*duck*.8+sp*.95)*1.05)[:N]; y[-int(.6*SR):]*=np.linspace(1,0,int(.6*SR))
y=(y/np.abs(y).max()*.92*32767).astype('<i2')
subprocess.run(['ffmpeg','-y','-v','error','-f','s16le','-ar',str(SR),'-ac','1','-i','-','-b:a','80k','track.mp3'],input=y.tobytes(),check=True)
subprocess.run(['ffmpeg','-y','-v','error','-f','s16le','-ar',str(SR),'-ac','1','-i','-','track.wav'],input=y.tobytes(),check=True)
json.dump(out,open('lines.json','w'),ensure_ascii=False)
print(os.path.getsize('track.mp3'))
