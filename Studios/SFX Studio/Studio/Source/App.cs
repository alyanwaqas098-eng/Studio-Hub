using System;
using System.Windows;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Markup;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Threading;
using System.Windows.Interop;
using System.Runtime.InteropServices;
using System.IO;
using System.Linq;
using System.Diagnostics;
using System.Collections.Generic;
using System.Threading.Tasks;
using System.Security.Cryptography;
using System.Text.RegularExpressions;
using Microsoft.Win32;
using Path=System.IO.Path;
using File=System.IO.File;
class Sound { public string Mark{get;set;}
 public string Graph{get;set;} public Visibility Visibility{get{return Graph==null?Visibility.Collapsed:Visibility.Visible;}}

 public string File{get;set;} public string Title{get;set;} public string Format{get;set;} public string Group{get;set;} public string Star{get;set;}
}
class Studio {
 static string root=AppDomain.CurrentDomain.BaseDirectory, lib=Path.Combine(root,"SFX"), data=Path.Combine(root,"Studio"), cache=Path.Combine(data,"Cache"), ff=Path.Combine(data,"ffmpeg.exe");
 static string[] dirs={"Sound Effects","Background Music","Client Audio","Recordings","Extracted Audio","Edits"};
 static string[] audio=".mp3 .wav .flac .aac .m4a .aif .aiff .ogg .opus .wma .webm".Split(' ');
 static string[] video=".mp4 .mov .mkv .avi .m4v .mts".Split(' ');
 static bool Audio(string f){return audio.Contains(Path.GetExtension(f).ToLowerInvariant());}
 static string Q(string f){return "\""+f+"\"";}
 static string Hash(string s){using(var h=SHA256.Create())return BitConverter.ToString(h.ComputeHash(System.Text.Encoding.UTF8.GetBytes(s))).Replace("-","");}
 static string FileKey(string f){return Hash(f+File.GetLastWriteTimeUtc(f).Ticks+":"+new FileInfo(f).Length);}
 static void FF(string args,string dest){
 string temp=Path.Combine(cache,Guid.NewGuid()+Path.GetExtension(dest));
 try{using(var p=Process.Start(new ProcessStartInfo(ff,"-nostdin -hide_banner -loglevel error "+args+" "+Q(temp)){UseShellExecute=false,CreateNoWindow=true,RedirectStandardError=true})){
 string err=p.StandardError.ReadToEnd();p.WaitForExit();if(p.ExitCode!=0||!File.Exists(temp))throw new Exception("Audio conversion failed. "+err);
 }if(!File.Exists(dest))File.Move(temp,dest);}
 finally{if(File.Exists(temp))File.Delete(temp);}
 }
 static string Decode(string f){
 string path=Path.Combine(cache,FileKey(f)+".wav");
 if(!File.Exists(path))FF("-i "+Q(f)+" -map 0:a:0 -vn -ar 48000 -ac 2 -c:a pcm_s16le",path);
 return path;
 }
 static byte[] Peaks(string f){
 byte[] peaks=new byte[400];using(var stream=File.OpenRead(f)){
 var r=new BinaryReader(stream);stream.Position=12;
 while(stream.Position+8<stream.Length){var tag=new string(r.ReadChars(4));long size=r.ReadUInt32();if(tag!="data"){stream.Position+=size+size%2;continue;}
 long start=stream.Position;byte[] buf=new byte[65536];long total=Math.Min(size,stream.Length-start);
 while(stream.Position<start+total){long offset=stream.Position-start;int n=stream.Read(buf,0,(int)Math.Min(buf.Length,total-offset));if(n==0)break;
 for(int i=0;i+1<n;i+=4){int bin=(int)((offset+i)*400/total);int v=Math.Abs((int)BitConverter.ToInt16(buf,i))/129;if(v>peaks[bin])peaks[bin]=(byte)v;}}break;}
 }return peaks;
 }
 static string Category(string f){
 if(Free(f)){if(Pack(f)=="Background Music")return "Music";return Path.GetDirectoryName(f).Substring(kit.Length+1).Replace("\\","  /  ");}

 string n=Path.GetFileNameWithoutExtension(f).ToLowerInvariant();
 string sub=Path.GetDirectoryName(f).Substring(lib.Length).Trim('\\');
 if(sub.StartsWith("Background Music",StringComparison.OrdinalIgnoreCase))return "Music"+sub.Substring(16);
 if(sub!="Sound Effects"&&sub!="")return sub.Replace("\\","  /  ");
 string[] cats={"Transitions|whoosh|swoosh|swish|transition","Impact|boom|hit|impact|thud|crack|punch|bass|explosion","Suspense|ris(er|ing)|tension|build|dramatic|horror|scary","Money|cash|coin|money|register","Interface|click|mouse|keyboard|camera|shutter|notification|ding|pop|button","Reactions|laugh|meme|fun|bruh|trombone|cricket|fail|scream|among|wow","Voices|voice|speech|talk"};
 foreach(string c in cats){int k=c.IndexOf('|');if(Regex.IsMatch(n,c.Substring(k+1)))return c.Substring(0,k);}
 return "Sound Effects";
 }
 static void Setup(){Directory.CreateDirectory(cache);foreach(var d in dirs)Directory.CreateDirectory(Path.Combine(lib,d));}
 Window w; T Find<T>(string s) where T:class{return (T)w.FindName(s);}
 Button B(string s){return Find<Button>(s);} TextBlock L(string s){return Find<TextBlock>(s);}
 bool Check(string s){return Find<CheckBox>(s).IsChecked==true;}
 MediaPlayer player=new MediaPlayer();ListBox list;Canvas wave;TextBox search;
 List<string> saved=new List<string>(),files=new List<string>();
 static string kit=Path.Combine(data,"Creator Library");
 static bool Free(string f){return f.StartsWith(kit+"\\",StringComparison.OrdinalIgnoreCase);}
 static string Pack(string f){return f.Substring(kit.Length+1).Split('\\')[0];}
 static bool Playable(string f){return Audio(f)||Path.GetExtension(f).ToLowerInvariant()==".mp4";}
 static IEnumerable<string> Library(){return Directory.Exists(kit)?Directory.EnumerateFiles(kit,"*",SearchOption.AllDirectories).Where(f=>Playable(f)||new[]{".mov",".cube",".vlt",".mogrt"}.Contains(Path.GetExtension(f).ToLowerInvariant())):Enumerable.Empty<string>();}
 string pack="Sounds";
 Dictionary<string,string> graphs=new Dictionary<string,string>();
 string Graph(string f){string graph;return graphs.TryGetValue(f,out graph)?graph:null;}

 static string Section(string f){
 switch(Pack(f)){case "LUTs":return "LUTs";case "Motion Elements":return "Motion";case "Arrow Animations":return "Arrows";default:return "Sounds";}
 }
 static List<string> Index(){
 var local=Directory.GetFiles(lib,"*",SearchOption.AllDirectories).Where(Audio).ToList();
 var music=local.Where(f=>Category(f).StartsWith("Music")).Select(Digest).ToList();
 return local.Concat(Library().Where(f=>Pack(f)!="Background Music"||!music.Contains(Digest(f)))).OrderBy(f=>Path.GetFileName(f),StringComparer.OrdinalIgnoreCase).ToList();
 }
 string tab="Free Library",current="",decoded="",played="",hoverPath="";byte[] peaks;
 double dur,lo,hi,anchor;volatile bool dirty;bool playing,selecting,recording,scanning,processed;
 Point? down; DispatcherTimer tick=new DispatcherTimer(),refresh=new DispatcherTimer(),linger=new DispatcherTimer();FileSystemWatcher watcher;
 Random rand=new Random();IntPtr hwnd;
 [DllImport("user32.dll")] static extern bool RegisterHotKey(IntPtr h,int id,uint mod,uint key);
 [DllImport("user32.dll")] static extern bool UnregisterHotKey(IntPtr h,int id);
 [DllImport("winmm.dll",CharSet=CharSet.Unicode)]static extern int mciSendString(string cmd,System.Text.StringBuilder s,int n,IntPtr cb);
 static int Mic(string s){return mciSendString(s,null,0,IntPtr.Zero);}
 static List<string> Read(string name){string p=Path.Combine(data,name);return File.Exists(p)?File.ReadAllLines(p).ToList():new List<string>();}
 void Store(){File.WriteAllLines(Path.Combine(data,"Saved.txt"),saved);}
 void Info(string s){L("status").Text=s;L("status").ToolTip=s;}
 void ShowList(){
 IEnumerable<string> q=files;
 if(tab=="Free Library")q=q.Where(f=>Free(f)&&Pack(f)!="Background Music"&&Section(f)==pack);

 else if(tab=="Music")q=q.Where(f=>Category(f).StartsWith("Music"));
 else if(tab=="My Sounds")q=q.Where(f=>!Free(f)&&!Category(f).StartsWith("Music"));
 else if(tab=="Favorites")q=q.Where(saved.Contains);
 else if(tab!="All")q=q.Where(f=>Category(f)==tab);
 var terms=Regex.Replace(search.Text.ToLowerInvariant(),"\\b(scary|dramatic|buildup)\\b","suspense").Replace("funny","reaction").Split(' ');
 var rows=q.Select(f=>new Sound{File=f,Graph=Graph(f),Title=Regex.Replace(Path.GetFileNameWithoutExtension(f),"[_-]+"," "),Group=Category(f),Mark=Playable(f)?"▶":"◇",Format=Path.GetExtension(f).TrimStart('.').ToUpperInvariant(),Star=saved.Contains(f)?"★":"☆"}).Where(x=>terms.All(t=>(x.Title+" "+x.Group+" "+x.Format+" "+(x.Group=="Music"?"background music":"")).ToLowerInvariant().Contains(t))).ToList();
 list.ItemsSource=rows;list.SelectedItem=rows.Find(x=>x.File==current);
 var panel=Find<StackPanel>("packs");panel.Visibility=tab=="Free Library"?Visibility.Visible:Visibility.Collapsed;
 foreach(Button b in panel.Children)b.Background=(string)b.Content==pack?Brush("#694D2C"):Brush("#15FFFFFF");
 L("section").Text=tab=="Free Library"?"Asset packs":tab;L("count").Text=rows.Count+(tab=="Free Library"&&pack!="Sounds"?" assets":" sounds");L("hint").Visibility=search.Text==""?Visibility.Visible:Visibility.Hidden;
 foreach(Button b in Find<StackPanel>("tabs").Children)b.Background=(string)b.Content==tab?Brush("#694D2C"):Brush("#15FFFFFF");
 }
 static SolidColorBrush Brush(string c){return (SolidColorBrush)new BrushConverter().ConvertFrom(c);}
 async void Scan(){if(scanning)return;scanning=true;dirty=false;
 try{files=await Task.Run(()=>Index());ShowList();}
 catch(Exception e){Info(e.Message);}finally{scanning=false;}}
 void ChooseTab(string s){linger.Stop();hoverPath="";tab=s;search.Clear();ShowList();}
 void Select(string f){
 if(recording)return;var s=list.Items.Cast<Sound>().FirstOrDefault(x=>x.File==f);if(s!=null)list.SelectedItem=s;
 if(!Playable(f)){Stop();player.Close();current=f;decoded="";played="";dur=lo=0;hi=1;peaks=null;Draw();L("title").Text=Path.GetFileName(f);Info("Drag this file into a compatible editor or folder");return;}
 Load(f);
 }
 async void Load(string f){
 Stop();player.Close();current=f;decoded="";dur=0;peaks=null;lo=0;hi=1;ClearEdits();Draw();L("title").Text=Path.GetFileNameWithoutExtension(f);Info("Preparing audio…");
 try{
 string path=await Task.Run(()=>Decode(f));if(current!=f||recording)return;decoded=path;played=path;processed=false;
 dur=Math.Max(.001,(new FileInfo(path).Length-78)/192000.0);
 player.Open(new Uri(path));player.Play();playing=true;B("play").Content="Ⅱ";Info("Drag a row for the original  •  Select a section below to trim");
 byte[] pts=await Task.Run(()=>Peaks(path));if(f==current){peaks=pts;Draw();
 graphs[f]=string.Join(" ",Enumerable.Range(0,64).Select(i=>{int h=1+(int)(13*Math.Sqrt(pts.Skip(i*pts.Length/64).Take(7).Max()/255.0));return "M"+(3*i)+","+(15-h)+"V"+(15+h);}));
 var row=list.Items.Cast<Sound>().FirstOrDefault(o=>o.File==f);
 if(row!=null){row.Graph=graphs[f];list.Items.Refresh();}
 }
 }catch(Exception e){Info(e.Message);}
 }
 void Stop(){playing=false;player.Pause();player.Position=TimeSpan.FromSeconds(processed?0:lo*dur);B("play").Content="▶";}
 void ClearEdits(){foreach(string n in new[]{"gain","speed","pitch"})Find<ComboBox>(n).SelectedIndex=2;foreach(string n in new[]{"fade","reverse"})Find<CheckBox>(n).IsChecked=false;}
 string Num(double v){return v.ToString("0.######",System.Globalization.CultureInfo.InvariantCulture);}
 string Filters(){
 var a=new List<string>();int g=(Find<ComboBox>("gain").SelectedIndex-2)*3,p=(Find<ComboBox>("pitch").SelectedIndex-2)*2;
 double r=new[]{.6,.8,1,1.25,1.5}[Find<ComboBox>("speed").SelectedIndex],pitch=Math.Pow(2,p/12.0);
 if(lo>0||hi<1){a.Add("atrim=start="+Num(lo*dur)+":end="+Num(hi*dur));a.Add("asetpts=PTS-STARTPTS");}
 if(g!=0)a.Add("volume="+g+"dB");
 if(p!=0){a.Add("asetrate="+Num(Math.Round(48000*pitch)));a.Add("aresample=48000");}
 if(r!=pitch)a.Add("atempo="+Num(r/pitch));
 if(Check("reverse"))a.Add("areverse");
 if(Check("fade")){double len=(hi-lo)*dur/r,fade=Math.Min(.065,len/4);a.Add("afade=t=in:d="+Num(fade)+",afade=t=out:st="+Num(len-fade)+":d="+Num(fade));}
 return string.Join(",",a);
 }
 string Prepare(){if(current!=""&&!Playable(current))return current;
 if(decoded=="")throw new Exception("Choose a sound first.");
 string fx=Filters();if(fx=="")return current;
 string target=Path.Combine(data,"Prepared");Directory.CreateDirectory(target);
 string dest=Path.Combine(target,Short(current)+" - "+Hash(decoded+fx).Substring(0,12)+".wav");
 if(!File.Exists(dest))FF("-i "+Q(decoded)+" -af "+Q(fx)+" -c:a pcm_s16le",dest);
 return dest;
 }
 static string Short(string f){string s=Path.GetFileNameWithoutExtension(f);return s.Substring(0,Math.Min(66,s.Length));}
 void Play(){
 if(recording)return;
 if(playing){player.Pause();playing=false;B("play").Content="▶";return;}
 if(current!=""&&!Playable(current))return; if(decoded==""){if(list.Items.Count>0)Select(((Sound)list.Items[0]).File);return;}
 string path=Prepare();processed=path!=current;if(!processed)path=decoded;
 if(played!=path||player.Position.TotalSeconds>=dur-.002){player.Open(new Uri(path));played=path;}
 player.Play();playing=true;B("play").Content="Ⅱ";
 }
 void Draw(){B("drag").Content=lo>0||hi<1?"Drag selection":"Drag to editor";
 wave.Children.Clear();double width=wave.ActualWidth,h=wave.ActualHeight;if(width<5||h<5)return;
 var img=new DrawingVisual();
 using(var c=img.RenderOpen()){
 var mint=Brush("#F1BC74");var dim=Brush("#6D7076");int n=(int)width/4;
 if(lo>0||hi<1)c.DrawRectangle(Brush("#593F26"),null,new Rect(lo*width,0,(hi-lo)*width,h));
 for(int i=0;i<n;i++){double t=(double)i/n;double amp=peaks==null?2:Math.Max(2,Math.Sqrt(peaks[(int)(t*peaks.Length)]/255.0)*(h-10));c.DrawRoundedRectangle(t>=lo&&t<=hi?mint:dim,null,new Rect(i*4,(h-amp)/2,2.6,amp),1,1);}
 }
 var bmp=new RenderTargetBitmap((int)width,(int)h,96,96,PixelFormats.Pbgra32);bmp.Render(img);wave.Children.Add(new Image{Source=bmp});wave.Children.Add(new System.Windows.Shapes.Rectangle{Width=2,Height=h,Fill=Brushes.White});Update();
 }
 void Update(){double at=player.Position.TotalSeconds;double t=dur>0?at/dur:0;
 if(processed&&player.NaturalDuration.HasTimeSpan)t=lo+(hi-lo)*at/Math.Max(.001,player.NaturalDuration.TimeSpan.TotalSeconds);
 if(wave.Children.Count>1)Canvas.SetLeft(wave.Children[1],Math.Min(1,t)*wave.ActualWidth);
 L("time").Text=dur>0?((lo>0||hi<1)?(lo*dur).ToString("0.00")+" – "+(hi*dur).ToString("0.00")+" s":at.ToString("0.0")+" / "+dur.ToString("0.0")+" s"):"";
 if(playing&&!processed&&hi<1&&t>=hi)Stop();}
 double Frac(MouseEventArgs e){return Math.Max(0,Math.Min(1,e.GetPosition(wave).X/wave.ActualWidth));}
 static string Unique(string dir,string name){string p=Path.Combine(lib,dir,name);for(int i=2;File.Exists(p);i++)p=Path.Combine(lib,dir,Path.GetFileNameWithoutExtension(name)+" ("+i+")"+Path.GetExtension(name));return p;}
 static string Digest(string path){using(var source=File.OpenRead(path))using(var hash=SHA256.Create())return BitConverter.ToString(hash.ComputeHash(source));}
 bool importing;
 async void Import(string[] paths){
 if(importing)return;importing=true;
 int skipped=0;
 try{Info("Adding to your library…");int total=await Task.Run(()=>{
 int n=0;
 var known=Directory.GetFiles(lib,"*",SearchOption.AllDirectories).Where(Audio).GroupBy(f=>new FileInfo(f).Length).ToDictionary(g=>g.Key,g=>g.ToList());
 foreach(string path in paths){
 var batch=Directory.Exists(path)?Directory.GetFiles(path,"*",SearchOption.AllDirectories):new[]{path};
 foreach(string f in batch){
 if(f.StartsWith(lib+"\\",StringComparison.OrdinalIgnoreCase))continue;
 if(Audio(f)){
 long bytes=new FileInfo(f).Length;
 if(!known.ContainsKey(bytes))known[bytes]=new List<string>();
 else if(known[bytes].Count>0){string sum=Digest(f);if(known[bytes].Any(x=>Digest(x)==sum)){skipped++;continue;}}
 known[bytes].Add(f);
 string sub=Directory.Exists(path)?Path.GetFileName(path):dirs[0];Directory.CreateDirectory(Path.Combine(lib,sub));
 File.Copy(f,Unique(sub,Path.GetFileName(f)));n++;}
 else if(video.Contains(Path.GetExtension(f).ToLowerInvariant())){
 FF("-i "+Q(f)+" -map 0:a:0 -vn -c:a pcm_s16le",Unique(dirs[4],Short(f)+".wav"));n++;}
 }}return n;});ChooseTab("My Sounds");search.Clear();Scan();Info(total+" added  •  "+skipped+" duplicates skipped  •  Originals preserved");}
 catch(Exception e){Info(e.Message);}finally{importing=false;}
 }
 void Drag(string f){
 if(string.IsNullOrEmpty(f)||!File.Exists(f))return;
 down=null;linger.Stop();Stop();
 var obj=new DataObject();obj.SetData(DataFormats.FileDrop,new[]{f});
 DragDrop.DoDragDrop(w,obj,DragDropEffects.Copy);Info("Original kept in library");}
 void Record(){
 if(!recording){Stop();current="";decoded="";dur=0;peaks=null;Draw();L("title").Text="Microphone";if(Mic("open new type waveaudio alias studiomic")!=0||Mic("record studiomic")!=0){Mic("close studiomic");Info("Microphone unavailable. Check Windows microphone permissions.");return;}
 recording=true;B("record").Content="Finish";Info("● Recording microphone  •  Click Finish to save");}
 else{string f=Unique(dirs[3],"Recording "+DateTime.Now.ToString("yyyy-MM-dd HHmmss")+".wav");Mic("stop studiomic");int code=Mic("save studiomic "+Q(f));Mic("close studiomic");recording=false;B("record").Content="Record";Info(code==0?"Recording saved in Recordings":"Could not save recording");Scan();}
 }
 void Safe(Action a){try{a();}catch(Exception ex){Info(ex.Message);}}
 void Hook(string name,Action a){B(name).Click+=(o,e)=>Safe(a);}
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

 System.Windows.Shell.WindowChrome.SetWindowChrome(w,new System.Windows.Shell.WindowChrome{CaptionHeight=0,ResizeBorderThickness=new Thickness(6),GlassFrameThickness=new Thickness(0)});
 Action zoom=()=>w.WindowState=w.WindowState==WindowState.Normal?WindowState.Maximized:WindowState.Normal;
 B("quit").Click+=(o,e)=>w.Close();B("maximize").Click+=(o,e)=>zoom();B("minimize").Click+=(o,e)=>w.WindowState=WindowState.Minimized;
 Find<StackPanel>("dragbar").MouseLeftButtonDown+=(o,e)=>{if(e.ClickCount==2)zoom();else if(e.LeftButton==MouseButtonState.Pressed)w.DragMove();};
 }
 void Init(){
 using(var input=File.OpenRead(Path.Combine(data,"Main.xaml")))w=(Window)XamlReader.Load(input);Acrylic();
 search=Find<TextBox>("search");list=Find<ListBox>("list");wave=Find<Canvas>("wave");
 saved=Read("Saved.txt");
 Find<ComboBox>("gain").ItemsSource=new[]{"-6 dB","-3 dB","0 dB","+3 dB","+6 dB"};
 Find<ComboBox>("speed").ItemsSource=new[]{"0.6×","0.8×","1×","1.25×","1.5×"};
 Find<ComboBox>("pitch").ItemsSource=new[]{"-4 st","-2 st","0 st","+2 st","+4 st"};ClearEdits();
 foreach(Button tabButton in Find<StackPanel>("tabs").Children){Button b=tabButton;b.Click+=(o,e)=>{ChooseTab(b.Content.ToString());};}
 Hook("pin",()=>{w.Topmost=!w.Topmost;B("pin").Content=w.Topmost?"Pinned":"Pin";});
 foreach(Button item in Find<StackPanel>("packs").Children){Button b=item;b.Click+=(o,e)=>{pack=(string)b.Content;ChooseTab("Free Library");};}
 Hook("folder",()=>Process.Start("explorer.exe",Q(tab=="Free Library"?Path.Combine(kit,pack=="Motion"?"Motion Elements":pack=="Arrows"?"Arrow Animations":pack=="Sounds"?"Sound Effects":"LUTs"):tab=="Music"?Path.Combine(lib,dirs[1]):lib)));
 Hook("add",()=>{var dlg=new OpenFileDialog{Multiselect=true,Title="Add audio or extract sound from a video",Filter="Audio and video|*.wav;*.mp3;*.m4a;*.flac;*.aac;*.ogg;*.aif;*.aiff;*.opus;*.wma;*.webm;*.mov;*.mp4;*.avi;*.mkv;*.m4v;*.mts"};if(dlg.ShowDialog(w)==true)Import(dlg.FileNames);});
 Hook("play",Play);Hook("stop",Stop);Hook("record",Record);
 Hook("edit",()=>{var p=Find<StackPanel>("tools");p.Visibility=p.IsVisible&&!recording?Visibility.Collapsed:Visibility.Visible;});
 Hook("save",()=>{if(decoded=="")return;string f=Prepare();string dest=Unique(dirs[5],Short(current)+" - Edit"+Path.GetExtension(f));File.Copy(f,dest);Info("Saved to SFX / Edits");Scan();});
 Hook("reset",()=>{lo=0;hi=1;Stop();ClearEdits();Draw();});
 Hook("drag",()=>{string f=Prepare();Info("Ready to drag  •  "+Path.GetFileName(f));});
 player.Volume=.7;Find<Slider>("volume").ValueChanged+=(o,e)=>player.Volume=e.NewValue;
 player.MediaEnded+=(o,e)=>Stop();player.MediaFailed+=(o,e)=>{playing=false;Info("Could not play this sound");};
 search.TextChanged+=(o,e)=>{L("hint").Visibility=search.Text==""?Visibility.Visible:Visibility.Hidden;ShowList();};
 list.AddHandler(Button.ClickEvent,new RoutedEventHandler((o,e)=>{
 Button b=e.OriginalSource as Button;if(b==null)return;string f=b.Tag as string;if(f==null)return;
 if(!saved.Remove(f))saved.Add(f);Store();ShowList();e.Handled=true;}));
 list.PreviewMouseLeftButtonDown+=(o,e)=>{
 var item=ItemsControl.ContainerFromElement(list,e.OriginalSource as DependencyObject) as ListBoxItem;
 if(item==null||e.GetPosition(item).X>item.ActualWidth-44)return;
 down=e.GetPosition(list);linger.Stop();var clicked=((Sound)item.DataContext).File;if(clicked==current && decoded!="" && (lo>0||hi<1))Safe(Play);else Select(clicked);};
 list.PreviewMouseLeftButtonUp+=(o,e)=>down=null;
 list.PreviewMouseMove+=(o,e)=>{
 if(e.LeftButton==MouseButtonState.Pressed&&down.HasValue&&(e.GetPosition(list)-down.Value).Length>6){Safe(()=>Drag(decoded!=""&&(lo>0||hi<1)?Prepare():current));return;}
 if(e.LeftButton==MouseButtonState.Released)down=null;
 if(!Check("hover")||down.HasValue)return;
 var item=ItemsControl.ContainerFromElement(list,e.OriginalSource as DependencyObject) as ListBoxItem;
 if(item!=null){string f=((Sound)item.DataContext).File;if(f!=hoverPath){linger.Stop();hoverPath=f;linger.Start();}}};
 list.MouseLeave+=(o,e)=>{linger.Stop();hoverPath="";};
 linger.Interval=TimeSpan.FromMilliseconds(350);linger.Tick+=(o,e)=>{linger.Stop();if(Check("hover")&&hoverPath!=current&&hoverPath!="")Select(hoverPath);};
 B("drag").PreviewMouseLeftButtonDown+=(o,e)=>down=e.GetPosition(B("drag"));
 B("drag").PreviewMouseMove+=(o,e)=>{if(down.HasValue&&e.LeftButton==MouseButtonState.Pressed&&(e.GetPosition(B("drag"))-down.Value).Length>5){down=null;B("drag").ReleaseMouseCapture();Safe(()=>Drag(Prepare()));}};
 wave.SizeChanged+=(o,e)=>Draw();
 wave.MouseLeftButtonDown+=(o,e)=>{if(decoded=="")return;Stop();anchor=Frac(e);selecting=true;wave.CaptureMouse();};
 wave.MouseMove+=(o,e)=>{if(!selecting)return;double f=Frac(e);lo=Math.Min(anchor,f);hi=Math.Max(anchor,f);Draw();};
 wave.MouseLeftButtonUp+=(o,e)=>{if(!selecting)return;selecting=false;wave.ReleaseMouseCapture();
 if(Math.Abs(Frac(e)-anchor)*wave.ActualWidth<4||(hi-lo)*dur<.02){lo=0;hi=1;if(played!=decoded){played=decoded;player.Open(new Uri(decoded));}processed=false;player.Position=TimeSpan.FromSeconds(anchor*dur);player.Play();playing=true;B("play").Content="Ⅱ";}
 else Info("Selection ready  •  Play to preview or drag the amber button");Draw();};
 w.PreviewDragOver+=(o,e)=>{e.Effects=e.Data.GetDataPresent(DataFormats.FileDrop)?DragDropEffects.Copy:DragDropEffects.None;e.Handled=true;};
 w.Drop+=(o,e)=>{if(e.Data.GetDataPresent(DataFormats.FileDrop))Import((string[])e.Data.GetData(DataFormats.FileDrop));};
 w.PreviewKeyDown+=(o,e)=>{if(e.Key==Key.Escape){Stop();search.Clear();}if(e.Key==Key.Space&&!search.IsKeyboardFocused){Safe(Play);e.Handled=true;}if(e.Key==Key.F&&Keyboard.Modifiers==ModifierKeys.Control)search.Focus();};
 tick.Interval=TimeSpan.FromMilliseconds(40);tick.Tick+=(o,e)=>{if(playing)Update();};tick.Start();
 watcher=new FileSystemWatcher(lib){IncludeSubdirectories=true,NotifyFilter=NotifyFilters.FileName|NotifyFilters.DirectoryName|NotifyFilters.LastWrite};
 watcher.Created+=(o,e)=>dirty=true;watcher.Deleted+=(o,e)=>dirty=true;watcher.Changed+=(o,e)=>dirty=true;watcher.Renamed+=(o,e)=>dirty=true;watcher.EnableRaisingEvents=true;
 refresh.Interval=TimeSpan.FromMilliseconds(900);refresh.Tick+=(o,e)=>{if(dirty)Scan();};refresh.Start();
 w.SourceInitialized+=(o,e)=>{hwnd=new WindowInteropHelper(w).Handle;
 HwndSource.FromHwnd(hwnd).AddHook((IntPtr h,int msg,IntPtr wp,IntPtr lp,ref bool handled)=>{
 if(msg==0x312&&wp.ToInt32()==99){if(w.IsActive)w.WindowState=WindowState.Minimized;else{w.WindowState=WindowState.Normal;w.Activate();search.Focus();}handled=true;}return IntPtr.Zero;});
 Info(RegisterHotKey(hwnd,99,3,83)?"Ctrl + Alt + S  •  Show or minimize    /    Drop audio, folders or video here":"Drop audio, folders or video here  •  Global shortcut unavailable");};
 w.Closing+=(o,e)=>{if(importing){e.Cancel=true;Info("Wait for import to finish");return;}if(recording)Record();UnregisterHotKey(hwnd,99);player.Close();watcher.Dispose();};
 w.Loaded+=(o,e)=>Scan();
 }
 [STAThread]static void Main(string[] args){
 try{Setup();
 foreach(string tmp in Directory.GetFiles(cache,"*.wav"))try{if(File.GetLastWriteTimeUtc(tmp)<DateTime.UtcNow.AddDays(-2))File.Delete(tmp);}catch(IOException){}
 var app=new Application();var s=new Studio();s.Init();
 if(args.Length>0&&args[0]=="--check"){
 if(args.Length>1)kit=args[1];
 var paths=Library().Where(Audio).Where(path=>path.EndsWith(".wav")).ToArray();s.tab="Free Library";
 s.files=Library().ToList();foreach(var k in new[]{"Sounds","LUTs","Motion","Arrows"}){s.pack=k;s.ShowList();Console.WriteLine(s.list.Items.Count);if(s.list.Items.Count==0)throw new Exception(k);if(k!="Sounds"){s.Select(((Sound)s.list.Items[0]).File);if(!File.Exists(s.Prepare()))throw new Exception("drag");}}s.pack="Sounds";
 var f=paths.OrderByDescending(x=>new FileInfo(x).Length).First();s.current=f;s.decoded=Decode(f);s.dur=(new FileInfo(s.decoded).Length-78)/192000.0;
 s.peaks=Peaks(s.decoded);s.hi=.55;s.lo=.1;s.Find<CheckBox>("fade").IsChecked=true;var edited=s.Prepare();
 s.files=Library().ToList();s.ShowList();var content=(FrameworkElement)s.w.Content;s.w.Content=null;var border=new Border{Child=content,Background=s.w.Background,Resources=s.w.Resources};System.Windows.Documents.TextElement.SetForeground(border,s.w.Foreground);System.Windows.Documents.TextElement.SetFontSize(border,13);s.L("title").Text=Short(f);s.Info("Ctrl + Alt + S   •   Show or minimize");border.Measure(new Size(950,725));border.Arrange(new Rect(0,0,950,725));border.UpdateLayout();s.Draw();border.UpdateLayout();
 var img=new RenderTargetBitmap(950,725,96,96,PixelFormats.Pbgra32);img.Render(border);var enc=new PngBitmapEncoder();enc.Frames.Add(BitmapFrame.Create(img));using(var st=File.Create(Path.Combine(data,"Layout.png")))enc.Save(st);
 File.WriteAllText(Path.Combine(data,"Check.txt"),paths.Length+" sounds, peak "+s.peaks.Max()+", trim bytes "+new FileInfo(edited).Length);return;}
 app.Run(s.w);}
 catch(Exception e){File.WriteAllText(Path.Combine(root,"Studio-error.txt"),e.ToString());Environment.ExitCode=1;}}
}




