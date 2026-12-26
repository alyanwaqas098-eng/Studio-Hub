from pathlib import Path
import numpy as np, json, subprocess as sp, re, hashlib
R=48000
def db(x): return float(20*np.log10(max(1e-8,float(x))))
def rms(x): return float(np.sqrt(np.mean(x*x))) if x.size else 0.
def decode(f):
    return np.frombuffer(sp.check_output(['ffmpeg','-v','error','-i',str(f),'-t','3','-ac','1','-ar',str(R),'-f','f32le','-']),'<f4').copy()
names={'pop':'pop plop bubble bloop bop','click':'click snap tick tap key switch','whoosh':'whoosh swoosh swish sweep air whip','impact':'impact hit thud slam boom thump'}
def analyze(f):
    x=decode(f)
    if not len(x) or rms(x)<1e-5: raise ValueError('empty or silent')
    if len(x)>=3*R: raise ValueError('use one-shots shorter than 3 seconds')
    env=np.sqrt(np.mean(np.pad(x,(0,(-len(x))%48)).reshape(-1,48)**2,axis=1))
    active=np.where(env>env.max()*.065)[0]
    start,end=int(active[0]),int(active[-1]+1)
    y=x[start*48:end*48]
    spec=abs(np.fft.rfft(y*np.hanning(len(y))))**2
    hz=float(spec@np.fft.rfftfreq(len(y),1/R)/(spec.sum()+1e-18))
    attack=int(env.argmax())-start
    category=next((c for c in names if f.parent.name.lower()==c),None)
    if not category: category=next((c for c,t in names.items() if any(a in f.stem.lower() for a in t.split())),None)
    if not category: category='whoosh' if attack>45 and end-start>170 else 'impact' if hz<310 else 'click' if hz>2400 or end-start<70 else 'pop'
    return dict(category=category,durationMs=len(x)/48,activeMs=end-start,onsetMs=start,attackMs=attack,
        peakDb=db(abs(y).max()),rmsDb=db(rms(y)),crestDb=db(abs(y).max()/rms(y)),centroidHz=hz,
        fingerprint=hashlib.sha256(x.tobytes()).hexdigest(),envelopeDb=[round(db(v),1) for v in env[::5]])
def scan(folder,cache):
    for c in names: (folder/c).mkdir(exist_ok=True,parents=True)
    old=json.loads(cache.read_text()) if cache.exists() else {}
    reserved=set(json.loads(Path(__file__).with_name('context-effects.json').read_text(encoding='utf-8')))
    lib={}
    for f in sorted(folder.rglob('*')):
        if any(part.casefold() in {'bgm','music','background music'} for part in f.relative_to(folder).parts[:-1]): continue
        if f.parent.name.casefold() not in names and f.name.casefold() in reserved: continue
        if f.suffix.lower() not in '.wav .aiff .aif .flac .mp3 .ogg .opus .m4a .aac'.split() or not f.is_file(): continue
        try:
            key=str(f); stamp=[f.stat().st_size,f.stat().st_mtime_ns]
            lib[key]=old[key] if old.get(key,{}).get('stamp')==stamp else dict(stamp=stamp,**analyze(f))
        except Exception as exc: print('Skipping',f,exc)
    cache.write_text(json.dumps(lib,indent=1))
    return lib
def mix(track,lib,groups,moves,cfg,offset):
    candidates=[(4,t+offset,'impact','collision') for t in cfg['collisionsMs']]
    candidates+=[(3,m['start']+250,'whoosh','camera') for m in moves]
    for g in groups:
        w=max(g['words'],key=lambda w:w['score'])
        if len(g['words'])==1 or w['score']>=6:
            candidates.append((2,w['startMs']+50,'pop','accent'))
        candidates.append((1,g['start']+50,'click','entry'))
    cues=[]; recent=[]
    for _,t,c,why in sorted(candidates,key=lambda x:(-x[0],x[1])):
        if any(abs(q['timeMs']-t)<cfg['gapMs'] for q in cues) or sum(abs(q['timeMs']-t)<10000 for q in cues)>=cfg['maxPer10s']: continue
        options=[(k,a) for k,a in lib.items() if a['category']==c and a['fingerprint'] not in recent[-1:]]
        if not options and (not cues or min(abs(q['timeMs']-t) for q in cues)>3300):
            options=[(k,a) for k,a in lib.items() if a['category']==c]
        if not options: continue
        options=[(k,a) for k,a in options if all(abs(q['timeMs']-t)>3300 or lib[q['file']]['fingerprint']!=a['fingerprint'] for q in cues)]
        if not options:continue
        ideal={'click':60,'pop':120,'impact':140,'whoosh':350}[c]
        k,a=min(options,key=lambda p:(p[1]['fingerprint'] in recent[-3:],abs(p[1]['activeMs']-ideal)))
        anchor=a['onsetMs']+(a['attackMs'] if c=='whoosh' else 0)
        pos=round((t-anchor)*48)
        x=decode(k)[max(0,-pos):]; pos=max(0,pos)
        x=x[:min(len(track)-pos,round((a['onsetMs']+ideal*2.5)*48))]
        if pos>=len(track) or len(x)<96: continue
        if any(pos<q['endSample'] and pos+len(x)>q['startSample'] for q in cues): continue
        n=min(len(x)//2,480)
        x[:48]*=np.linspace(0,1,48); x[-n:]*=np.linspace(1,0,n)
        local=db(rms(track[max(0,pos-R//3):pos+R//3]))
        gain=min(-14-a['peakDb'],max(-30,min(-16,local))+cfg['levelDb']-a['rmsDb'])
        track[pos:pos+len(x)]+=x[:,None]*10**(gain/20)
        recent.append(a['fingerprint'])
        cues.append(dict(file=k,category=c,trigger=why,timeMs=t,startSample=pos,endSample=pos+len(x),gainDb=gain))
    return sorted(cues,key=lambda q:q['timeMs'])