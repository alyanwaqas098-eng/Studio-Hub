import re,cv2,numpy as np,json
from pathlib import Path
from functools import lru_cache
DEFAULT=dict(glow=85,size=100,numbers=True,isolate=False,sweep=False,behind=False,speakers=False,animation='Smooth',font='Auto',color='Auto')
units=dict(zip('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split(),range(20)))
units.update(dict(zip('twenty thirty forty fifty sixty seventy eighty ninety'.split(),range(20,100,10))))
scale={'hundred':100,'thousand':1000,'million':1000000,'billion':1000000000}
def clean(w):return w['text'].lower().strip('.,!?;:')
def prepare(words,opt):
    result=[];i=0
    while i<len(words):
        w=words[i].copy();j=i;total=part=0;last='';money=False
        if opt['numbers']:
            while j<len(words) and j-i<14:
                if j>i and (words[j]['startMs']-words[j-1]['endMs']>360 or words[j-1]['text'].endswith(('.','!','?',','))):break
                name=clean(words[j]);token=name.lstrip('$').replace(',','')
                if token in units or token.isdigit():
                    val=units.get(token)
                    if val is None:val=int(token)
                    if last=='digit' and not (part%10==0 and 20<=part%100<=90 and val<10):break
                    money|=name.startswith('$');part+=val;last='digit'
                elif token in scale and part:
                    if token=='hundred':part*=100
                    else:total+=part*scale[token];part=0
                    last='scale'
                elif token=='and' and last=='scale' and j+1<len(words) and clean(words[j+1]) in units:last='and'
                else:break
                j+=1
            if j>i:
                suffix=clean(words[j]) if j<len(words) and words[j]['startMs']-words[j-1]['endMs']<350 and not words[j-1]['text'].endswith(('.','!','?',',')) else ''
                money|=suffix in ('dollar','dollars','bucks')
                percent=suffix=='percent'
                if suffix in ('dollar','dollars','bucks','percent'):j+=1
                if money or percent or total+part>=10 or suffix in ('hours','seconds','minutes','days','years','times'):
                    punct=re.search(r'[.!?,]+$',words[j-1]['text'])
                    w.update(text=('$' if money else '')+format(total+part,',')+('%' if percent else '')+(punct[0] if punct else ''),endMs=words[j-1]['endMs'])
                else:j=i+1
        key=clean(w)
        if opt['isolate'] and (re.search(r'\d',key) or key in ('boom','stop','wait','winner','never','impossible','destroyed','won','wow','million','dead')):
            w['mode']='solo'
        result.append(w);i=max(i+1,j)
    return result

def mouth_track(p):
    file=p.folder/'mouth-v1.json'
    if file.exists():return json.loads(file.read_text())
    cap=cv2.VideoCapture(str(p.movie));prev=None;out=[];idx=0
    try:
        while cap.grab():
            if idx%6==0:
                boxes=sorted(p.samples[min(len(p.samples)-1,round(idx/20))][0]) if p.samples else []
                score=None
                if len(boxes)==2 and boxes[0][2]<boxes[1][0]+.08:
                    ok,img=cap.retrieve()
                    if not ok:break
                    gray=cv2.cvtColor(img,cv2.COLOR_BGR2GRAY)
                    cur=[]
                    for l,t,r,b in boxes:
                        patch=gray[max(0,int(t*p.ph)):int(b*p.ph),max(0,int(l*p.pw)):int(r*p.pw)]
                        if patch.size<500:break
                        cur.append(cv2.resize(patch,(48,56)))
                    if len(cur)==2 and prev is not None and prev[0]==boxes:
                        score=[]
                        for a,b in zip(cur,prev[1]):
                            diff=cv2.absdiff(a,b)
                            score.append(float(max(0,diff[34:51,10:38].mean()-diff[9:32,6:42].mean())))
                    prev=(boxes,cur) if len(cur)==2 else None
                else:prev=None
                out.append(score)
            idx+=1
    finally:cap.release()
    file.write_text(json.dumps(out));return out
def speaker(track,g):
    scores=[v for v in track[int(g['start']/100):int(g['release']/100)+1] if v]
    if len(scores)<2:return None
    l,r=np.sqrt(np.mean(np.minimum(scores,18)**2,axis=0))
    return int(r>l) if max(l,r)>2.8 and max(l,r)>1.65*min(l,r)+1 else None

def configure(p):
    o=p.options
    if o['speakers'] and not hasattr(p,'mouths'):p.mouths=mouth_track(p)
    for g in p.groups:
        row=g['words'];cfg={**o,**p.edits.get(str(row[0]['spoken']),{})}
        g['fx']=cfg
        side=speaker(p.mouths,g) if o['speakers'] else None
        a=round(g['start']*.003);b=round(g['release']*.003)
        boxes=sorted(p.samples[min((a+b)//2,len(p.samples)-1)][0]) if p.samples else []
        if side is not None and len(boxes)==2 and 'x' not in cfg:
            l,t,r,d=boxes[side]
            cfg.update(x=max(.24,min(.76,(l+r)/2)),speakerY=min(.8,d+.105))
            for w in row:
                if not w.get('manualColor'):w['color']=('cyan','yellow')[side]
        elif cfg['behind'] and boxes and (len(row)==1 or cfg.get('forceBehind')):
            l,t,r,d=max(boxes,key=lambda z:z[2]-z[0])
            if cfg.get('forceBehind') or (r-l<.5 and d-t>.12):
                cfg['mask']=True;cfg['speakerY']=max(.105,t-.044)
        for w in row:
            if cfg['font']!='Auto':
                w['face']=cfg['font'].lower()
                w['text']=w['text'].capitalize() if w['face'] in ('hand','script','brush','kaushan','pacifico') else w['text'].upper()
            if cfg['color']!='Auto':w['color']='base' if cfg['color']=='White' else cfg['color'].lower()
            w['ratio']*=cfg['size']/100
            if cfg.get('mask'):w['ratio']*=1.55
            if cfg['animation']=='Soft':w.update(tempo=1.35,power=.45,depth=False,effect='')
            if cfg['animation']=='Punch':w.update(tempo=.78,power=1.18)
        if cfg.get('forceBehind') and cfg['behind']:cfg['mask']=True
        if 'x' in cfg:row[0]['anchor']=[cfg['x'],.5]

@lru_cache(1)
def net():return cv2.dnn.readNet(str(Path(__file__).with_name('person.onnx')))
@lru_cache(1)
def faces():return cv2.FaceDetectorYN.create(str(Path(__file__).with_name('yunet.onnx')),'',(320,320),.6,.3,100)
def foreground(frame):
    n=net()
    n.setInput(cv2.dnn.blobFromImage(frame,1/127.5,(192,192),(127.5,)*3,swapRB=True))
    mask=n.forward()[0,1]
    mask=np.clip((mask-.2)*1.65,0,1)
    h,w=frame.shape[:2];s=320/max(w,h)
    W,H=round(w*s),round(h*s)
    small=cv2.resize(frame,(W,H))
    boxes=faces().detect(cv2.copyMakeBorder(small,0,320-H,0,320-W,cv2.BORDER_CONSTANT))[1]
    if boxes is not None:
        for x,y,a,b in boxes[:,:4]:
            cv2.ellipse(mask,(round((x+.5*a)*192/W),round((y+.37*b)*192/H)),(round(a*.53*192/W),round(b*.62*192/H)),0,0,360,1.,-1)
    return cv2.resize(cv2.GaussianBlur(mask,(3,3),.65),frame.shape[1::-1])
def composite(frame,original):
    mask=foreground(original)
    delta=cv2.cvtColor(cv2.absdiff(frame,original),cv2.COLOR_BGR2GRAY).astype('f')
    amount=float((delta*mask).sum()/(delta.sum()+1))
    if amount>.48:mask*=.48/amount
    cv2.blendLinear(original,frame,mask,1-mask,dst=frame)
