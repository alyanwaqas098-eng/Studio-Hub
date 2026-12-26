using System;
using System.IO;
using System.Linq;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Markup;
using System.Windows.Threading;
using System.Threading.Tasks;
using System.Collections.Generic;
using System.ComponentModel;
using System.Diagnostics;
using System.Security.Cryptography;
using System.Runtime.InteropServices;
using Path=System.IO.Path;
using Forms=System.Windows.Forms;
class Tile:INotifyPropertyChanged {
 public string Full{get;set;} public string Name{get;set;} public string Kind{get;set;} public string Glyph{get;set;} public string Badge{get;set;} public string Tint{get;set;} public string Label{get;set;} public string Star{get;set;}
 public double Width{get;set;} public double Height{get{return Dir?68:Math.Round(Width*.56);}}
 public bool Dir{get{return Kind=="Folder";}}
 BitmapSource pic; public BitmapSource Pic{get{return pic;}set{pic=value;var a=PropertyChanged;if(a!=null)a(this,new PropertyChangedEventArgs("Pic"));}}
 public event PropertyChangedEventHandler PropertyChanged;
}
class Studio {
 static string home=AppDomain.CurrentDomain.BaseDirectory,library=Path.Combine(home,"Library"),app=Path.Combine(home,"Studio"),cache=Path.Combine(app,"Cache"),ff=Path.Combine(app,"ffmpeg.exe");
 static string[] images=".jpg .jpeg .png .bmp .gif .webp .tif .tiff .ico .heic .avif .jfif".Split(' '), videos=".mov .mp4 .m4v .mkv .avi .webm .mts .wmv .mxf .mpg .mpeg .ts .3gp".Split(' '), sounds=".wav .mp3 .m4a .flac .ogg .aac .opus .wma .aiff".Split(' ');
 static string Kind(string f){var e=Path.GetExtension(f).ToLowerInvariant();return images.Contains(e)?"Images":videos.Contains(e)?"Video":sounds.Contains(e)?"Audio":"File";}
 static string Q(string p){return "\""+p+"\"";}
 static string Size(long n){return n>=1048576?(n/1048576.0).ToString("0.#")+" MB":Math.Max(1,n/1024)+" KB";}
 static string Short(string f){return new DirectoryInfo(f).Name;}
 static string Clock(double t){return ((int)t/60)+":"+((int)t%60).ToString("00");}
 static string Finger(string f){using(var h=SHA256.Create())return BitConverter.ToString(h.ComputeHash(System.Text.Encoding.UTF8.GetBytes(f+File.GetLastWriteTimeUtc(f).Ticks+":"+new FileInfo(f).Length))).Replace("-","");}
 static void ConvertFile(string input,string args,string path){
 string temp=Path.Combine(cache,Guid.NewGuid()+Path.GetExtension(path));
 try{using(var p=Process.Start(new ProcessStartInfo(ff,"-nostdin -v error -threads 2 -i "+Q(input)+" "+args+" "+Q(temp)){CreateNoWindow=true,UseShellExecute=false,RedirectStandardError=true})){
 var log=p.StandardError.ReadToEndAsync();if(!p.WaitForExit(path.EndsWith(".jpg")?12000:180000)){p.Kill();p.WaitForExit();throw new Exception("Preview timed out");}
 if(p.ExitCode!=0||!File.Exists(temp))throw new Exception("Preview unavailable. Use Open file.");}
 if(!File.Exists(path))File.Move(temp,path);}
 finally{if(File.Exists(temp))File.Delete(temp);}
 }
 static BitmapSource ReadImage(string file,int width){
 using(var s=new FileStream(file,FileMode.Open,FileAccess.Read,FileShare.ReadWrite|FileShare.Delete)){
 var b=new BitmapImage();b.BeginInit();b.CacheOption=BitmapCacheOption.OnLoad;b.DecodePixelWidth=width;b.StreamSource=s;b.EndInit();b.Freeze();return b;}}
 static BitmapSource Thumbnail(Tile item,bool big){
 if(item.Kind=="Images")try{return ReadImage(item.Full,big?1800:320);}catch{}
 string p=Path.Combine(cache,Finger(item.Full)+(big?"-full":"")+".jpg");
 if(!File.Exists(p)){
 string args="-frames:v 1 -an -vf scale="+(big?"1600":"360")+":-2 -q:v 3";
 if(item.Kind=="Video")args="-ss 0.25 "+args;
 try{ConvertFile(item.Full,args,p);}catch{if(item.Kind!="Video")throw;ConvertFile(item.Full,"-frames:v 1 -an -vf scale=360:-2",p);}
 }return ReadImage(p,big?1600:360);
 }
 Window w; ListBox grid;TextBox search,path; MediaElement media; Slider seek;DispatcherTimer timer=new DispatcherTimer(),debounce=new DispatcherTimer();
 T F<T>(string n)where T:class{return (T)w.FindName(n);}
 Button B(string n){return F<Button>(n);}TextBlock L(string n){return F<TextBlock>(n);}
 List<string> links,stars;List<Tile> all=new List<Tile>();string dir,type="All";FileSystemWatcher watcher;volatile bool dirty;bool copying,playing,fallback,updating;int generation,view,previewId;Tile selected,pressed;Point origin;string[] pending;double tileWidth;
 void Info(string s){L("status").Text=s;L("status").ToolTip=s;}
 void Safe(Action a){try{a();}catch(Exception ex){Info(ex.Message);}}
 void On(string n,Action a){B(n).Click+=(o,e)=>Safe(a);}
 static List<string> Read(string n){var p=Path.Combine(app,n);return File.Exists(p)?File.ReadAllLines(p).Where(s=>s.Length>0).ToList():new List<string>();}
 void Store(){File.WriteAllLines(Path.Combine(app,"Folders.txt"),links);File.WriteAllLines(Path.Combine(app,"Stars.txt"),stars);File.WriteAllText(Path.Combine(app,"Last.txt"),dir??library);}
 static SolidColorBrush Brush(string c){return (SolidColorBrush)new BrushConverter().ConvertFrom(c);}
 bool compact,favorites,autoHide,folded,dragging;
 double wide=820,small=298,normalHeight=670;
 DateTime idle=DateTime.Now;
 static string projects=Path.Combine(library,"Projects");
 string Caption(){return favorites?"Favorites":Same(dir,library)?"My Files":Short(dir);}
 void Visible(string name,bool yes){F<UIElement>(name).Visibility=yes?Visibility.Visible:Visibility.Collapsed;}
 void Pin(bool yes){w.Topmost=yes;B("pin").Background=Brush(yes?"#654889":"#15FFFFFF");}
 void Mode(bool value){
 if(folded)Fold(false);
 if(w.WindowState!=WindowState.Normal)w.WindowState=WindowState.Normal;
 if(w.IsLoaded){if(compact)small=w.ActualWidth;else wide=w.ActualWidth;}
 compact=value;
 foreach(string key in new[]{"rail","types","address","tip","vol","min"})Visible(key,!compact);
 Visible("jump",compact);Visible("hide",compact);
 B("mode").Content=compact?"\uE740":"\uE73F";
 B("create").Content=compact?"+":"+ New folder";B("create").FontFamily=new FontFamily("Segoe UI");B("create").ToolTip="New folder";
 B("explore").Content=compact?"↗":"Explorer";B("explore").ToolTip="Show folder in Explorer";
 B("open").Content=compact?"Open":"Open file";
 B("import").Content="+  Import";B("import").ToolTip="Copy files into the current folder";
 w.MinWidth=compact?286:750;w.MaxWidth=compact?460:5000;
 w.Width=compact?small:wide;
 if(compact)Pin(true);
 if(w.IsLoaded){if(compact&&w.Left+w.ActualWidth>=Area().Right-15)w.Left=Area().Right-w.Width;Fit();}
 if(dir!=null){Places();Filter();}
 idle=DateTime.Now;
 }
 Rect Area(){
 var source=PresentationSource.FromVisual(w);if(source==null)return SystemParameters.WorkArea;
 var a=Forms.Screen.FromHandle(new System.Windows.Interop.WindowInteropHelper(w).Handle).WorkingArea;
 var m=source.CompositionTarget.TransformFromDevice;
 return new Rect(m.Transform(new Point(a.Left,a.Top)),m.Transform(new Point(a.Right,a.Bottom)));
 }
 void Fit(){
 var r=Area();double x=w.Width,y=w.Height;
 w.Height=Math.Min(y,r.Height);
 w.Left=Math.Max(r.Left,Math.Min(w.Left,r.Right-x));w.Top=Math.Max(r.Top,Math.Min(w.Top,r.Bottom-w.Height));
 if(w.Left<r.Left+28)w.Left=r.Left;else if(w.Left+x>r.Right-28)w.Left=r.Right-x;
 if(w.Top<r.Top+22)w.Top=r.Top;
 }
 bool dockRight;
 void Fold(bool yes){
 if(folded==yes)return;
 var r=Area();folded=yes;idle=DateTime.Now;
 if(yes){small=w.ActualWidth;normalHeight=w.ActualHeight;dockRight=w.Left+small/2>r.Left+r.Width/2;}
 Visible("body",!yes);Visible("peek",yes);
 w.MinWidth=yes?40:286;w.MinHeight=yes?88:500;
 w.Width=yes?44:small;w.Height=yes?100:normalHeight;w.Left=dockRight?r.Right-w.Width:r.Left;Fit();
 }
 void TickOverlay(){
 if(!compact||!autoHide||folded||!w.IsVisible||w.WindowState!=WindowState.Normal)return;
 if(w.IsMouseOver||w.IsActive||playing||copying||dragging||Mouse.LeftButton==MouseButtonState.Pressed||!w.IsEnabled){idle=DateTime.Now;return;}
 var r=Area();if((Math.Abs(w.Left-r.Left)<4||Math.Abs(w.Left+w.ActualWidth-r.Right)<4)&&(DateTime.Now-idle).TotalSeconds>1.5)Fold(true);
 }
 void Overlay(){
 System.Windows.Shell.WindowChrome.SetWindowChrome(w,new System.Windows.Shell.WindowChrome{CaptionHeight=0,ResizeBorderThickness=new Thickness(5),GlassFrameThickness=new Thickness(0),CornerRadius=new CornerRadius(10)});
 On("quit",()=>w.Close());On("min",()=>w.WindowState=WindowState.Minimized);
 On("mode",()=>Mode(!compact));On("pin",()=>Pin(!w.Topmost));
 On("hide",()=>{autoHide=!autoHide;B("hide").Background=Brush(autoHide?"#654889":"#15FFFFFF");Info(autoHide?"Auto-hide on at screen edges":"Auto-hide off");});
 On("peek",()=>Fold(false));B("peek").MouseEnter+=(o,e)=>Fold(false);
 F<Border>("grip").MouseLeftButtonDown+=(o,e)=>Safe(()=>{if(e.ClickCount==2){Mode(!compact);return;}dragging=true;try{w.DragMove();Fit();}finally{dragging=false;}});
 On("jump",()=>{var menu=new ContextMenu();foreach(var b in F<StackPanel>("places").Children.OfType<Button>()){
 var target=b;var item=new MenuItem{Header=b.Content};item.Click+=(o,e)=>target.RaiseEvent(new RoutedEventArgs(Button.ClickEvent));menu.Items.Add(item);}
 menu.PlacementTarget=B("jump");menu.IsOpen=true;});
 On("trash",()=>Process.Start("explorer.exe","shell:RecycleBinFolder"));
 Mode(false);
 }
 void Favorites(){
 ClosePreview();favorites=true;path.Text="Favorites";search.Clear();type="All";Places();Scan();Info("Imports go to My Files");
 }
 async void Storage(){
 try{long bytes=await Task.Run(()=>Bytes(new DirectoryInfo(library)));
 L("storage").Text="My Files   ·   "+(bytes==0?"0 KB":bytes>1073741824?(bytes/1073741824.0).ToString("0.##")+" GB":Size(bytes));
 }catch{L("storage").Text="My Files";}
 }
 static long Bytes(DirectoryInfo folder){long total=0;foreach(var f in folder.EnumerateFileSystemInfos()){
 if((f.Attributes&FileAttributes.ReparsePoint)!=0)continue;total+=f is DirectoryInfo?Bytes((DirectoryInfo)f):((FileInfo)f).Length;}return total;}
 void Places(){
 var stack=F<StackPanel>("places");stack.Children.Clear();
 var caption=Caption();B("jump").Content=(caption.Length>15?caption.Substring(0,13)+"…":caption)+"  ▾";
 foreach(string f in new[]{library,projects}.Concat(links).Distinct()){
 if(f!=library&&f!=projects&&stack.Children.Count==3)stack.Children.Add(new TextBlock{Text="Linked folders",Margin=new Thickness(10,18,0,6),Foreground=Brush("#BAB5C7")});
 string dest=f;var b=new Button{Content=dest==library?"My Files":Short(dest),Tag=dest,ToolTip=dest,MaxWidth=202,Background=Brush(!favorites&&Same(dest,dir)?"#614580":"#15FFFFFF")};
 b.Click+=(o,e)=>Go(dest);
 if(dest!=library&&dest!=projects){var cm=new ContextMenu();var mi=new MenuItem{Header="Unlink shortcut • keep files"};mi.Click+=(o,e)=>{links.Remove(dest);Store();Places();};cm.Items.Add(mi);b.ContextMenu=cm;}
 stack.Children.Add(b);
 if(dest==library){var fav=new Button{Content="Favorites",Background=Brush(favorites?"#614580":"#15FFFFFF")};fav.Click+=(o,e)=>Favorites();stack.Children.Add(fav);}
 }}
 static string Norm(string f){return Path.GetFullPath(f).TrimEnd('\\')+"\\";}
 static bool Same(string a,string b){return b!=null&&string.Equals(Norm(a),Norm(b),StringComparison.OrdinalIgnoreCase);}
 void Link(string f){if(!Directory.Exists(f))throw new Exception("Folder not found");if(!Same(f,library)&&!links.Any(x=>Same(x,f)))links.Add(f);Go(f);}
 void Go(string f){
 Safe(()=>{if(!Directory.Exists(f))throw new Exception("Folder unavailable. Check its location.");
 f=new DirectoryInfo(f).FullName;ClosePreview();favorites=false;dir=f;path.Text=f;search.Clear();type="All";all.Clear();grid.ItemsSource=null;Places();Store();
 if(watcher!=null)watcher.Dispose();
 Scan();watcher=new FileSystemWatcher(f){NotifyFilter=NotifyFilters.FileName|NotifyFilters.DirectoryName|NotifyFilters.LastWrite};
 watcher.Created+=(o,e)=>dirty=true;watcher.Changed+=(o,e)=>dirty=true;watcher.Renamed+=(o,e)=>dirty=true;watcher.Deleted+=(o,e)=>dirty=true;watcher.EnableRaisingEvents=true;});
 }
 async void Scan(){
 int id=++generation;string folder=dir;dirty=false;var saved=favorites?stars.ToArray():null;
 try{var tiles=await Task.Run(()=>{var v=new List<Tile>();var source=saved==null?new DirectoryInfo(folder).EnumerateFileSystemInfos():saved.Where(p=>File.Exists(p)||Directory.Exists(p)).Select(p=>Directory.Exists(p)?(FileSystemInfo)new DirectoryInfo(p):new FileInfo(p));foreach(var f in source){
 try{if(f.Name.StartsWith(".studio-")&&f.Name.EndsWith(".partial"))continue;if((f.Attributes&(FileAttributes.Hidden|FileAttributes.System))!=0)continue;
 bool d=(f.Attributes&FileAttributes.Directory)!=0;string k=d?"Folder":Kind(f.FullName);var ext=d?"Folder":f.Extension.TrimStart('.').ToUpperInvariant();
 v.Add(new Tile{Full=f.FullName,Name=f.Name,Kind=k,Badge=ext,Tint=d?"#BAA9FF":k=="Audio"?"#68DAC0":"#9BABC9",Label=d?"FOLDER":k=="Video"?"▶  "+ext:Size(((FileInfo)f).Length),Glyph=d?"\uE8B7":k=="Audio"?"\uE8D6":k=="Video"?"\uE714":k=="Images"?"\uEB9F":"\uE8A5"});}catch(IOException){}}
 return v.OrderByDescending(x=>x.Dir).ThenBy(x=>x.Name,StringComparer.CurrentCultureIgnoreCase).ToList();});
 if(id!=generation)return;all=tiles;Filter();}
 catch(Exception ex){Info(ex.Message);}
 }
 void Filter(){
 if(grid==null)return;var q=search.Text.Trim();L("hint").Visibility=q.Length==0?Visibility.Visible:Visibility.Hidden;
 var rows=all.Where(a=>(type=="All"||a.Kind==type||(type=="★"&&stars.Contains(a.Full)))&&a.Name.IndexOf(q,StringComparison.CurrentCultureIgnoreCase)>=0).ToList();
 double space=Math.Max(120,grid.ActualWidth-22);tileWidth=Math.Max(90,Math.Floor(space/(compact?1:Math.Max(2,Math.Floor(space/185))))-13);
 foreach(var a in rows){a.Width=tileWidth;a.Star=stars.Contains(a.Full)?"★":"";}
 grid.ItemsSource=rows;L("count").Text=rows.Count+" items";F<StackPanel>("empty").Visibility=rows.Count==0?Visibility.Visible:Visibility.Collapsed;
 L("emptytitle").Text=all.Count==0?(favorites?"Star files with right-click":"Drop files or folders here"):"No matching items";
 foreach(Button b in F<StackPanel>("types").Children)b.Background=Brush((string)b.Content==type?"#614580":"#15FFFFFF");
 int id=++view;var queue=new Queue<Tile>(rows.Where(a=>a.Pic==null&&(a.Kind=="Images"||a.Kind=="Video")));Load(queue,id);Load(queue,id);
 }
 async void Load(Queue<Tile> queue,int id){while(id==view&&queue.Count>0){var tile=queue.Dequeue();try{var img=await Task.Run(()=>Thumbnail(tile,false));if(id==view)tile.Pic=img;}catch{}}}
 void Star(Tile a){if(!stars.Remove(a.Full))stars.Add(a.Full);Store();if(favorites)Scan();else Filter();B("star").Content=stars.Contains(a.Full)?"★":"☆";}
 void ClosePreview(){previewId++;playing=false;selected=null;media.Close();media.Source=null;F<Image>("picture").Source=null;F<Border>("preview").Visibility=Visibility.Collapsed;}
 void Open(Tile a){if(a.Dir){Go(a.Full);return;}if(!File.Exists(a.Full))return;
 if(new[]{".exe",".com",".cmd",".bat",".ps1",".vbs",".scr",".msi",".lnk",".url",".js",".hta",".reg"}.Contains(Path.GetExtension(a.Full).ToLowerInvariant())){Process.Start("explorer.exe","/select,"+Q(a.Full));return;}
 Process.Start(new ProcessStartInfo(a.Full){UseShellExecute=true});}
 async void Preview(Tile a){
 if(a.Dir){Go(a.Full);return;}
 ClosePreview();selected=a;int id=previewId;fallback=false;
 F<Border>("preview").Visibility=Visibility.Visible;L("title").Text=a.Name;L("description").Text="";B("star").Content=stars.Contains(a.Full)?"★":"☆";
 bool av=a.Kind=="Video"||a.Kind=="Audio";F<DockPanel>("transport").Visibility=av?Visibility.Visible:Visibility.Collapsed;
 try{if(av){L("clock").Text="";seek.Value=0;L("description").Text=a.Kind=="Audio"?"♫   Audio preview":"";Start(a.Full);}
 else if(a.Kind=="Images"){F<Image>("picture").Source=a.Pic;var img=await Task.Run(()=>Thumbnail(a,true));if(id==previewId)F<Image>("picture").Source=img;}
 else {L("description").Text=a.Name+"\n\n"+a.Label+"   •   "+File.GetLastWriteTime(a.Full).ToShortDateString()+"\n\nOpen with the default app to view this file.";}
 }catch(Exception ex){Info(ex.Message);}
 }
 void Start(string f){media.Source=new Uri(f);media.Play();playing=true;B("play").Content="Ⅱ";}
 async void Failed(object o,ExceptionRoutedEventArgs e){
 if(selected==null)return;if(fallback){L("description").Text="Preview unavailable. Open the file in its default app.";return;}
 fallback=true;int id=previewId;var a=selected;L("description").Text="Preparing compatible preview…";
 try{string p=Path.Combine(cache,Finger(a.Full)+(a.Kind=="Audio"?".wav":".mp4"));
 if(!File.Exists(p))await Task.Run(()=>ConvertFile(a.Full,a.Kind=="Audio"?"-vn -c:a pcm_s16le":"-vf scale=-2:540 -pix_fmt yuv420p -c:v libx264 -preset ultrafast -crf 21 -c:a aac",p));
 if(id==previewId){L("description").Text=a.Kind=="Audio"?"♫   Audio preview":"";Start(p);}}
 catch(Exception ex){if(id==previewId)L("description").Text=ex.Message;}}
 System.Threading.CancellationTokenSource cancel;
 class Job{
 public long bytes,done;public int total,finished;
 public string file;public double pct;
 public Action<Job> notify;
 public System.Threading.CancellationToken token;
 public List<Tuple<string,string>> entries=new List<Tuple<string,string>>();
 public HashSet<string> reserved=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
 Stopwatch watch=Stopwatch.StartNew();
 void Report(string name,bool force){
 if(!force&&watch.ElapsedMilliseconds<90)return;
 watch.Restart();file=name;pct=bytes==0?100.0*finished/Math.Max(1,total):Math.Min(100,done*100.0/bytes);
 if(notify!=null)notify(this);
 }
 void Plan(string source,string target){
 token.ThrowIfCancellationRequested();
 if((File.GetAttributes(source)&FileAttributes.ReparsePoint)!=0)throw new IOException("Linked items cannot be copied. Use Link folder instead.");
 bool folder=Directory.Exists(source);
 entries.Add(Tuple.Create(folder?null:source,target));
 if(folder){
 foreach(var c in Directory.EnumerateFileSystemEntries(source))Plan(c,Path.Combine(target,Path.GetFileName(c)));
 }else{total++;bytes+=new FileInfo(source).Length;}
 }
 public void Run(string[] sources,string dest){
 if(!Directory.Exists(dest))throw new IOException("Destination is unavailable.");
 foreach(string src in sources){
 token.ThrowIfCancellationRequested();
 bool folder=Directory.Exists(src);
 if(folder&&Norm(dest).StartsWith(Norm(src),StringComparison.OrdinalIgnoreCase))throw new IOException("Choose a destination outside the source folder.");
 string name=folder?Short(src):Path.GetFileName(src);
 string target=Path.Combine(dest,name);
 if(Same(src,target))continue;
 string stem=folder?name:Path.GetFileNameWithoutExtension(name),ext=folder?"":Path.GetExtension(name);
 for(int i=2;reserved.Contains(target)||Directory.Exists(target)||File.Exists(target);i++)target=Path.Combine(dest,stem+" ("+i+")"+ext);
 reserved.Add(target);Plan(src,target);
 }
 byte[] buffer=new byte[524288];
 foreach(var entry in entries){
 token.ThrowIfCancellationRequested();
 string src=entry.Item1,dst=entry.Item2;
 if(src==null){Directory.CreateDirectory(dst);continue;}
 string tmp=Path.Combine(Path.GetDirectoryName(dst),".studio-"+Guid.NewGuid().ToString("N")+".partial");
 bool created=false;
 try{
 Report(Path.GetFileName(src),true);
 using(var input=new FileStream(src,FileMode.Open,FileAccess.Read,FileShare.Read,65536,FileOptions.SequentialScan))
 using(var output=new FileStream(tmp,FileMode.CreateNew,FileAccess.Write,FileShare.None,65536,FileOptions.SequentialScan)){
 created=true;
 int n;while((n=input.Read(buffer,0,buffer.Length))>0){token.ThrowIfCancellationRequested();output.Write(buffer,0,n);done+=n;Report(Path.GetFileName(src),false);}
 }
 File.SetLastWriteTimeUtc(tmp,File.GetLastWriteTimeUtc(src));
 token.ThrowIfCancellationRequested();File.Move(tmp,dst);created=false;finished++;
 }finally{if(created)File.Delete(tmp);}
 }
 Report("Complete",true);
 }}
 static void CopyItem(string f,string dest){new Job().Run(new[]{f},dest);}
 async void Copy(string[] src,string dest){
 if(copying||src==null||src.Length==0)return;
 copying=true;cancel=new System.Threading.CancellationTokenSource();
 var job=new Job{token=cancel.Token};
 var bar=F<ProgressBar>("progress");
 F<Border>("transfer").Visibility=Visibility.Visible;B("cancelCopy").IsEnabled=true;
 L("copyName").Text="Preparing copy…";L("percent").Text="";L("detail").Text=dest;bar.IsIndeterminate=true;
 Info("Copying to "+dest);
 var reporter=new Progress<Tuple<string,double,long,long,int,int>>(snapshot=>{
 if(cancel==null||cancel.Token!=job.token)return;
 bar.IsIndeterminate=false;bar.Value=snapshot.Item2;
 L("copyName").Text=snapshot.Item1;L("percent").Text=snapshot.Item2.ToString("0")+"%";
 L("detail").Text=snapshot.Item5+" of "+snapshot.Item6+" files   •   "+Size(snapshot.Item3)+" of "+Size(snapshot.Item4);
 });
 job.notify=j=>((IProgress<Tuple<string,double,long,long,int,int>>)reporter).Report(Tuple.Create(j.file,j.pct,j.done,j.bytes,j.finished,j.total));
 try{await Task.Run(()=>job.Run(src,dest));Info(job.finished+" files copied to "+dest);}
 catch(OperationCanceledException){Info("Canceled. "+job.finished+" completed files kept. Originals unchanged.");}
 catch(Exception ex){Info("Copy stopped. "+ex.Message);}
 finally{Storage();copying=false;cancel.Dispose();cancel=null;F<Border>("transfer").Visibility=Visibility.Collapsed;dirty=true;}
 }
 void NewFolder(){
 var dlg=new Window{Title="Create folder",Owner=w,Width=410,Height=180,WindowStartupLocation=WindowStartupLocation.CenterOwner,ResizeMode=ResizeMode.NoResize,Background=Brush("#202225")};
 var panel=new StackPanel{Margin=new Thickness(16)};dlg.Content=panel;
 var input=new TextBox{Padding=new Thickness(8),FontSize=15};var ok=new Button{Content="Create folder",IsDefault=true,Padding=new Thickness(8),Margin=new Thickness(0,12,0,0)};
 panel.Children.Add(new TextBlock{Text=dir,Foreground=Brushes.White,TextTrimming=TextTrimming.CharacterEllipsis,Margin=new Thickness(0,0,0,8)});panel.Children.Add(input);panel.Children.Add(ok);
 ok.Click+=(o,e)=>{try{string name=input.Text.Trim();if(name==""||name.EndsWith(".")||name.IndexOfAny(Path.GetInvalidFileNameChars())>=0)throw new Exception("Enter a valid folder name.");
 var f=Path.Combine(dir,name);if(Directory.Exists(f))throw new Exception("This folder already exists.");Directory.CreateDirectory(f);dlg.Close();Link(f);}
 catch(Exception ex){MessageBox.Show(dlg,ex.Message);}};dlg.Loaded+=(o,e)=>input.Focus();dlg.ShowDialog();}
 Tile Hit(object sender){var d=sender as DependencyObject;var row=d==null?null:ItemsControl.ContainerFromElement(grid,d) as ListBoxItem;return row==null?null:row.DataContext as Tile;}
 string Destination(object obj){
 var dep=obj as DependencyObject;
 while(dep!=null){var b=dep as Button;if(b!=null&&b.Tag is string)return (string)b.Tag;
 if(!(dep is Visual))break;dep=VisualTreeHelper.GetParent(dep);}
 var a=Hit(obj);return a!=null&&a.Dir?a.Full:(favorites?library:dir);}
 void BeginDrag(string[] files){if(files==null||files.Length==0)return;var obj=new DataObject();obj.SetData(DataFormats.FileDrop,files);DragDrop.DoDragDrop(w,obj,DragDropEffects.Copy);}
 void Context(Tile a){
 var menu=new ContextMenu();
 Action<string,Action> add=(name,func)=>{var item=new MenuItem{Header=name};item.Click+=(o,e)=>Safe(func);menu.Items.Add(item);};
 add(a.Dir?"Browse":"Preview",()=>Preview(a));add(stars.Contains(a.Full)?"Remove favorite":"Add favorite",()=>Star(a));
 if(a.Dir)add("Link folder",()=>Link(a.Full));else add("Open file",()=>Open(a));
 add("Copy full path",()=>Clipboard.SetText(a.Full));add("Show in Explorer",()=>Process.Start("explorer.exe","/select,"+Q(a.Full)));menu.IsOpen=true;}
 [System.Runtime.InteropServices.DllImport("dwmapi.dll")] static extern int DwmSetWindowAttribute(IntPtr h,int a,ref int v,int n);
 [System.Runtime.InteropServices.DllImport("dwmapi.dll")] static extern int DwmExtendFrameIntoClientArea(IntPtr h,ref GlassEdges e);
 [System.Runtime.InteropServices.StructLayout(System.Runtime.InteropServices.LayoutKind.Sequential)] struct GlassEdges {public int l,r,t,b;}
 void Acrylic(){
 w.SourceInitialized+=(sender,args)=>{
 try{
 var h=new System.Windows.Interop.WindowInteropHelper(w).Handle;
 int rounded=2,material=3,light=1,caption=0x24211f;
 DwmSetWindowAttribute(h,20,ref light,4);DwmSetWindowAttribute(h,33,ref rounded,4);DwmSetWindowAttribute(h,35,ref caption,4);
 var edges=new GlassEdges{l=-1};
 if(!SystemParameters.HighContrast&&DwmSetWindowAttribute(h,38,ref material,4)==0&&DwmExtendFrameIntoClientArea(h,ref edges)==0){
 System.Windows.Interop.HwndSource.FromHwnd(h).CompositionTarget.BackgroundColor=Colors.Transparent;
 w.Background=new SolidColorBrush(Color.FromArgb(202,22,23,27));}
 }catch{}};

 }
 void Init(){
 Directory.CreateDirectory(projects);Directory.CreateDirectory(cache);
 using(var stream=File.OpenRead(Path.Combine(app,"Main.xaml")))w=(Window)XamlReader.Load(stream);Acrylic();
 grid=F<ListBox>("grid");path=F<TextBox>("path");search=F<TextBox>("search");media=F<MediaElement>("media");seek=F<Slider>("seek");
 links=Read("Folders.txt");stars=Read("Stars.txt");
 Overlay();
 On("cancelCopy",()=>{if(cancel!=null){cancel.Cancel();B("cancelCopy").IsEnabled=false;Info("Canceling…");}});
 On("link",()=>{using(var d=new Forms.FolderBrowserDialog{Description="Link an existing folder without copying files",SelectedPath=dir})if(d.ShowDialog()==Forms.DialogResult.OK)Link(d.SelectedPath);});
 On("create",()=>{if(favorites)Go(library);NewFolder();});On("up",()=>{if(favorites){Go(library);return;}var parent=Directory.GetParent(dir);if(parent!=null)Go(parent.FullName);});
 On("explore",()=>Process.Start("explorer.exe",Q(favorites?library:dir)));
 On("import",()=>{var d=new Microsoft.Win32.OpenFileDialog{Multiselect=true,Title="Copy files to "+(favorites?library:dir)};if(d.ShowDialog(w)==true)Copy(d.FileNames,favorites?library:dir);});
 path.KeyDown+=(o,e)=>{if(e.Key==Key.Enter)Safe(()=>Link(Environment.ExpandEnvironmentVariables(path.Text.Trim().Trim('"'))));};
 search.TextChanged+=(o,e)=>Filter();foreach(Button t in F<StackPanel>("types").Children){Button btn=t;btn.Click+=(o,e)=>{type=(string)btn.Content;Filter();};}
 grid.SizeChanged+=(o,e)=>{if(e.WidthChanged){debounce.Stop();debounce.Start();}};
 debounce.Interval=TimeSpan.FromMilliseconds(170);debounce.Tick+=(o,e)=>{debounce.Stop();Filter();};
 grid.PreviewMouseLeftButtonDown+=(o,e)=>{
 pressed=Hit(e.OriginalSource);origin=e.GetPosition(grid);pending=null;
 if(pressed==null)return;
 if(Keyboard.Modifiers!=ModifierKeys.None){pressed=null;return;}
 if(grid.SelectedItems.Contains(pressed)&&grid.SelectedItems.Count>1){pending=grid.SelectedItems.Cast<Tile>().Select(x=>x.Full).ToArray();e.Handled=true;}
 else pending=new[]{pressed.Full};};
 grid.PreviewMouseMove+=(o,e)=>{if(pressed!=null&&e.LeftButton==MouseButtonState.Pressed&&(e.GetPosition(grid)-origin).Length>6){var files=pending;pressed=null;pending=null;Mouse.Capture(null);Safe(()=>BeginDrag(files));}};
 grid.PreviewMouseLeftButtonUp+=(o,e)=>{var a=pressed;pressed=null;if(a!=null&&a==Hit(e.OriginalSource)&&(origin-e.GetPosition(grid)).Length<=6){Mouse.Capture(null);Preview(a);e.Handled=true;}};
 grid.PreviewMouseRightButtonUp+=(o,e)=>{var a=Hit(e.OriginalSource);if(a!=null)Context(a);};
 w.PreviewDragOver+=(o,e)=>{e.Effects=e.Data.GetDataPresent(DataFormats.FileDrop)?DragDropEffects.Copy:DragDropEffects.None;if(e.Effects==DragDropEffects.Copy)Info("Copy to   "+Destination(e.OriginalSource));e.Handled=true;};
 w.PreviewDrop+=(o,e)=>{if(e.Data.GetDataPresent(DataFormats.FileDrop))Copy((string[])e.Data.GetData(DataFormats.FileDrop),Destination(e.OriginalSource));e.Handled=true;};
 On("close",ClosePreview);On("star",()=>Star(selected));On("open",()=>Open(selected));
 On("play",()=>{if(playing)media.Pause();else media.Play();playing=!playing;B("play").Content=playing?"Ⅱ":"▶";});
 media.MediaEnded+=(o,e)=>{playing=false;media.Pause();media.Position=TimeSpan.Zero;B("play").Content="▶";};
 media.MediaFailed+=Failed;media.Volume=.6;
 F<Slider>("vol").ValueChanged+=(o,e)=>media.Volume=e.NewValue;
 seek.ValueChanged+=(o,e)=>{if(!updating&&media.NaturalDuration.HasTimeSpan)media.Position=TimeSpan.FromSeconds(e.NewValue);};
 timer.Interval=TimeSpan.FromMilliseconds(200);timer.Tick+=(o,e)=>{
 TickOverlay();if(dirty&&!copying)Scan();
 if(selected!=null&&media.NaturalDuration.HasTimeSpan&&!seek.IsMouseCaptureWithin){updating=true;seek.Maximum=media.NaturalDuration.TimeSpan.TotalSeconds;seek.Value=media.Position.TotalSeconds;L("clock").Text=Clock(seek.Value)+" / "+Clock(seek.Maximum);updating=false;}};
 var stage=F<Grid>("stage");stage.MouseLeftButtonDown+=(o,e)=>origin=e.GetPosition(stage);
 stage.MouseMove+=(o,e)=>{if(selected!=null&&e.LeftButton==MouseButtonState.Pressed&&(e.GetPosition(stage)-origin).Length>7)Safe(()=>BeginDrag(new[]{selected.Full}));};
 w.PreviewKeyDown+=(o,e)=>{
 if(e.Key==Key.M&&Keyboard.Modifiers==ModifierKeys.Control){Mode(!compact);e.Handled=true;return;}
 if(e.Key==Key.Escape){ClosePreview();search.Clear();grid.Focus();}
 if(e.Key==Key.F&&Keyboard.Modifiers==ModifierKeys.Control){search.Focus();search.SelectAll();}
 if(e.Key==Key.F5)Scan();
 if(search.IsKeyboardFocused||path.IsKeyboardFocused)return;
 if(selected!=null&&(e.Key==Key.Left||e.Key==Key.Right)){var files=grid.Items.Cast<Tile>().Where(x=>!x.Dir).ToList();int i=files.FindIndex(x=>x.Full==selected.Full)+(e.Key==Key.Left?-1:1);if(i>=0&&i<files.Count)Preview(files[i]);e.Handled=true;}
 if(e.Key==Key.Space&&grid.IsKeyboardFocusWithin){if(selected!=null)ClosePreview();else if(grid.SelectedItem!=null)Preview((Tile)grid.SelectedItem);e.Handled=true;return;}
 if(selected==null&&e.Key==Key.Enter&&grid.SelectedItem!=null)Preview((Tile)grid.SelectedItem);};
 w.Loaded+=(o,e)=>{var opts=Read("Panel.txt");Mode(opts.Count==0||opts.Contains("compact"));
 double px,py;
 if(opts.Count>=6&&double.TryParse(opts[4],out px)&&double.TryParse(opts[5],out py)&&px>=SystemParameters.VirtualScreenLeft&&py>=SystemParameters.VirtualScreenTop&&px<SystemParameters.VirtualScreenLeft+SystemParameters.VirtualScreenWidth&&py<SystemParameters.VirtualScreenTop+SystemParameters.VirtualScreenHeight){w.Left=px;w.Top=py;}
 else if(compact)w.Left=Area().Right-w.Width-10;
 Fit();Pin(opts.Contains("pin")||opts.Count==0);if(opts.Contains("auto"))B("hide").RaiseEvent(new RoutedEventArgs(Button.ClickEvent));Storage();var last=Read("Last.txt").FirstOrDefault();Go(Directory.Exists(last)?last:library);if(opts.Contains("favorites"))Favorites();Info("Click to preview  ·  Drag to copy");timer.Start();};
 w.Closing+=(o,e)=>{if(copying){e.Cancel=true;Info("Please wait for copying to finish");return;}Safe(()=>File.WriteAllLines(Path.Combine(app,"Panel.txt"),new[]{compact?"compact":"expanded",autoHide?"auto":"manual",w.Topmost?"pin":"normal",favorites?"favorites":"folder",w.Left.ToString(),w.Top.ToString()}));view++;timer.Stop();ClosePreview();if(watcher!=null)watcher.Dispose();};
 }
 static void Check(Studio s){
 string sample=Path.Combine(home,"Samples"),dest=Path.Combine(home,"Check copies");
 Directory.CreateDirectory(dest);s.L("storage").Text="My Files   ·   "+Size(Bytes(new DirectoryInfo(library)));s.dir=sample;s.links.AddRange(new[]{"Ready to Edit","Finished Clips","SFX"});s.Places();s.path.Text=sample;
 foreach(var f in Directory.GetFileSystemEntries(sample)){
 bool d=Directory.Exists(f);string kind=d?"Folder":Kind(f);
 var tile=new Tile{Full=f,Name=Path.GetFileName(f),Kind=kind,Glyph=d?"\uE8B7":"\uE8D6",Tint="#BAA9FF",Badge=kind,Label=d?"FOLDER":kind=="Video"?"▶  MP4":Size(new FileInfo(f).Length)};
 if(kind=="Video"||kind=="Images")tile.Pic=Thumbnail(tile,false);
 s.all.Add(tile);CopyItem(f,dest);}
 s.all=s.all.OrderByDescending(t=>t.Dir).ToList();s.Info("Click to preview  ·  Drag to copy");
 if(s.compact)s.Places();int width=s.compact?298:820;var c=(FrameworkElement)s.w.Content;s.w.Content=null;var b=new Border{Child=c,Background=s.w.Background,Resources=s.w.Resources};
 System.Windows.Documents.TextElement.SetForeground(b,s.w.Foreground);System.Windows.Documents.TextElement.SetFontSize(b,13);
 for(int k=0;k<2;k++){s.Filter();b.Measure(new Size(width,680));b.Arrange(new Rect(0,0,width,680));b.UpdateLayout();}
 var bmp=new RenderTargetBitmap(width,680,96,96,PixelFormats.Pbgra32);bmp.Render(b);var enc=new PngBitmapEncoder();enc.Frames.Add(BitmapFrame.Create(bmp));using(var st=File.Create(Path.Combine(home,s.compact?"Compact.png":"Preview.png")))enc.Save(st);
 }
 [STAThread]static void Main(string[] args){try{var a=new Application();var s=new Studio();s.Init();if(args.Length==1&&args[0]=="--overlay"){
 s.w.ShowInTaskbar=false;s.w.Opacity=0;
 s.w.Loaded+=(o,e)=>{
 s.Mode(false);s.w.UpdateLayout();s.Mode(true);s.w.UpdateLayout();
 if(!s.w.Topmost||s.w.ActualWidth>460)throw new Exception("compact");
 s.w.Left=s.Area().Right-s.w.ActualWidth;s.Fit();s.Fold(true);s.w.UpdateLayout();
 if(!s.folded||s.w.ActualWidth>60)throw new Exception("fold "+s.w.ActualWidth);
 s.Fold(false);s.w.UpdateLayout();if(s.w.ActualWidth<286)throw new Exception("restore");
 s.Mode(false);s.w.UpdateLayout();if(s.w.ActualWidth<750)throw new Exception("expand");
 s.Favorites();s.Go(library);File.WriteAllText(Path.Combine(app,"Overlay.txt"),"Pinned, snapped, folded, restored, expanded, navigated");s.w.Close();};}
 if(args.Length==1&&args[0]=="--playtest"){
 s.w.ShowInTaskbar=false;s.w.Opacity=0;var timeout=new DispatcherTimer{Interval=TimeSpan.FromSeconds(15)};
 timeout.Tick+=(o,e)=>{File.WriteAllText(Path.Combine(app,"Play.txt"),"timeout "+s.L("description").Text);s.w.Close();};
 s.media.MediaOpened+=(o,e)=>{File.WriteAllText(Path.Combine(app,"Play.txt"),"Loaded "+s.media.NaturalVideoWidth+" x "+s.media.NaturalVideoHeight+" "+s.media.NaturalDuration);s.w.Close();};
 s.w.Loaded+=(o,e)=>{timeout.Start();s.Preview(new Tile{Full=Path.Combine(home,"Samples","Balanced captions.mp4"),Name="Sample",Kind="Video"});};}
 if(args.Length==1&&args[0]=="--canceltest"){
 var ct=new System.Threading.CancellationTokenSource();var j=new Job{token=ct.Token};
 var output=Path.Combine(home,"CancelCheck");Directory.CreateDirectory(output);
 j.notify=t=>{if(t.done>0)ct.Cancel();};try{j.Run(new[]{ff},output);throw new Exception("not canceled");}catch(OperationCanceledException){}
 if(Directory.GetFiles(output).Length!=0)throw new Exception("Partial file left behind");
 File.WriteAllText(Path.Combine(app,"CancelCheck.txt"),"Canceled at "+j.done+" bytes. No partial files.");return;}
 if(args.Length==1&&(args[0]=="--check"||args[0]=="--compact")){if(args[0]=="--compact")s.Mode(true);Check(s);return;}a.Run(s.w);}catch(Exception e){File.WriteAllText(Path.Combine(app,"Error.txt"),e.ToString());Environment.ExitCode=1;}}
}
