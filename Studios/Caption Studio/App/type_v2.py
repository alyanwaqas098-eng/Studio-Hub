import artistry
import math
"""Reference-calibrated typography. Spatial values use the 1440 x 1920 master."""
from pathlib import Path
import expressive
from functools import lru_cache
from PIL import Image,ImageFont,ImageDraw
from curve import PchipInterpolator
import numpy as np,cv2,re,copy
from captions import Titles as Base, group as segment, blur
ROOT=Path(__file__).resolve().parent
F=ROOT.parent/'assets/fonts'
EXTRA={
    'brush':('Kalam',0,3,1.02),
    'script':('Lobster',0,0,1.03),
    'serif':('PlayfairDisplay',850,5,1),
    'hand':('Caveat',700,5,1.04),
    'stencil':('BlackOpsOne',0,6,.95),
    'racing':('RacingSansOne',0,5,.98),
    'anton':('Anton',0,10,1.05),
    'bangers':('Bangers',0,12,1.05),
    'lilita':('LilitaOne',0,9,1),
    'russo':('RussoOne',0,9,.94),
    'barlow':('BarlowCondensed',0,11,1.1),
    'archivo':('ArchivoBlack',0,9,.91),
    'montserrat':('Montserrat',820,8,.96)
}
EXTRA.update({'bebas': ('BebasNeue', 0, 9, 1.07), 'pacifico': ('Pacifico', 0, 1, 0.94), 'cinzel': ('Cinzel', 850, 7, 0.94), 'slab': ('AlfaSlabOne', 0, 7, 0.94), 'concert': ('ConcertOne', 0, 6, 1), 'teko': ('Teko', 700, 8, 1.1), 'neon': ('Monoton', 0, 8, 1), 'titan': ('TitanOne', 0, 8, 0.94), 'varsity': ('Graduate', 0, 6, 1), 'patua': ('PatuaOne', 0, 7, 1), 'kaushan': ('KaushanScript', 0, 2, 1), 'fugaz': ('FugazOne', 0, 6, 1)})

def accent_face(text,word,solo):
    if re.search(r'[0-9$%]',word):return 'russo'
    if word.strip('!?.') in ('WOW','WHAT','BOOM','OH','OUCH','WHOA','NO WAY'):return 'bangers'
    if word.strip('!?.') in ('FUN','FUNNY','CUTE','HAPPY','BABY','LOVE','LOL','PIGS'):return 'lilita'
    if re.search(r'\b(STOP|WATCH|DANGER|RUN|WAIT|NOW|FAST|NEVER)\b',word):return 'anton'
    if text.endswith('!'):return 'archivo'
    if len(word)>=9:return 'barlow'
    if not solo and len(text)>=15 and not text.endswith('?'):return 'montserrat'
    return None

def group(words,c):
    src=[]
    for w in words:
        if not w['text'].strip():continue
        v=dict(w);v['manualColor']='color' in w
        v['printed']=v['text'].strip().upper().strip('.,;:') if not v.get('display') else v['display']
        if v.get('mode')=='solo' and src:src[-1]['text']+='.'
        if v.get('breakAfter') or v.get('mode')=='solo':v['text']+='.'
        src.append(v)
    groups=segment(src,c)
    recent=[]
    for i,g in enumerate(groups):
        b=g['words']; first=b[0]
        for w in b:w['text']=w.pop('printed',w['text'])
        ex=b[-1]['text'].endswith(('!','?'))
        mode=first.get('mode') or ('callout' if first['text'].startswith('*') else 'solo' if len(b)==1 else 'burst' if ex and len(b)<=3 and sum(len(w['text']) for w in b)<=14 and b[-1]['startMs']-first['startMs']<=445 else 'phrase')
        g['mode']=mode
        g['fast']=mode=='burst' or (mode=='solo' and b[-1]['endMs']-g['start']<320)
        best=max(range(len(b)),key=lambda k:b[k]['score'])
        charge=' '.join(w['text'] for w in b)
        hue=('red' if re.search(r'\b(STOP|NEVER|NO|LIAR|BACK|STABBING|WATCH OUT|WEAK|LOST|CRASH)\b',charge)
             else 'lime' if re.search(r'\b(WON|WIN|GOOD|YES|GO|MONEY|LET.S)\b',charge)
             else 'yellow' if mode in ('solo','burst') else c['accent'][i%len(c['accent'])])
        key=b[best]['text'].strip('!?.')
        choice=accent_face(charge,key,len(b)==1)
        if key in ('LOVE','DREAM','HEART','BEAUTIFUL','HOME','MOON'):choice='script'
        elif key in ('DARK','DANGER','BATTLE','FIGHT','DEAD','DESTROY'):choice='stencil'
        elif key in ('FAST','GO','RUN','MOVES','SPEED','RACE','WATCH'):choice='racing'
        elif key in ('TIME','EARTH','WORLD','STORY','TRUTH','NEVER','LIFE'):choice='serif'
        elif charge.endswith('?') and not choice:choice='brush'
        if choice in (None,'montserrat') or choice in recent[-2:]:
            options=['brush','serif','racing','script','hand','bangers','stencil','italic']
            choice=next(x for x in options if x not in recent[-5:])
        recent.append(choice)
        for k,w in enumerate(b):
            focus=mode in ('solo','burst','callout') or k==best or (abs(k-best)==1 and w['score']>=5 and b[best]['score']>=5)
            if not w.get('manualColor'): w['color']=hue if focus else 'base'
            if k==best and not w.get('face'):
                w['face']=choice
            elif not w.get('face') and len(b)>=4 and k!=best and w['score']>=4 and k==max((j for j in range(len(b)) if j!=best),key=lambda j:b[j]['score']):
                w['face']='italic' if choice not in ('racing','italic','serif') else 'anton'
            w['face']=w.get('face') or ('italic' if mode=='callout' or (ex and mode=='phrase' and charge.endswith('?')) else 'wide' if (focus and mode=='phrase' and len(w['text'])>=6) or mode=='burst' or (mode=='solo' and g['fast']) else 'main')
            if w['face'] in ('script','hand','brush','serif') and len(w['text'])>1:
                w['text']=w['text'].capitalize()
        g['release']=max(g['start']+90,b[-1]['endMs']+40)
        if i+1<len(groups):
            nxt=groups[i+1]['start']
            g['release']=min(g['release'],max(g['start']+40,nxt-(0 if len(groups[i+1]['words'])>=4 and mode=='solo' else 85)))
    return groups

@lru_cache(16)
def font(path,weight):
    f=ImageFont.truetype(str(path),360)
    if weight:f.set_variation_by_axes([weight])
    return f

class Titles(Base):
    def __init__(self,W,H,s,c,groups):
        s=copy.deepcopy(s)
        s['anchor']=c.get('anchor',[.5,.5]);s['lineCentersY']=[905,999]
        s['scaleX']=1;s['layersBackToFront'][0].update(alpha=.27,sigma=10,dy=4)
        s['layersBackToFront'][1].update(alpha=.54,sigma=22)
        s['layersBackToFront'][2].update(alpha=.84,sigma=4,dy=5)
        s['gradientStops'].update(yellow=[[0,'#FFFBA0'],[.24,'#FFE927'],[.67,'#FFD414'],[1,'#FFAA0B']],
            cyan=[[0,'#BCFFFF'],[.24,'#00FFFF'],[1,'#00DCEC']],pink=[[0,'#FFAFDE'],[.26,'#FF60A3'],[1,'#FF3789']])
        self.faces=dict(c['faces'])
        for name,(file,weight,tracking,width) in EXTRA.items():
            if (F/(file+'.ttf')).is_file():
                self.faces[name]=dict(file=file+'.ttf',weight=weight,tracking=tracking,width=width)
        s['gradientStops']['lime']=[[0,'#FFF000'],[.19,'#6BF100'],[.48,'#38EB00'],[1,'#2BEB00']]
        fast=s['variants']['fastSingle']
        self.fast=PchipInterpolator(fast['ms'],fast['scale'])
        self.reveal=PchipInterpolator([0,17,33,50,67,83,100,117,133,150,167],[0,.142,.291,.43,.55,.655,.728,.805,.848,.944,1])
        super().__init__(W,H,s,c,groups)
    @lru_cache(260)
    def mask(self,key):
        if key=='H':return np.full((240,150),255,np.uint8)
        face,text=key
        cfg=self.faces[face];f=font(F/cfg['file'],cfg['weight'])
        t=cfg['tracking']*3
        length=sum(f.getlength(ch)+t for ch in text)
        im=Image.new('L',(round(length+300),660));d=ImageDraw.Draw(im)
        x=80
        for ch in text:
            d.text((x,460),ch,font=f,anchor='ls',fill=255);x+=f.getlength(ch)+t
        m=np.array(im.crop(im.getbbox() or (0,0,4,4)))
        k=240/(f.getbbox('H')[3]-f.getbbox('H')[1])
        m=cv2.resize(m,None,fx=k*cfg['width'],fy=k,interpolation=cv2.INTER_AREA)
        if cfg.get('slant'):
            h,w=m.shape;v=cfg['slant']
            m=cv2.warpAffine(m,np.float32([[1,-v,v*h],[0,1,0]]),(w+round(v*h),h),flags=cv2.INTER_CUBIC)
        return m
    def layout(self,g):
        b=g['words'];solo=len(b)==1;g.setdefault('mode','solo' if solo else 'phrase')
        u=self.unit;h=(63 if solo else 65)*self.c.get('size',1)
        punch_style=g['mode'] in ('solo','burst')
        for w in b:
            if w.get('face') not in self.faces:w['face']='main'
            w['letterCap']=h*w.get('ratio',1)*dict(hand=1.34,script=1.24,brush=1.16,serif=1.13).get(w['face'],1)
            w['width']=self.mask((w['face'],w['text'])).shape[1]*w['letterCap']/240*(1 if punch_style else .983)
        cine='ratio' in b[0]
        if cine and solo:
            # Reserve extra room for the tracking and scale overshoot.
            boost=min(2.4 if g.get('fx',{}).get('mask') else 1.66,(285 if g.get('fx',{}).get('mask') else 210)/b[0]['letterCap'])
            b[0]['letterCap']*=boost;b[0]['width']*=boost
        gap=39
        width=lambda row:sum(w['width'] for w in row)+gap*(len(row)-1)
        cfg=g.get('fx',{})
        limit=self.W*(.86 if cine else .91)/u
        if 'x' in cfg:limit*=max(.49,min(1,2*min(cfg['x'],1-cfg['x'])))
        rows=[b]
        split=next((k for k,w in enumerate(b) if k and w.get('lineBreak')),None)
        if cine and not split and len(b)>=3 and b[-1].get('hero') and (b[-1].get('depth') or width(b)>1000) and len(b[-1]['text'])<=12:
            split=len(b)-1
        if len(b)>1 and (split or width(b)>min(limit,1140)):
            k=split or min(range(1,len(b)),key=lambda k:max(width(b[:k]),width(b[k:]))+90*(b[k-1]['text'] in ['A','THE','IN','TO','OF','AND'])+55*(b[k-1]['color']==b[k]['color']!='base'))
            rows=[b[:k],b[k:]]
        f=u*min(1,limit/max(map(width,rows)))
        ax,ay=b[0].get('anchor',self.s['anchor'])
        g['cx']=float(np.clip(self.W*ax,max(map(width,rows))*f*.515,self.W-max(map(width,rows))*f*.515))
        g['cy']=self.H*ay
        halfgap=(sum(max(w['letterCap'] for w in row) for row in rows)*.29+10) if len(rows)==2 and cine else 63
        for r,row in enumerate(rows):
            x=g['cx']-width(row)*f/2
            for w in row:
                w.update(x=x+w['width']*f/2,y=g['cy']+((([-halfgap,halfgap] if 'ratio' in w else [-55,39])[r])*f if len(rows)>1 else 0),cap=w["letterCap"],f=f)
                x+=(w['width']+gap)*f
    @lru_cache(192)
    def sprite(self,key,color,cap,f,gain=1.):
        a=super().sprite(key,color,cap,f).copy()
        lum=np.clip(a[:,:,:3].max(axis=2)/255,0,1)
        if gain<1 and color!='base':
            core=np.clip((lum-.32)/.36,0,1)
            a[:,:,:3]*=(gain+(1-gain)*core)[:,:,None]
        from PIL import ImageColor
        tint=np.array(ImageColor.getrgb(self.s['palette'][color]))[::-1]
        glow=(blur(lum,8*f)*.36+blur(lum,25*f)*.31)*(1-lum)
        a[:,:,:3]+=gain*glow[:,:,None]*tint*(.48 if color=='base' else 1.)
        # Tight, antialiased contour confined to glyph strokes.
        radius=max(1,round(cap*f*.042))
        ink=np.clip(lum*1.32,0,1).astype('f')
        rim=cv2.dilate(ink,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(2*radius+1,)*2))
        rim=blur(rim,max(.48,radius*.52))*(1-ink)*.84
        a[:,:,3]+=(255-a[:,:,3])*rim
        # Keep the core sharp. Put the colored light above the contact shadow.
        a[:,:,:3]*=(1-.7*rim[:,:,None])
        radius=max(.65,min(cap,95)*f)
        light=blur(ink,.16*radius)*.28+blur(ink,.36*radius)*.55
        light*=np.clip(1-ink,0,1)*(.62 if color=='base' else 1.)
        light*=gain*(1-.87*rim)
        for axis,n in enumerate(light.shape):
            fade=np.clip(np.minimum(np.arange(n),np.arange(n)[::-1])/max(2,25*f),0,1)
            light*=fade[:,None] if axis==0 else fade
        a[:,:,3]+=(255-a[:,:,3])*np.minimum(light*.84,1)
        a[:,:,:3]+=light[:,:,None]*tint
        return a
    @lru_cache(128)
    def bloom(self,key,color,cap,f):
        img=self.sprite(key,color,cap,f)
        return blur(img[:,:,:3],max(1,10*f))
    def prepare(self,g):
        # Measure ink bounds relative to the original word baseline, including punctuation.
        parts=[]
        punch=g['mode'] in ('solo','burst')
        for w in g['words']:
            face=w['face'];cfg=self.faces[face];ft=font(F/cfg['file'],cfg['weight'])
            x=0;chars=[]
            for ch in w['text']:
                if not ch.isspace():
                    (l,t)=ft.getmask2(ch,anchor='ls')[1]
                    ink=ft.getmask(ch).getbbox()
                    if not ink:continue
                    l,t,r,b=l+ink[0],t+ink[1],l+ink[2],t+ink[3]
                    chars.append((ch,x+l,x+r,t,b))
                x+=ft.getlength(ch)+3*cfg['tracking']
            if not chars:continue
            left=min(a[1] for a in chars);right=max(a[2] for a in chars)
            f=w['f'];cap=w['cap'];height=cap*f
            sy=height/(-ft.getbbox('H',anchor='ls')[1])
            sx=w['width']*f/max(1,right-left)
            mid=(min(a[3] for a in chars)+max(a[4] for a in chars))/2
            for i,(ch,l,r,top,bot) in enumerate(chars):
                cx=w['x']+(l+r-left-right)*sx*.5
                cy=w['y']+((top+bot)*.5-mid)*sy
                if cfg.get('slant'):cx+=(w['y']-cy)*cfg['slant']
                parts.append((w,ch,cx,cy,i/max(1,len(chars)-1)))
        return parts

    def draw(self,frame,t):
        for i,g in enumerate(self.groups):
            cine='ratio' in g['words'][0]
            start=g['start']
            if t<start:break
            end=g['release']+210
            if i+1<len(self.groups):end=min(end,self.groups[i+1]['start']+(82 if cine else 18))
            if t>=end:continue
            cfg=g.get('fx',{})
            gain=cfg.get('glow',100)/100
            original=frame.copy() if cfg.get('mask') else None
            if 'parts' not in g:g['parts']=self.prepare(g)
            parts=g['parts'];span=end-start
            punch=g['mode'] in ('burst','solo')
            # Protect the reading interval on quick speech.
            tail=max(60,end-g['words'][-1]['startMs'])
            sweep=min(165,tail*.17)
            fade=min(145,tail*.24)
            for k,(w,ch,cx,cy,local) in enumerate(parts):
                q=k/max(1,len(parts)-1)
                if punch and (not cine or len(g["words"])==1):
                    begin=start+q*min(260,24*(len(parts)-1),span*.32)
                else:
                    begin=w['startMs']+local*min(95,16*(len(w['text'])-1),max(32,(end-w['startMs'])*.23))
                begin=min(begin,end-min(span*.38,160))
                run=end-begin
                a=min(1.,max(0.,(t-begin)/min(165*w.get('tempo',1),run*.36 if "tempo" not in w else run*.43)))
                b=min(1.,max(0.,(end-t-(1-q)*min(sweep,run*.18))/min(fade,run*.25)))
                if cfg.get('animation')=='Still':a=b=1.
                if not a or not b:continue
                a=a*a*(3-2*a);b=b*b*(3-2*b)
                v=a*b
                z=1-(1-v)*(.75 if punch else .24)+.034*4*a*(1-a)
                f=w['f'];cy+=f*w['cap']*(.14*(1-a)-.07*(1-b))
                tilt=0.;trail=0
                if cine:
                    power=w['power'];size=w['cap']*f
                    cy+=size*(.26*(1-a)-.42*(1-b))*power
                    if w['hero']:
                        cx+=(cx-w['x'])*(.055*(1-a)-.038*(1-b))*power
                        z+=.048*power*math.sin(a*math.pi)*a
                        if w['depth']:tilt=.16*power*((1-a)-.6*(1-b))
                    trail=min(13,int(size*.16*power*max(a*(1-a),b*(1-b))*4))
                img=self.sprite((w['face'],ch),w['color'],w['cap'],f,gain)
                pulse=0
                if 'pulse' in w and cfg.get('animation')!='Still':z,cx,cy,pulse=expressive.animate(w,t,z,cx,cy)
                if pulse>.045 and w.get('effect') in ('MONEY','GOLD','COLD'):
                    pulse*=.45+1.65*max(0,1-abs(local-(t-w['startMs']-65)/215)*3)
                if w.get('effect')=='BROKEN':
                    cy+=(-1 if k%2 else 1)*pulse*f*w['cap']*.1
                if w.get('effect')=='DEAD':v*=.55+.45*b
                pulse*=gain
                if cfg.get('sweep') and w.get('hero'):
                    phase=(t-w['startMs']-80)/max(160,min(480,w['endMs']-w['startMs']+80))
                    shine=max(0,1-abs(phase-local)*3.6) if phase>=0 else 0
                    if shine:
                        img=img.copy()
                        img[:,:,:3]+=np.maximum(0,255-img[:,:,:3])*np.clip(img[:,:,:3].max(2)/255,0,1)[:,:,None]*shine*.82
                if pulse>.045:
                    img=img.copy()
                    img[:,:,:3]+=self.bloom((w['face'],ch),w['color'],w['cap'],f)*(.58*pulse)
                if cine and w['depth']:
                    # Project stacked, tinted silhouettes along a receding depth axis.
                    img=img.copy()
                    depth=max(1,min(9,round(size*.068)))
                    body=img[:,:,3].copy()
                    for off in range(depth,0,-max(1,depth//3)):
                        edge=np.maximum(0,np.roll(body,(off,off//2),(0,1))-img[:,:,3])
                        img[:,:,3]+=edge
                        img[:,:,:3]+=edge[:,:,None]*np.float32([.25,.16,.09])
                if trail>=2:
                    img=cv2.blur(img,(trail|1,1) if w.get('effect') in ('FAST','RUN','SPEED') else (1,trail|1))
                sx=z if punch else z*.983
                x=cx-img.shape[1]*sx*.5;y=cy-img.shape[0]*z*.5
                l=max(0,int(x));top=max(0,int(y))
                roi=frame[top:int(y+img.shape[0]*z+2),l:int(x+img.shape[1]*sx+2)]
                if not roi.size:continue
                if abs(tilt)>.002:
                    hh,ww=img.shape[:2];d=tilt*ww*.25
                    source=np.float32([[0,0],[ww,0],[ww,hh],[0,hh]])
                    target=np.float32([[x-l+d,y-top],[x-l+ww*sx-d,y-top],[x-l+ww*sx+d,y-top+hh*z],[x-l-d,y-top+hh*z]])
                    layer=cv2.warpPerspective(img,cv2.getPerspectiveTransform(source,target),roi.shape[1::-1])
                else:layer=cv2.warpAffine(img,np.float32([[sx,0,x-l],[0,z,y-top]]),roi.shape[1::-1])
                if v<1:layer*=v
                alpha=cv2.extractChannel(layer,3)
                inv=cv2.subtract(255.,alpha)
                rgb=cv2.cvtColor(layer,cv2.COLOR_BGRA2BGR)
                base=cv2.multiply(roi,cv2.merge((inv,inv,inv)),scale=1/255,dtype=cv2.CV_32F)
                cv2.add(base,rgb,dst=roi,dtype=cv2.CV_8U)

            if original is not None:artistry.composite(frame,original)
