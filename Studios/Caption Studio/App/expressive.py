from pathlib import Path
import cv2,numpy as np,json,re,math


def scan(p,notify):
    cache=p.folder/'placement-v2.json'
    if cache.exists():
        try:return json.loads(cache.read_text())
        except ValueError:pass
    notify('Checking faces and movement locally…')
    detector=cv2.FaceDetectorYN.create(str(Path(__file__).with_name('yunet.onnx')),'',(320,320),.61,.3,100)
    cap=cv2.VideoCapture(str(p.movie))
    result=[];prev=None;idx=0
    try:
        while cap.grab():
            if idx%20==0:
                ok,im=cap.retrieve()
                if not ok:break
                if idx%300==0:notify('Checking placement   '+str(int(idx/60))+' s')
                h,w=im.shape[:2];s=320/max(w,h)
                W,H=round(w*s),round(h*s)
                small=cv2.resize(im,(W,H),interpolation=cv2.INTER_AREA)
                pad=cv2.copyMakeBorder(small,0,320-H,0,320-W,cv2.BORDER_CONSTANT)
                faces=detector.detect(pad)[1]
                boxes=[] if faces is None else [[float(x/W),float(y/H),float((x+a)/W),float((y+b)/H)] for x,y,a,b in faces[:,:4]]
                gray=cv2.cvtColor(small,cv2.COLOR_BGR2GRAY)
                heat=cv2.Canny(gray,65,145).astype('f')/255+np.maximum(gray.astype('f')-185,0)/165
                if prev is not None:
                    motion=cv2.absdiff(gray,prev)
                    if motion.mean()<55:heat+=motion/145
                prev=gray
                result.append([boxes,cv2.resize(heat,(1,40),interpolation=cv2.INTER_AREA).ravel().tolist()])
            idx+=1
    finally:cap.release()
    if not result:raise ValueError('Cannot read video for placement')
    cache.write_text(json.dumps(result))
    return result

def position(groups,samples,W,H):
    prev=.5
    for g in groups:
        a=int(g['start']*.003);b=max(a+1,round((g['release']+100)*.003)+1)
        shots=samples[a:b] or samples[-1:]
        half=max(abs(w['y']-g['cy'])+w['cap']*w['f']*.79 for w in g['words'])/H+.02
        width=max(abs(w['x']-g['cx'])+.5*w['width']*w['f'] for w in g['words'])/W
        def cost(y):
            risk=0;detail=0
            for boxes,heat in shots:
                for l,t,r,d in boxes:
                    if r<.5-width or l>.5+width:continue
                    overlap=min(y+half,d+.035)-max(y-half,t-.03)
                    if overlap>0:risk=max(risk,5+10*overlap)
                band=heat[max(0,int((y-half)*40)):math.ceil((y+half)*40)]
                detail+=sum(band)/max(1,len(band))
            return risk+detail/len(shots)+abs(y-.5)*.78+abs(y-prev)*.48+(.04 if y<.45 else 0)
        prev=min([.5,.56,.62,.68,.74,.8,.44,.38,.32,.26,.2],key=cost)
        g['autoY']=prev

def speech(wav,words):
    import wave
    points={}
    with wave.open(str(wav),'rb') as stream:
        rate=stream.getframerate()
        for w in words:
            start=max(0,w['startMs'])
            if start*rate//1000>=stream.getnframes():continue
            stream.setpos(int(start*rate/1000))
            n=int(rate/100)
            samples=np.frombuffer(stream.readframes(n*min(38,max(4,int((w['endMs']-start)/10)))),dtype='<i2')
            length=n*stream.getnchannels()
            if len(samples)<length:continue
            levels=np.mean(samples[:len(samples)//length*length].astype('f').reshape(-1,length)**2,axis=1)
            points[start]=int(np.argmax(np.convolve(levels,[.24,.52,.24],'same')))*10
    return points

def direct(groups,points=None):
    for index,g in enumerate(groups):
        row=g['words']
        phrase=' '.join(w['text'] for w in row)
        peak=max(row,key=lambda w:w['score']+2*float(w.get('energy',0)))
        mood=None
        for pattern,face,color,speed in [
            ('LOVE|HEART|MISS|BEAUTIFUL|DREAM','script','pink',1.2),
            ('SAD|LOST|SORRY|CRY|GONE|ALONE|HURT','hand','cyan',1.32),
            ('STOP|ANGRY|HATE|DANGER|BOOM|CRASH','stencil','red',.76),
            ('WAIT|SECRET|DARK|DEAD|SILENT|NEVER','serif','base',1.23),
            ('WOW|WHAT|WHOA|REALLY|OMG','bangers','yellow',.8),
            ('WIN|WON|YES|HAPPY|MONEY','lilita','lime',.88)]:
            hit=next((w for w in row if re.search(r'\b('+pattern+r')\b',w['text'],re.I)),None)
            if hit:
                peak=hit;mood=(face,color,speed);break
        if not mood:
            peak=next((w for w in row if w['text'].upper().strip('!?.') in ('FAST','BROKEN','GOLD','COLD','RUN','SPEED')),peak)
            if peak['text'].upper().strip('!?.')=='COLD':mood=('serif','cyan',1.12)
        if not mood and phrase.endswith('!'):mood=('racing','yellow',.82)
        if not mood and phrase.endswith('?'):mood=('brush','cyan',1.08)
        number=next((w for w in row if re.search(r'[0-9]',w['text'])),None)
        if number is not None:peak=number
        quiet=bool(mood and mood[2]>1)
        for w in row:
            e=max(-1,min(2,float(w.get('energy',0))))
            focus=w is peak
            if mood and focus:
                if not w.get('lockedFace'):
                    w['face']=mood[0]
                    w['text']=w['text'].capitalize() if mood[0] in ('script','hand','serif','brush') else w['text'].upper()
                if not w.get('manualColor'):w['color']=mood[1]
            strong=bool(focus and (number is not None or phrase.endswith('!') or e>.85))
            w['power']=max(.43,min(1.35,(.55 if quiet else .95)+e*.16))
            w['hero']=focus
            w['depth']=bool(strong and not quiet and len(w['text'])<11)
            w['stress']=max(95,min(285,(points or {}).get(w.get('spoken',0),130)+25))
            w['ratio']=(1.32 if strong else 1.16 if focus else .97)*(1+.035*e)*(1.09 if len(row)==2 else 1)
            w['tempo']=(mood[2] if mood else 1)*(1-.105*e)
            w['pulse']=(.92 if focus else .28)*max(.45,1+.25*e)
            w['effect']=w['text'].upper().strip('.,!?') if focus else ''
        if mood and mood[2]>1:g['release']+=105



def animate(w,t,z,cx,cy):
    age=max(0,t-w['startMs']);p=math.exp(-((age-w.get("stress",155))/104)**2)*w['pulse']*w.get('power',1)
    effect=w['effect'];u=w['cap']*w['f']
    if effect in ('STOP','BOOM','CRASH','ANGRY','HATE'):
        cx+=math.sin(age*.073)*u*.067*p;cy+=math.sin(age*.094)*u*.04*p
    elif effect in ('LOVE','HEART'):z+=.085*(p+math.exp(-((age-355)/53)**2))
    elif effect in ('FAST','RUN','SPEED'):cx-=u*.4*max(0,1-age/165)**2
    elif effect in ('HAPPY','YES','WON','WIN','WOW'):cy-=u*.12*p
    elif effect in ('MONEY','GOLD','COLD'):p+=.7*math.exp(-((age-330)/86)**2)
    return z+.036*p,cx,cy,p
