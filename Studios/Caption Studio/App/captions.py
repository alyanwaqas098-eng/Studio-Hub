from PIL import Image,ImageFont,ImageDraw,ImageColor
from curve import PchipInterpolator
import numpy as np,cv2,re
from functools import lru_cache

def group(words,c):
    runs=[]; buf=[]
    stop=set('a an the of in on to is it for and or with that at from by i you he she we they this are was my your as between'.split())
    for i,w in enumerate(words):
        w=dict(w)
        w['text']=w['text'].strip().upper().strip('.,!?;:')
        if not w['text']:continue
        w['score']=round((0 if w['text'].lower() in stop else min(len(w['text']),7))+min(2,max(0,w['endMs']-w['startMs'])/300)+w.get('energy',0)+3*bool(re.search(r'\d',w['text'])),2)
        buf.append(w)
        nxt=words[i+1] if i+1<len(words) else None
        if not nxt or (len(buf)>=3 and nxt['text'].strip().lower() in ('and','between','because','when','while','before','after','but')) or words[i]['text'].rstrip().endswith(('.','!','?',',',';')) or nxt['startMs']-w['endMs']>=c['pauseMs'] or len(buf)>=c['maxWords'] or sum(len(q['text']) for q in buf)+len(nxt['text'])>29 or nxt['startMs']-buf[0]['startMs']>1700:
            runs.append(buf);buf=[]
    if buf:runs.append(buf)
    groups=[]
    for i,b in enumerate(runs):
        peak=max(b,key=lambda w:w['score'])
        accent=c['accent'][i%len(c['accent'])]
        for w in b:
            w['color']=w.get('color',accent if w==peak or (w['score']>=6 and abs(b.index(w)-b.index(peak))==1) else 'base')
            w['startMs']=max(0,w['startMs']-c['leadMs'])
        t=b[0]['startMs']
        end=max(t+200,b[-1]['endMs']+55)
        if i+1<len(runs):end=min(end,runs[i+1][0]['startMs']-c['leadMs']-80)
        groups.append(dict(start=t,release=max(t+60,end),words=b))
    return groups

def blur(a,s):
    if s<.3:return a
    if s>7:
        small=cv2.resize(a,None,fx=.25,fy=.25,interpolation=cv2.INTER_AREA)
        return cv2.resize(cv2.GaussianBlur(small,(0,0),s*.25),(a.shape[1],a.shape[0]))
    return cv2.GaussianBlur(a,(0,0),s)

class Titles:
    def __init__(self,W,H,s,c,groups):
        self.s=s; self.c=c; self.W=W; self.H=H
        self.font=ImageFont.truetype(c['font'],s['fontSizePx']*3)
        self.unit=min(W/1440,H/1920)
        self.groups=groups
        v=s['variants']; solo=v['single']; phrase=v['phrase']
        self.ramp=PchipInterpolator(solo['scaleTimeMs'],solo['scale'])
        self.fade=PchipInterpolator(solo['alphaTimeMs'][:2],solo['alpha'][:2])
        self.exit=phrase['groupExitMs']
        self.entry=[PchipInterpolator(phrase['wordTimeMs'],phrase[k]) for k in ('opacity','blurSigma','scale')]
        self.duration=phrase['wordTimeMs'][-1]
        for g in groups:self.layout(g)
    def mask(self,text):
        x=32; im=Image.new('L',(int(self.font.getlength(text)+len(text)*40+160),450))
        draw=ImageDraw.Draw(im)
        for ch in text:
            draw.text((round(x),310),ch,font=self.font,fill=255,anchor='ls')
            x+=self.font.getlength(ch)+self.s['trackingPx']*3
        return np.array(im.crop(im.getbbox() or (0,0,8,8)))
    def layout(self,g):
        s=self.s; b=g['words']; u=self.unit
        h=s['capHeight' if len(b)==1 else 'phraseCapHeightPx']
        scale=h/self.mask('H').shape[0]
        widths=[self.mask(w['text']).shape[1]*s['scaleX']*scale for w in b]
        gap=41
        width=lambda a:sum(a)+gap*(len(a)-1)
        limit=self.W*s['maxWidthRatio']/u
        rows=[list(range(len(b)))]
        if len(b)>1 and width(widths)>min(limit,915):
            j=min(range(1,len(b)),key=lambda i:max(width(widths[:i]),width(widths[i:])))
            rows=[rows[0][:j],rows[0][j:]]
        f=u*min(1,limit/max(width([widths[i] for i in row]) for row in rows))
        for r,row in enumerate(rows):
            x=self.W*s['anchor'][0]-width([widths[i] for i in row])*f/2
            y=self.H*s['anchor'][1]+((s['lineCentersY'][r]-960)*f if len(rows)>1 else 0)
            for i in row:
                b[i].update(x=x+widths[i]*f/2,y=y,f=f,cap=h)
                x+=(widths[i]+gap)*f
    @lru_cache(96)
    def sprite(self,text,color,cap,f):
        m=self.mask(text); sc=f*cap/self.mask('H').shape[0]
        m=cv2.resize(m,(max(1,round(m.shape[1]*sc*self.s['scaleX'])),max(1,round(m.shape[0]*sc))),interpolation=cv2.INTER_AREA)
        pad=round(95*f)+2; height=len(m)
        m=np.pad(m,pad).astype('f')/255
        rgb=np.array(ImageColor.getrgb(self.s['palette'][color]))[::-1]
        stops=self.s['gradientStops'].get(color,[(0,'#FFFCA1'),(.3,'#FFE224'),(1,'#FFA509')] if color=='yellow' else [(0,'#FFFFFF'),(.2,self.s['palette'][color]),(1,self.s['palette'][color])])
        grad=np.array([ImageColor.getrgb(v)[::-1] for _,v in stops])
        fill=np.stack([np.interp((np.arange(len(m))-pad)/height,[t for t,_ in stops],col) for col in grad.T],axis=1)[:,None,:]
        a=np.zeros((*m.shape,4),'f')
        for layer in self.s['layersBackToFront']:
            kind=layer['type']
            if kind=='colored halo' and color=='base': continue
            mask=np.roll(blur(m,layer.get('sigma',0)*f),round(layer.get('dy',0)*f),0)[:,:,None]*layer.get('alpha',1)
            if kind=='shadow':mask=np.minimum(.87,mask*1.55)
            a*=1-mask
            a[:,:,:3]+=mask*(fill if kind=='fill' else rgb if kind=='colored halo' else 0)
            a[:,:,3:]+=mask*255
        return a
    def draw(self,frame,t):
        for g in self.groups:
            if t<g['start'] or t>=g['release']+self.exit:continue
            q=max(0,(t-g['release'])/self.exit); out=q*q*(3-2*q)
            solo=len(g['words'])==1
            for w in g['words']:
                dt=t-w['startMs']
                if dt<0:continue
                alpha,sigma,scale=[float(p(min(dt,self.duration))) for p in self.entry]
                if solo:
                    alpha=float(self.fade(min(dt,self.fade.x[-1])))
                    scale=float(self.ramp(min(dt,self.ramp.x[-1]))); sigma=0
                if alpha<=0:continue
                f=w['f']; rise=(1-alpha)*self.c['rise']*f if not solo else 0
                a=self.sprite(w['text'],w['color'],w['cap'],f)
                if scale!=1:a=cv2.resize(a,None,fx=scale,fy=scale,interpolation=cv2.INTER_CUBIC)
                a=blur(a,(sigma+out*5)*f)
                h,b=a.shape[:2]; x=round(w['x']-b/2); y=round(w['y']-h/2+rise-out*f*10)
                roi=frame[max(y,0):y+h,max(x,0):x+b]
                a=a[max(-y,0):max(-y,0)+len(roi),max(-x,0):max(-x,0)+roi.shape[1]]*(alpha*(1-out))
                roi[:]=np.clip(roi*(1-a[:,:,3:]/255)+a[:,:,:3],0,255)