from pathlib import Path
import sys,os,shutil,subprocess as sp,json,hashlib,tempfile,threading
import numpy as np,cv2
import media,type_v2,artistry
from fractions import Fraction
ROOT=Path(__file__).resolve().parent
OUT=Path.home()/'Videos'/'Studio Hub'
os.environ['HF_HUB_OFFLINE']='1'
BASE=ROOT.parent
os.environ['PATH']=str(BASE/'Tools')+os.pathsep+os.environ.get('PATH','')
os.environ['HF_HOME']=str(ROOT/'cache'/'hf')
os.environ['HF_HUB_DISABLE_TELEMETRY']='1'
if sys.platform=='win32':
    class Hidden(sp.Popen):
        def __init__(self,*args,**kw):
            kw.setdefault('creationflags',sp.CREATE_NO_WINDOW)
            super().__init__(*args,**kw)
    sp.Popen=Hidden
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
class Project:
    def __init__(self,src,notify=print,preset=0,position=None,options=None):
        self.preset=preset
        self.src=Path(src).resolve(strict=True)
        self.cfg=read(ROOT/'presets/style.json')
        self.cfg['transcription']['model']=str(BASE/'Model')
        self.cfg['captions']['font']=str(BASE/'assets/fonts/LeagueSpartan.ttf')
        self.style=read(ROOT/'presets/caption-spec.json')['candidate']
        notify('Reading video…')
        m=media.probe(self.src)
        v=next((s for s in m['streams'] if s['codec_type']=='video' and not s.get('disposition',{}).get('attached_pic')),None)
        a=next((s for s in m['streams'] if s['codec_type']=='audio'),None)
        if not v or not a:raise ValueError('Choose a video with a spoken audio track.')
        self.duration=float(v.get('duration') or m['format']['duration'])
        self.delay=float(a.get('start_time',0))-float(v.get('start_time',0))
        self.audio=a['codec_name']
        self.w,self.h=v['width'],v['height']
        sar=v.get('sample_aspect_ratio')
        if sar and sar not in ['0:1','N/A']:self.w=round(self.w*float(Fraction(sar.replace(':','/'))))
        if any(abs(d.get('rotation',0))%180==90 for d in v.get('side_data_list',[])):self.w,self.h=self.h,self.w
        self.w+=self.w%2;self.h+=self.h%2
        self.filter=f'scale={self.w}:{self.h}:flags=lanczos,setsar=1'
        if v.get('color_transfer') in ['smpte2084','arib-std-b67']:
            self.filter='zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable,zscale=t=bt709:m=bt709:r=tv,format=yuv420p,'+self.filter
        with self.src.open('rb') as f:key=hashlib.file_digest(f,'sha256').hexdigest()
        self.folder=ROOT/'cache'/key
        self.folder.mkdir(exist_ok=True,parents=True)
        self.saved=self.folder/'studio-v2.json'
        if self.saved.exists():
            self.words=read(self.saved)
        else:
            notify('Transcribing speech locally…')
            wav=media.extract(self.src,self.folder,self.delay)
            self.words=media.words(wav,self.cfg['transcription'],self.folder)
            data=np.frombuffer(sp.check_output(media.ff('-i',wav,'-ac',1,'-ar',16000,'-f','f32le','-')),'<f4')
            levels=[media.db(media.rms(data[w['startMs']*16:w['endMs']*16])) for w in self.words]
            if levels:
                median=np.median(levels)
                for w,l in zip(self.words,levels):w['energy']=float(np.clip((l-median)/4,-1,2))
        if not self.words:raise ValueError('No speech detected. Try a clip with clearer dialogue.')
        self.position=position
        notify('Preparing playback…')
        self.movie=self.folder/'playback60.mp4'
        self.wav=self.folder/'playback.wav'
        k=min(1,900/self.w,760/self.h)
        self.pw,self.ph=max(2,round(self.w*k/2)*2),max(2,round(self.h*k/2)*2)
        if not self.movie.exists() or not self.wav.exists():
            sound=media.extract(self.src,self.folder,self.delay)
            tmp=self.folder/'building.mp4'
            sp.run(media.ff('-y','-i',self.src,'-an','-vf','setpts=PTS-STARTPTS,fps=60,'+self.filter+f',scale={self.pw}:{self.ph}:flags=bilinear','-c:v','libx264','-preset','ultrafast','-crf',14,'-pix_fmt','yuv420p',tmp),check=True)
            sp.run(media.ff('-y','-i',sound,'-ac','2','-ar','44100','-c:a','pcm_s16le',self.wav),check=True)
            tmp.replace(self.movie)
        import expressive
        self.stresses=expressive.speech(self.wav,self.words)
        self.options={**artistry.DEFAULT,**(options or {})}
        self.editfile=self.folder/'caption-choices.json'
        self.edits=read(self.editfile) if self.editfile.exists() else {}
        self.samples=expressive.scan(self,notify)
        self.layout()
        self.capture=cv2.VideoCapture(str(self.movie))
        if not self.capture.isOpened():raise ValueError('Could not open playback copy')
        self.cursor=-1
    def frame(self,t):
        index=max(0,min(round(t*60),int(self.capture.get(cv2.CAP_PROP_FRAME_COUNT))-1))
        if self.cursor!=index:
            gap=index-self.cursor
            if 1<gap<=45:
                for _ in range(gap-1):
                    if not self.capture.grab():raise ValueError('Unable to advance preview')
            elif gap!=1:self.capture.set(cv2.CAP_PROP_POS_FRAMES,index)
            ok,f=self.capture.read()
            if not ok:raise ValueError('Unable to read preview frame')
            self.cursor=index
            self.still=f
        frame=self.still.copy()
        self.small.draw(frame,t*1000)
        return frame
    def layout(self):
        c=self.cfg['captions']
        import jj_glow
        engine=jj_glow if self.preset==2 else type_v2
        import expressive
        source=artistry.prepare(self.words,self.options) if self.preset==0 else self.words
        self.groups=engine.group([dict(w,spoken=w["startMs"],lockedFace=bool(w.get('face'))) for w in source],c)
        if self.preset==0:
            expressive.direct(self.groups,self.stresses)
            artistry.configure(self)
        if not self.groups:raise ValueError('No caption words available.')
        self.titles=engine.Titles(self.w,self.h,self.style,c,self.groups)
        if self.preset==0:expressive.position(self.groups,self.samples,self.w,self.h)
        import copy
        self.small=engine.Titles(getattr(self,'pw',max(2,round(self.w*min(1,900/self.w,760/self.h)/2)*2)),getattr(self,'ph',max(2,round(self.h*min(1,900/self.w,760/self.h)/2)*2)),self.style,c,copy.deepcopy(self.groups))
        self.move(self.position)
    def move(self,position):
        self.position=position
        for renderer in (self.titles,self.small):
            if self.preset==2:
                renderer.anchor=position if position is not None else .5
                renderer.idx=None
                continue
            for g in renderer.groups:
                cfg=g.get('fx',{})
                y=renderer.H*cfg.get('y',position if position is not None else cfg.get('speakerY',g.get('autoY',.5)))
                delta=y-g['cy'];g['cy']=y
                if delta:
                    for w in g['words']:w['y']+=delta
                    g.pop('parts',None)
    def save(self):
        temp=self.saved.with_suffix('.tmp')
        temp.write_text(json.dumps(self.words,ensure_ascii=False),encoding='utf-8')
        temp.replace(self.saved)
    def preview(self,t):
        buf=sp.check_output(media.ff('-ss',min(t/1000,max(0,self.duration-.12)),'-i',self.src,'-vf',self.filter,'-frames:v',1,'-pix_fmt','bgr24','-f','rawvideo','-'))
        b=np.frombuffer(buf,np.uint8).reshape(self.h,self.w,3).copy()
        self.titles.draw(b,t)
        return b
    def export(self,out,notify=print,stop=None,live=None):
        out=Path(out)
        if out.exists() or out.resolve()==self.src:raise ValueError('Choose an unused output filename.')
        out.parent.mkdir(exist_ok=True,parents=True)
        notify('Preparing captions…')
        fps=60
        with tempfile.TemporaryDirectory(dir=out.parent,prefix='.caption-') as tmp:
            dest=Path(tmp)/'captioned.mp4'
            log=Path(tmp)/'render.log'
            audio=['-c:a','copy'] if self.audio=='aac' else ['-c:a','aac','-b:a','224k']
            with log.open('wb') as err:
                dec=sp.Popen(media.ff('-i',self.src,'-an','-vf','setpts=PTS-STARTPTS,fps=60,'+self.filter,'-pix_fmt','bgr24','-f','rawvideo','-'),stdout=sp.PIPE,stderr=err)
                enc=None
                try:
                    enc=sp.Popen(media.ff('-f','rawvideo','-pix_fmt','bgr24','-s',f'{self.w}x{self.h}','-r',fps,'-i','-','-i',self.src,'-map','0:v','-map','1:a:0','-c:v','libx264','-preset','veryfast','-crf',15,'-vf','scale=out_color_matrix=bt709,setsar=1','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-pix_fmt','yuv420p',*audio,'-movflags','+faststart',dest),stdin=sp.PIPE,stderr=err)
                    i=0
                    while True:
                        if stop and stop.is_set():raise InterruptedError('Export cancelled')
                        data=dec.stdout.read(self.w*self.h*3)
                        if not data:break
                        b=np.frombuffer(data,np.uint8).reshape(self.h,self.w,3).copy()
                        self.titles.draw(b,i*1000/fps)
                        if live and i%5==0:
                            live(i/fps,cv2.resize(b,(self.pw,self.ph),interpolation=cv2.INTER_AREA))
                        enc.stdin.write(b);i+=1
                        if i%15==0:notify(min(99,int(i*100/(fps*self.duration))))
                    enc.stdin.close()
                    if dec.wait() or enc.wait() or not i:raise ValueError(log.read_text(errors='replace')[-600:] or 'Encoding failed')
                finally:
                    for p in [dec,enc]:
                        if p and p.poll() is None:p.kill();p.wait()
            notify('Checking exported MP4…')
            streams=media.probe(dest)['streams']
            if len(streams)<2 or abs(float(streams[0]['duration'])-self.duration)>.15:raise ValueError('Export did not pass duration and stream checks.')
            sp.run(media.ff('-xerror','-i',dest,'-f','null','-'),check=True)
            if stop and stop.is_set():raise InterruptedError('Export cancelled')
            dest.rename(out)
        return out

