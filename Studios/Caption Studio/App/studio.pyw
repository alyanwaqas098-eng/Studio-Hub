import sys,os,ctypes,time,json,queue,threading,traceback
from pathlib import Path
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
sys.path.insert(0,str(Path(__file__).resolve().parent))
from tkinterdnd2 import TkinterDnD,DND_FILES
from PIL import Image,ImageTk
from studio_core import Project,ROOT,OUT
import cv2,numpy as np
root=TkinterDnD.Tk()
root.title('Caption Studio')
root.iconbitmap(str(ROOT/'Studio.ico'))
root.geometry(f'{min(root.winfo_screenwidth()-50,1160)}x{min(root.winfo_screenheight()-100,790)}')
root.minsize(860,590)
bg='#1b1c1f';ink='#f1f3f5';dim='#b9c2ce';purple='#99dbb1';pale='#384e42';white='#222325';dark='#101113'
root.configure(bg=bg)
root.option_add('*Font','{Segoe UI} 10')
prefs=ROOT/'settings.json'
try:settings=json.loads(prefs.read_text(encoding='utf8'))
except Exception:settings={}
def box(parent,side='top',fill='x',expand=False,color=None,**kw):
    f=tk.Frame(parent,bg=color or parent['bg']);f.pack(side=side,fill=fill,expand=expand,**kw);return f
def label(p,text,size=10,color=ink,bold=False,**kw):
    return tk.Label(p,text=text,bg=p['bg'],fg=color,font=('Segoe UI',size,'bold' if bold else 'normal'),**kw)
def pill(c,x,y,r,b,rad,col):
    c.create_polygon(x+rad,y,r-rad,y,r,y,r,y+rad,r,b-rad,r,b,r-rad,b,x+rad,b,x,b,x,b-rad,x,y+rad,x,y,fill=col,smooth=True,splinesteps=24)
from PIL import ImageDraw,ImageFilter,ImageColor
from functools import lru_cache
def acrylic_title(win):
    try:
        win.update_idletasks()
        dwm=ctypes.windll.dwmapi.DwmSetWindowAttribute
        hwnd=ctypes.c_void_p(ctypes.windll.user32.GetParent(win.winfo_id()))
        for attr,value in [(20,1),(33,2),(38,3),(35,0xFFFFFFFE)]:
            dwm(hwnd,attr,ctypes.byref(ctypes.c_int(value)),4)
    except (AttributeError,OSError):pass

@lru_cache(128)
def glass_key(w,h,back,kind,active,hot,down,focus):
    S=3
    W,H=S*w,S*h
    panel=Image.new('RGB',(W,H),back)
    color,edge=('#393b40','#494c52')
    if kind=='player':color=edge=back
    if kind=='solid':color,edge='#96d7ad','#a3e1b8'
    if kind=='stop':color,edge='#5d3439','#7a4449'
    if hot:color=('#adeac1' if kind=='solid' else '#484b51')
    if down:color=('#80bd98' if kind=='solid' else '#303136')
    if not active and kind=='player':color=edge=back
    elif not active:color,edge='#303237','#34363b'
    ImageDraw.Draw(panel).rounded_rectangle((2*S,3*S,W-2*S,H-4*S),6*S,color,outline=purple if focus else edge,width=S)
    return ImageTk.PhotoImage(panel.resize((w,h),Image.Resampling.LANCZOS))

@lru_cache(2)
def idle_panel(w,h):
    im=Image.new('RGBA',(w,h),'#101113')
    ImageDraw.Draw(im).rounded_rectangle((w//2-24,h//2-46,w//2+24,h//2-12),6,outline=purple,width=2)
    ImageDraw.Draw(im).polygon([(w//2-4,h//2-36),(w//2+7,h//2-29),(w//2-4,h//2-22)],fill=purple)
    return ImageTk.PhotoImage(im)
class Button(tk.Canvas):
    def __init__(self,parent,text,fn,width=110,kind='light'):
        super().__init__(parent,bg=parent['bg'],width=width,height=41,highlightthickness=0,takefocus=True)
        self.title=text;self.fn=fn;self.kind=kind;self.active=True;self.hot=False;self.down=False
        for ev in ['<Configure>','<FocusIn>','<FocusOut>']: self.bind(ev,self.draw)
        self.bind('<Enter>',lambda e:self.state(True,False));self.bind('<Leave>',lambda e:self.state(False,False))
        self.bind('<ButtonPress-1>',lambda e:self.state(True,True))
        self.bind('<ButtonRelease-1>',self.fire)
        self.bind('<Return>',lambda e:self.fn() if self.active else None)
    def fire(self,e):
        fire=self.down and self.active;self.state(self.hot,False)
        if fire:self.fn()
    def state(self,h,d):self.hot=h;self.down=d;self.draw()
    def enable(self,a):self.active=a;self.draw()
    def draw(self,*_):
        self.delete('all');w=self.winfo_width();h=self.winfo_height()
        if w<10 or h<10:return
        self.configure(cursor='hand2' if self.active else 'arrow')
        self.glass=glass_key(w,h,self['bg'],self.kind,self.active,self.hot,self.down,self.tk.call('focus')==str(self))
        self.create_image(0,0,anchor='nw',image=self.glass)
        fg={'solid':'#10271b','stop':'#ffe4e2'}.get(self.kind,ink) if self.active else '#92989f'
        self.create_text(w/2,h/2-1,text=self.title,fill=fg,font=('Segoe MDL2 Assets',12) if self.title in ('\ue7a7','\ue7a6') else ('Segoe UI',10,'bold' if self.kind=='solid' else 'normal'))
def button(parent,text,fn,width=110,kind='light',side='left'):
    b=Button(parent,text,fn,width,kind);b.pack(side=side,padx=2);return b
def clock(t):return f'{int(t//60):02}:{int(t%60):02}.{int(t*10)%10}'
style=ttk.Style();style.theme_use('clam')
root.option_add('*Listbox.background',white)
root.option_add('*Listbox.foreground',ink)
root.option_add('*Listbox.selectBackground',pale)
root.option_add('*Listbox.selectForeground',ink)
root.option_add('*Checkbutton.foreground',ink)
root.option_add('*Checkbutton.activeForeground',ink)
root.option_add('*Checkbutton.selectColor',pale)
root.option_add('*Checkbutton.activeBackground',white)
style.configure('.',background=white,foreground=ink,lightcolor=white,darkcolor=white,bordercolor='#494c54')
style.map('Treeview.Heading',background=[('active','#373c43')])

style.configure('Horizontal.TScale',background=white,troughcolor='#404347',bordercolor='#494b51',lightcolor=white,darkcolor='#659878')
style.configure('Treeview',background=white,fieldbackground=white,foreground=ink,rowheight=38,borderwidth=0,font=('Segoe UI',10))
style.map('Treeview',background=[('selected',pale)],foreground=[('selected',ink)])
style.configure('Treeview.Heading',background='#31353b',foreground=dim,borderwidth=0,relief='flat',padding=5,font=('Segoe UI',9,'bold'))
style.configure('TCombobox',fieldbackground=white,bordercolor='#45494f',arrowcolor=purple,padding=5)
style.map('TCombobox',fieldbackground=[('readonly',white)],foreground=[('readonly',ink)])
style.configure('Horizontal.TProgressbar',background=purple,troughcolor='#35383f',borderwidth=0)
style.configure('Vertical.TScrollbar',background='#54585e',troughcolor=white,borderwidth=0,arrowsize=12)
settings['emotionPreset']=0
bar=box(root,ipady=4)
choose=button(bar,'Open video',lambda:browse(),122,'player')
history=[];future=[]
def update_history():
    undo.enable(bool(history) and not busy)
    redo.enable(bool(future) and not busy)
def restore_edit(source,target):
    if busy or not project or not source:return
    pause()
    idx,data=source[-1]
    w=project.words[idx];prior=w.copy()
    try:
        w.clear();w.update(data);project.layout();project.save()
    except Exception as e:
        w.clear();w.update(prior);project.layout();messagebox.showerror('Caption',str(e));return
    target.append((idx,prior));source.pop()
    tree.item(str(idx),values=values(w));tree.selection_set(str(idx));tree.see(str(idx))
    tab(0);update_history();change()
redo=button(bar,'\ue7a6',lambda:restore_edit(future,history),42,'player','right')
undo=button(bar,'\ue7a7',lambda:restore_edit(history,future),42,'player','right')
name=label(bar,'',10,dim);name.pack(side='left',padx=14)
box(root,color='#404143',ipady=1)
base=box(root,fill='both',expand=True)
right=tk.Frame(base,bg=white,width=392);right.pack(side='right',fill='y');right.pack_propagate(False)
foot=box(right,'bottom',padx=18,pady=(6,15))
box(foot,color='#48494b',ipady=1)
line=box(foot,pady=(5,0))
label(line,'Save MP4 to',10,ink,True).pack(side='left')
openbtn=button(line,'Open folder',lambda:folder(),104,'player','right')
line=box(foot)
pick=button(line,'Browse…',lambda:selectdir(),90,'light','right')
path=tk.StringVar(value=settings.get('folder',str(OUT)))
entry=tk.Entry(line,textvariable=path,relief='flat',highlightthickness=1,highlightbackground='#595a5c',highlightcolor=purple,bg=bg,fg=ink,insertbackground=purple)
entry.bind('<FocusIn>',lambda e:entry.xview_moveto(1))
entry.pack(side='left',fill='x',expand=True,ipady=7,padx=(0,6))
export=Button(foot,'Export MP4',lambda:render(),135,'solid')
export.pack(fill='x',pady=(10,0),ipady=4)
tabs=box(right,padx=14,pady=(10,0))
pages=[tk.Frame(right,bg=white) for _ in range(2)]
buttons=[]
def tab(i):
    for j,p in enumerate(pages):
        p.pack_forget()
        buttons[j].config(fg=ink if i==j else dim)
        marks[j].config(bg=purple if i==j else white)
    pages[i].pack(fill='both',expand=True)
marks=[]
for i,t in enumerate(['Transcript','Style']):
    holder=box(tabs,'left','y')
    b=tk.Button(holder,text=t,command=lambda i=i:tab(i),bg=white,activebackground=white,activeforeground=ink,relief='flat',bd=0,padx=12,pady=7,font=('Segoe UI',11,'bold'),cursor='hand2')
    b.pack();buttons.append(b);marks.append(box(holder,ipady=2))
tab(0)
player=box(base,'left','both',True,bg)
statebar=box(player,'bottom',padx=12,pady=3)
cancel=button(statebar,'Cancel',lambda:request_cancel(),88,'stop','right')
progress=ttk.Progressbar(statebar,length=100,maximum=100)
status=label(statebar,'Ready',9,dim,anchor='w')
status.pack(side='left',fill='x',expand=True)
transport=box(player,'bottom',padx=10)
timer=label(transport,'00:00.0   /   00:00.0',9,dim);timer.pack(side='left')
mute=button(transport,'Sound on',lambda:sound_toggle(),89,'player','right')
cluster=tk.Frame(transport,bg=bg);cluster.place(relx=.53,rely=.5,anchor='center')
transport.config(height=43);transport.pack_propagate(False)
restart=button(cluster,'↺',lambda:seek(0),42,'player')
playbtn=button(cluster,'▶  Play',lambda:toggle(),86,'player')
forward=button(cluster,'+5s',lambda:seek(pos+5),48,'player')
timeline=tk.Canvas(player,height=25,highlightthickness=0,bg=bg,cursor='hand2');timeline.pack(side='bottom',fill='x',padx=15)
canvas=tk.Canvas(player,bg=dark,highlightthickness=0,cursor='hand2');canvas.pack(fill='both',expand=True)
label(pages[1],'Caption position',11,ink,True).pack(anchor='w',padx=16,pady=(22,4))
positionbar=box(pages[1],padx=14,pady=(8,0))
heightvar=tk.DoubleVar(value=settings.get('heightPct',50))
automatic=tk.BooleanVar(value=settings.get('autoPosition',True))
def height_choice():
    return None if automatic.get() else heightvar.get()/100
def position_update(sliding=False):
    if busy:return
    if sliding:automatic.set(False)
    heightlabel.config(text='Height   '+('Auto' if automatic.get() else str(round(heightvar.get()))+'%'))
    if project:
        project.move(height_choice())
        if not playing:display(project.frame(pos))
    settings.update(heightPct=heightvar.get(),autoPosition=automatic.get())
    prefs.write_text(json.dumps(settings,indent=2),encoding='utf8')
heightlabel=label(positionbar,'Height   '+('Auto' if automatic.get() else str(round(heightvar.get()))+'%'),10,ink,True)
heightlabel.pack(side='left')
autobtn=tk.Checkbutton(positionbar,text='Auto',bg=white,variable=automatic,command=position_update,indicatoron=False,relief="flat",selectcolor=pale,padx=10,pady=4,fg=ink)
autobtn.pack(side='right')
heightbar=ttk.Scale(positionbar,from_=15,to=85,variable=heightvar,command=lambda v:position_update(True))
heightbar.pack(side='left',fill='x',expand=True,padx=8)
header=box(pages[1],padx=14,pady=14)
count=label(pages[0],'0 words',9,dim);count.pack(anchor='w',padx=18,pady=8)
editor=box(pages[0],'bottom',padx=16,pady=6)
wordlabel=label(editor,'Edit word',10,ink,True)
wordlabel.pack(anchor='w')
word=tk.Entry(editor,insertbackground=ink,bg='#303339',fg=ink,highlightbackground='#474b51',highlightcolor=purple,highlightthickness=1,relief='flat',font=('Segoe UI',11))
word.pack(fill='x',ipady=6,pady=(4,8))
row=box(editor)
applybtn=button(row,'Apply',lambda:apply(),79,'solid','right')
def combo(values):
    c=ttk.Combobox(row,values=values,state='readonly',width=10);c.current(0);c.pack(side='left',padx=(0,5));return c
face=combo(['Auto font','Main','Wide','Italic','Anton','Bangers','Lilita','Russo','Barlow','Archivo','Montserrat','Brush','Script','Serif','Hand','Stencil','Racing','Bebas','Pacifico','Cinzel','Slab','Concert','Teko','Neon','Titan','Varsity','Patua','Kaushan','Fugaz'])
color=combo(['Auto color','White','Lime','Yellow','Red','Cyan','Pink'])
table=box(pages[0],fill='both',expand=True,padx=10)
tree=ttk.Treeview(table,show='',displaycolumns=('time','word'),columns=('time','word','color'),selectmode='browse')
for key,txt,width in [('time','Time',79),('word','Word',163),('color','Color',76)]:
    tree.heading(key,text=txt,anchor='w');tree.column(key,width=width,anchor='w')
scroll=ttk.Scrollbar(table,command=tree.yview);scroll.pack(side='right',fill='y')
tree.config(yscrollcommand=scroll.set);tree.pack(fill='both',expand=True)
empty=label(table,'Your words will appear here.',10,dim);empty.place(relx=.5,rely=.5,anchor='center')
project=selected=last=photo=None
busy=playing=muted=False
pos=zero=0.;stop=threading.Event();q=queue.Queue();latest=queue.Queue(maxsize=1)
import wave
class PreviewAudio:
    mm=ctypes.windll.winmm
    class Header(ctypes.Structure):
        _fields_=[('data',ctypes.c_void_p),('length',ctypes.c_uint32),('recorded',ctypes.c_uint32),('user',ctypes.c_size_t),('flags',ctypes.c_uint32),('loops',ctypes.c_uint32),('next',ctypes.c_void_p),('reserved',ctypes.c_size_t)]
    def __init__(self):
        self.handle=ctypes.c_void_p()
        self.header=None
        self.path=None
    def stop(self):
        if self.handle.value:
            self.mm.waveOutReset(self.handle)
            if self.header is not None:
                self.mm.waveOutUnprepareHeader(self.handle,ctypes.byref(self.header),ctypes.sizeof(self.header))
            self.mm.waveOutClose(self.handle)
            self.handle=ctypes.c_void_p()
            self.header=self.buffer=None
    def play(self,t):
        import struct
        self.stop()
        try:
            with wave.open(str(self.path),'rb') as f:
                rate=f.getframerate();ch=f.getnchannels();size=f.getsampwidth();block=ch*size
                if t*rate>=f.getnframes():return 0
                f.setpos(int(t*rate))
                data=f.readframes(f.getnframes()-f.tell())
            fmt=struct.pack('<HHIIHHH',1,ch,rate,rate*block,block,size*8,0)
            self.buffer=data
            h=self.Header(ctypes.cast(ctypes.c_char_p(data),ctypes.c_void_p),len(data))
            err=self.mm.waveOutOpen(ctypes.byref(self.handle),-1,fmt,0,0,0)
            if not err:err=self.mm.waveOutPrepareHeader(self.handle,ctypes.byref(h),ctypes.sizeof(h))
            if not err:
                self.header=h
                err=self.mm.waveOutWrite(self.handle,ctypes.byref(h),ctypes.sizeof(h))
            if err:self.stop()
            return err
        except Exception:
            self.stop()
            return -1
sound=PreviewAudio()
def paint(*_):
    global photo
    w,h=canvas.winfo_width(),canvas.winfo_height()
    if min(w,h)<5:return
    canvas.delete('all')
    if last is None:
        x=w/2;y=h/2
        if w<80 or h<80:return
        canvas.frost=idle_panel(w,h)
        canvas.create_image(0,0,anchor='nw',image=canvas.frost)
        canvas.create_text(x,y+26,text='Drop a video here' if not busy else 'Preparing your clip…',font=('Segoe UI',18,'bold'),fill=ink)
        canvas.create_text(x,y+61,text='or click to browse your files' if not busy else 'Transcription runs on this computer',fill=dim)
    else:
        canvas.create_rectangle(0,0,w,h,fill='#101113',outline='')
        k=min(w/last.width,h/last.height)
        im=Image.fromarray(cv2.resize(np.asarray(last),(max(1,int(last.width*k)),max(1,int(last.height*k))),interpolation=cv2.INTER_LINEAR))
        photo=ImageTk.PhotoImage(im);canvas.create_image(w/2,h/2,image=photo)
def meter(*_):
    length=project.duration if project else 0
    w=timeline.winfo_width();x=8+(w-16)*min(1,pos/max(.001,length))
    timeline.delete('all');timeline.create_line(8,12,w-8,12,width=4,fill='#424953')
    timeline.create_line(8,12,x,12,width=4,fill='#96d7ad');timeline.create_oval(x-6,6,x+6,18,fill=purple,outline='')
    timer.config(text=clock(pos)+'   /   '+clock(length))
def display(f):
    global last
    if last is None:root.attributes('-alpha',1.0)
    last=Image.fromarray(cv2.cvtColor(f,cv2.COLOR_BGR2RGB));paint();meter()
def pause():
    global playing
    playing=False;sound.stop();playbtn.title='▶  Play';playbtn.draw()
def seek(t):
    global pos
    if busy or not project:return
    pause();pos=max(0,min(project.duration,t));display(project.frame(pos))
def toggle():
    global playing,zero,pos
    if busy or not project:return
    if playing:pause();return
    if pos>=project.duration-.04:pos=0
    if not muted and sound.play(pos):status.config(text='Audio unavailable  •  Previewing silently')
    zero=time.perf_counter()-pos;playing=True;playbtn.title='Ⅱ  Pause';playbtn.draw()
def sound_toggle():
    global muted
    resume=playing;pause();muted=not muted;mute.title='Muted' if muted else 'Sound on';mute.draw()
    if resume:toggle()
def slide(e):
    if project:seek((e.x-8)/max(1,timeline.winfo_width()-16)*project.duration)
def directory():
    v=path.get().strip().strip('"')
    d=Path(os.path.expandvars(v)).expanduser()
    if not v or not d.is_absolute():raise ValueError('Enter a full folder path or choose Browse.')
    d.mkdir(parents=True,exist_ok=True)
    if not d.is_dir():raise ValueError('Choose a folder.')
    settings['folder']=str(d);path.set(str(d))
    prefs.write_text(json.dumps(settings,indent=2),encoding='utf8')
    return d
def checked():
    try:return directory()
    except Exception as exc:messagebox.showerror('Save folder',str(exc));return None
def selectdir():
    d=filedialog.askdirectory(title='Choose the destination for future exports',initialdir=settings.get('folder',str(Path.home())))
    if d:
        path.set(d)
        if checked():status.config(text='Export folder saved')
def folder():
    d=checked()
    if d:os.startfile(d)
def values(w):
    return (clock(w['startMs']/1000),w['text'],{'base':'White'}.get(w.get('color'),w.get('color','auto').title()))
def show_face(w):
    fontname=next((v['face'] for g in project.groups for v in g['words'] if v['startMs']==max(0,w['startMs']-project.cfg['captions']['leadMs'])),None) if project.preset!=2 else None
    wordlabel.config(text='Edit word' + ('   /   '+fontname.title() if fontname else ''))
def change(*_):
    global selected
    if busy or not project or not tree.selection():return
    selected=int(tree.selection()[0]);w=project.words[selected]
    word.delete(0,'end');word.insert(0,w['text'])
    show_face(w)
    face.set(w.get('face','auto font').title() if w.get('face') else 'Auto font')
    color.set(values(w)[2] if 'color' in w else 'Auto color')
    seek((w['startMs']+min(165,max(65,w['endMs']-w['startMs'])))/1000)
def apply(*_):
    if busy or selected is None:return True
    if not word.get().strip():
        status.config(text='Enter a word to continue');return False
    pause();w=project.words[selected];old=w.copy()
    try:
        w['text']=word.get().strip()
        for k,field in [('face',face),('color',color)]:
            val=field.get().lower()
            if val.startswith('auto'):w.pop(k,None)
            else:w[k]='base' if val=='white' else val
        if old!=w:
            project.layout();project.save()
            history.append((selected,old));future.clear();update_history()
            tree.item(str(selected),values=values(w));change()
        status.config(text='Caption saved')
        return True
    except Exception as exc:
        w.clear();w.update(old);project.layout();messagebox.showerror('Caption',str(exc));return False
def request_cancel():
    stop.set()
    status.config(text='Cancelling…')
    cancel.enable(False)
def controls():
    for widget in (heightbar,autobtn):widget.config(state='disabled' if busy else 'normal')
    update_history()
    forward.enable(not busy and project is not None)
    openbtn.enable(not busy)
    for b in [choose,applybtn,export,playbtn,restart,mute,pick]:
        b.enable(not busy and (b in [choose,pick] or project is not None))
    for widget in [word,face,color]:
        widget.config(state='disabled' if busy or not project else 'normal' if widget==word else 'readonly')
    entry.config(state='disabled' if busy else 'normal')
    tree.state(['disabled'] if busy else ['!disabled'])
    if busy:cancel.pack(side='right',padx=4);progress.pack(side='right')
    else:cancel.pack_forget();progress.pack_forget()
    cancel.enable(True)
def message(m):
    if stop.is_set():raise InterruptedError('Cancelled')
    q.put(('msg',m))
def live(t,f):
    if latest.full():
        try:latest.get_nowait()
        except queue.Empty:pass
    latest.put_nowait((t,f))
def run(fn):
    global busy
    pause();busy=True;stop.clear();controls();paint()
    progress.config(mode='indeterminate');progress.start(14)
    def worker():
        try:q.put(('done',fn()))
        except Exception as exc:
            (ROOT/'studio-error.log').write_text(traceback.format_exc(),encoding='utf8')
            q.put(('error',str(exc)))
    threading.Thread(target=worker,daemon=True).start()
def load(file):
    global project,last,pos,selected
    if busy or not file:return
    if project and not apply():return
    pause();sound.path=None
    if project:project.capture.release()
    history.clear();future.clear()
    project=selected=last=None;pos=0;meter()
    tree.delete(*tree.get_children());empty.place(relx=.5,rely=.5,anchor='center')
    count.config(text='0 words');word.config(state='normal');word.delete(0,'end')
    name.config(text=Path(file).name[:40])
    mode=0
    y=height_choice()
    run(lambda:Project(file,message,mode,y,dict(choices)))
def browse():
    if busy:return
    pause();load(filedialog.askopenfilename(filetypes=[('Videos','*.mp4 *.mov *.mkv *.webm *.avi *.m4v'),('All files','*.*')]))
def drop(e):
    files=root.tk.splitlist(e.data)
    if files:load(files[0])
def render():
    if busy or not project or not apply():return
    d=checked()
    if not d:return
    stem=project.src.stem+' - Captioned';out=d/(stem+'.mp4');n=2
    while out.exists():out=d/(stem+f' ({n}).mp4');n+=1
    run(lambda:project.export(out,message,stop,live))
def poll():
    global busy,project,pos
    try:
        if playing:
            pos=min(project.duration,time.perf_counter()-zero)
            if round(pos*60)!=project.cursor:display(project.frame(pos))
            if pos>=project.duration:pause()
        if not latest.empty():
            pos,f=latest.get_nowait();display(f)
        while not q.empty():
            kind,r=q.get()
            if kind=='msg':
                if isinstance(r,int):
                    if str(progress['mode'])=='indeterminate':progress.stop();progress.config(mode='determinate')
                    progress.config(value=r);status.config(text=f'Exporting   {r}%   •   Live render preview')
                else:status.config(text=r)
                continue
            busy=False;progress.stop();progress.config(mode='determinate',value=100 if kind=='done' and not stop.is_set() else 0)
            if kind=='error' or (stop.is_set() and isinstance(r,Project)):
                status.config(text='Cancelled' if stop.is_set() else 'Unable to finish')
                controls()
                if not stop.is_set():messagebox.showerror('Caption Studio',str(r)[:520])
                if not project:paint()
            elif isinstance(r,Project):
                project=r;controls();empty.place_forget()
                for i,w in enumerate(r.words):tree.insert('','end',iid=str(i),values=values(w))
                count.config(text=f'{len(r.words)} words')
                sound.path=r.wav
                status.config(text='Ready   •   Space to play   /   Select a word to edit')
                seek(0);
                if r.words:tree.selection_set('0');root.after_idle(lambda:seek(0) if not playing else None)
            else:
                controls();status.config(text='Saved   •   '+r.name[:48]);seek(0)
    except Exception as exc:
        pause();status.config(text=str(exc)[:72]);(ROOT/'studio-error.log').write_text(traceback.format_exc())
    finally:root.after(2 if playing else 45,poll)
def finish_close():
    if busy:root.after(150,finish_close)
    else:close()
def close():
    if busy:
        request_cancel();root.after(150,finish_close);return
    if project and not apply():return
    if path.get()!=settings.get('folder',str(OUT)) and not checked():return
    pause();sound.path=None
    if project:project.capture.release()
    root.destroy()
canvas.bind('<Configure>',paint);timeline.bind('<Configure>',meter)
import artistry
choices={**artistry.DEFAULT,**settings.get('creative',{})}
def caption_at(t):
    if not project or project.preset!=0:return None
    return next((g for g in reversed(project.small.groups) if g['start']<=t<=g['release']+175),None)
def click_caption(event):
    if busy:return
    if not project:return browse()
    g=caption_at(pos*1000)
    if g:
        W,H=canvas.winfo_width(),canvas.winfo_height()
        k=min(W/project.pw,H/project.ph)
        x=(event.x-W/2)/k+project.pw/2;y=(event.y-H/2)/k+project.ph/2
        for w in g['words']:
            if abs(w['x']-x)<w['width']*w['f']/2+16 and abs(w['y']-y)<w['cap']*w['f']+8:
                return customize(g)
    toggle()
def current_caption():
    g=caption_at(pos*1000)
    if g:customize(g)
    else:status.config(text='Pause on a visible Emotional caption first')
def customize(group=None):
    if busy:return
    pause()
    single=group is not None
    key=str(group['words'][0]['spoken']) if single else None
    original=dict(project.edits.get(key,{})) if single else {}
    cfg={**choices,**original}
    win=tk.Toplevel(root);win.title('Caption Studio');win.configure(bg=white)
    win.transient(root);win.resizable(False,False)
    pad=tk.Frame(win,bg=white,padx=20,pady=12);pad.pack()
    label(pad,(' '.join(w['text'] for w in group['words'])[:31] if single else 'Emotional   /   Effects'),14,ink,True).pack(anchor='w',pady=(0,6))
    variables={}
    def line():
        f=tk.Frame(pad,bg=white);f.pack(fill='x',pady=2);return f
    def menu(name,key,values):
        r=line();label(r,name,10,dim).pack(side='left')
        v=variables[key]=tk.StringVar(value=cfg[key])
        ttk.Combobox(r,values=values,textvariable=v,width=20,state='readonly').pack(side='right')
    def scale(name,k,lo,hi,val):
        r=line();label(r,name,10,dim).pack(side='left')
        v=variables[k]=tk.IntVar(value=round(val))
        txt=label(r,str(v.get()),10,ink);txt.pack(side='right')
        v.trace_add('write',lambda *_:txt.config(text=str(v.get())))
        ttk.Scale(r,length=192,from_=lo,to=hi,variable=v).pack(side='right',padx=6)
    def check(name,k):
        v=variables[k]=tk.BooleanVar(value=cfg.get(k,False))
        tk.Checkbutton(line(),text=name,variable=v,bg=white,activebackground=white).pack(side='left')
    library=settings.setdefault('looks',{})
    saved=tk.StringVar()
    if not single:
        r=line();label(r,'Saved looks',10,dim).pack(side='left')
        looks=ttk.Combobox(r,textvariable=saved,values=list(library),width=20,state='readonly')
        looks.pack(side='right')
        def restore(*_):
            for k,v in library[saved.get()].items():
                if k in variables:variables[k].set(v)
        looks.bind('<<ComboboxSelected>>',restore)
    scale('Glow','glow',0,160,cfg['glow'])
    scale('Size %','size',60,150,cfg['size'])
    menu('Motion','animation',['Smooth','Soft','Punch','Still'])
    menu('Font','font',['Auto',*face['values'][1:]])
    menu('Color','color',['Auto',*color['values'][1:]])
    if single:
        scale('Horizontal %','x',10,90,100*group['cx']/project.pw)
        scale('Height %','y',12,88,100*group['cy']/project.ph)
    else:
        check('Two speakers • follow visible mouth movement','speakers')
        check('Isolate big numbers and dramatic words','isolate')
        check('Format spoken numbers and prices','numbers')
    check('Behind person' if single else 'Behind person • occasional solo words','behind')
    check('Light sweep on emphasis','sweep')
    def commit(reset=False,save=False):
        vals={k:v.get() for k,v in variables.items()}
        try:
            if single:
                if reset:project.edits.pop(key,None)
                else:
                    vals.update(x=vals['x']/100,y=vals['y']/100,forceBehind=vals['behind'])
                    if vals['behind'] and not original.get('behind') and abs(vals['y']-group['cy']/project.ph)<.006:
                        vals.pop('y')
                        vals.pop('x')
                    project.edits[key]=vals
                project.editfile.write_text(json.dumps(project.edits),encoding='utf8')
            else:
                if save:
                    from tkinter.simpledialog import askstring
                    name=askstring('Save look','Name this look',parent=win)
                    if not name or not name.strip():return
                    library[name.strip()]=dict(vals)
                choices.update(artistry.DEFAULT if reset else vals)
                settings['creative']=dict(choices);settings['emotionPreset']=0
                prefs.write_text(json.dumps(settings,indent=2),encoding='utf8')

                if project:project.options=dict(choices);project.preset=0
            if project:
                status.config(text='Updating captions…');root.update_idletasks()
                project.layout();seek(pos)
            win.destroy();status.config(text='Caption updated' if single else 'Emotional settings saved')
        except Exception as exc:messagebox.showerror('Caption Studio',str(exc),parent=win)
    r=line()
    button(r,'Reset',lambda:commit(True),78)
    if not single:button(r,'Save look',lambda:commit(save=True),108)
    button(r,'Apply',commit,90,'solid','right')
    win.bind('<Escape>',lambda e:win.destroy())
    acrylic_title(win)
    win.grab_set()
effectsbutton=button(header,'Effects',lambda:customize(),118,'light','right')
editcaption=button(header,'Edit caption',current_caption,124,'light','right')

canvas.bind('<Button-1>',click_caption)
for ev in ['<Button-1>','<B1-Motion>']:timeline.bind(ev,slide)
word.bind('<Return>',apply);entry.bind('<Return>',lambda e:status.config(text='Export folder saved') if checked() else None)
tree.bind('<<TreeviewSelect>>',change)
root.bind('<space>',lambda e:toggle() if e.widget not in [entry,word,face,color] else None)
root.bind('<Control-o>',lambda e:browse())
root.bind('<F11>',lambda e:root.state('normal' if root.state()=='zoomed' else 'zoomed'))
for target in (root,canvas,tree):
    target.drop_target_register(DND_FILES);target.dnd_bind('<<Drop>>',drop)
root.protocol('WM_DELETE_WINDOW',close)
acrylic_title(root)
root.attributes('-alpha',0.955)
controls();poll()
if len(sys.argv)>1:root.after(120,lambda:load(sys.argv[1]))
root.mainloop()

