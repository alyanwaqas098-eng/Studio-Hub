from functools import lru_cache
from pathlib import Path
import math,re,cv2,numpy as np
from PIL import ImageFont,ImageDraw,Image
F=Path(__file__).resolve().parent.parent/'assets/fonts'
colors=dict(base='ffffff',red='ff2145',lime='35ff27',pink='f617ed',cyan='18eaff',blue='334bff',yellow='ffbf21',violet='9c43ff')
def smooth(x):
    x=max(0,min(1,x))
    return x*x*(3-2*x)
def group(words,c):
    out=[]; row=[]
    for src in words:
        w=dict(src,text=src['text'].strip().upper())
        if not w['text']:continue
        if row and (w['startMs']-row[-1]['endMs']>320 or len(row)>=7 or
                    len(' '.join(x['text'] for x in row+[w]))>30 or
                    row[-1]['text'].endswith(('.','?','!',';')) or row[-1].get('breakAfter') or
                    len(row)>=3 and row[-1]['text'].endswith(',')):
            out.append(row);row=[]
        row.append(w)
    if row:out.append(row)
    groups=[]
    for i,r in enumerate(out):
        phrase=' '.join(w['text'] for w in r)
        impact=len(phrase)<=10 or len(phrase)<=18 and phrase.endswith(('!','?')) and len(r)<=4
        n=len(r)
        def cost(k):
            a,b=[len(' '.join(w['text'] for w in part)) for part in (r[:k],r[k:])]
            return abs(a*(1 if impact else 1.08)-b)+max(0,b-14)*2+max(0,a-18)*2
        split=min(range(1,n),key=cost) if n>1 and (len(phrase)>12 or impact and len(phrase)>8) else n
        hue=('red' if re.search(r'\b(NO|STOP|DEAD|NEVER|WRONG)\b',phrase) else
             'lime' if re.search(r'\b(YES|WON|MONEY|WIN)\b',phrase) else
             ['blue','lime','pink','yellow','red','violet','cyan'][i%7])
        start=max(0,r[0]['startMs']-68)
        end=min(max(start+410,r[-1]['endMs']+165),out[i+1][0]['startMs']-48 if i+1<len(out) else 1e12)
        groups.append((start,max(start+90,end),[r[:split],r[split:]] if split<n else [r],impact,hue))
    return groups

@lru_cache(12)
def font(face,impact):
    from type_v2 import EXTRA
    if face in EXTRA:
        name,weight,_,_=EXTRA[face]
        f=ImageFont.truetype(str(F/(name+'.ttf')),144)
        if weight:f.set_variation_by_axes([weight])
        return f
    f=ImageFont.truetype(str(F/('LeagueSpartan.ttf' if face=='main' else 'Outfit.ttf')),144)
    f.set_variation_by_axes([880 if impact else 780])
    return f

@lru_cache(550)
def glyph(ch,face,impact):
    f=font(face,impact)
    cap=f.getbbox('H',anchor='ls')
    h=-cap[1]
    l,t,r,b=f.getbbox(ch,anchor='ls')
    im=Image.new('L',(max(1,r-l+8),max(1,b-t+8)))
    ImageDraw.Draw(im).text((4-l,4-t),ch,255,font=f,anchor='ls',stroke_width=1 if impact else 0)
    mask=np.array(im)
    x,y,w,hh=cv2.boundingRect(mask)
    if not w:return np.zeros((1,1),np.uint8),.3,0,0
    return mask[y:y+hh,x:x+w],w/h,hh/h,1+(y+t-4)/h

class Titles:
    def __init__(self,W,H,s,c,groups):
        self.W=W;self.H=H;self.groups=groups
        self.u=min(W,H);self.idx=None
    def build(self,g):
        start,end,rows,impact,hue=g
        self.letters=[]
        for j,row in enumerate(rows):
            size=self.u*(.058 if impact else .048 if not j else .066)
            data=[];x=0
            for wi,w in enumerate(row):
                face=w.get('face') or ('main' if impact else 'italic' if hue=='red' else 'wide')
                col=np.array(bytes_to_bgr(colors.get(w.get('color'),colors[hue])),np.float32)
                if wi:x+=.29
                for ch in w['text']:
                    mask,a,b,y=glyph(ch,face,impact)
                    a*=.99 if impact else 1.01
                    data.append((mask,x+a/2,a,b,y,w,col,face=='italic'))
                    x+=a+(.245 if impact else .205)
            x-=.19
            size=min(size,self.W*.9/max(.1,x))
            cy=self.H*getattr(self,"anchor",.5)+self.u*((-.031 if not j else .039) if len(rows)>1 else (.029 if impact else -.025))
            span=end-start
            first=min(row[0]['startMs']-68,start+span*.36) if j else start
            for k,(mask,mid,a,b,y,w,col,it) in enumerate(data):
                q=k/max(1,len(data)-1)
                delay=min(span*.39,first-start+q*min(290,len(data)*29,span*.32))
                delay=max(delay,min(span*.51,w['startMs']-start-140))
                self.letters.append((mask,self.W/2+(mid-x/2)*size,cy,size,a,b,y,col,it,delay,q,j))
    def draw(self,frame,t):
        for idx,g in enumerate(self.groups):
            if g[0]>t:return
            if t<g[1]:break
        else:return
        if idx!=self.idx:self.build(g);self.idx=idx
        start,end,rows,impact,hue=g
        u=self.u;dt=t-start;left=end-t;span=end-start
        h=min(self.H//2,max(2,round(u*.18)))
        base=self.H//2-h
        roi=frame[base:base+2*h]
        layer=np.zeros_like(roi)
        alpha=np.zeros(roi.shape[:2],np.uint8)
        for mask,x,cy,size,a,b,y,col,it,delay,q,j in self.letters:
            enter=smooth((dt-delay)/min(148,span*.17))
            leave=smooth((left-min(240,.18*span)*(1-q)*(.53 if j else 1))/min(152,.16*span))
            vis=enter*leave
            if vis<.003:continue
            z=(.23+.77*vis if impact else .94+.06*vis)*(1+.027*math.sin(math.pi*enter))
            sw=max(1,a*size*z);sh=max(1,b*size*z)
            xx=x-sw/2
            yy=cy-base+(y-.5)*size*z+(1-enter)*size*.12
            l=max(0,int(xx-sw*.2)-1);r=min(self.W,int(xx+sw*1.25)+2)
            top=max(0,int(yy)-1);bot=min(2*h,int(yy+sh)+2)
            if l>=r or top>=bot:continue
            skew=.19 if it else 0
            mat=np.float32([[sw/mask.shape[1],-skew*sh/mask.shape[0],xx-l+skew*sh*.5],[0,sh/mask.shape[0],yy-top]])
            m=cv2.warpAffine(mask,mat,(r-l,bot-top))
            if vis<.999:m=cv2.convertScaleAbs(m,alpha=vis)
            shine=.31+.28*math.cos(5.7*q-dt*.0036+j*1.5)
            rgb=col+(255-col)*shine
            box=np.s_[top:bot,l:r]
            np.maximum(alpha[box],m,out=alpha[box])
            np.maximum(layer[box],cv2.merge([cv2.convertScaleAbs(m,alpha=float(v)/255) for v in rgb]),out=layer[box])
        small=(max(1,round(self.W*330/u)),max(1,round(h*660/u)))
        def down(im):return cv2.resize(im,small,interpolation=cv2.INTER_AREA)
        def blur(im,r):return cv2.resize(cv2.GaussianBlur(im,(0,0),r),(self.W,2*h))
        core=down(layer)
        shadow=blur(down(alpha),10)
        dark=cv2.convertScaleAbs(shadow,alpha=2.4)
        dark=np.minimum(dark,188)
        dark=cv2.add(dark,cv2.convertScaleAbs(blur(down(alpha),2),alpha=.54))
        bg=cv2.multiply(roi,cv2.cvtColor(255-dark,cv2.COLOR_GRAY2BGR),scale=1/255)
        bloom=cv2.addWeighted(blur(core,2.6),.57,blur(core,9),1.24,0)
        bg=cv2.add(bg,bloom)
        roi[:]=cv2.add(layer,cv2.multiply(bg,cv2.cvtColor(255-alpha,cv2.COLOR_GRAY2BGR),scale=1/255))
def bytes_to_bgr(h):return list(bytes.fromhex(h))[::-1]
