using System;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Diagnostics;
using System.Windows;
using System.Windows.Input;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Markup;
using System.Windows.Interop;
using System.Windows.Threading;
using System.Runtime.InteropServices;
class Hub {
 [DllImport("dwmapi.dll")]static extern int DwmSetWindowAttribute(IntPtr h,int a,ref int value,int size);
 [StructLayout(LayoutKind.Sequential)]struct Margins {public int left,right,top,bottom;}
 [DllImport("dwmapi.dll")]static extern int DwmExtendFrameIntoClientArea(IntPtr h,ref Margins m);
 [DllImport("user32.dll")]static extern bool ShowWindowAsync(IntPtr h,int code);
 [DllImport("user32.dll")]static extern bool IsIconic(IntPtr h);
 [DllImport("user32.dll")]static extern bool SetForegroundWindow(IntPtr h);
 static string desktop=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"Studios");
 static string user=Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
 static string[] names={"Caption Studio","SFX Studio","Files Studio"};
 static string[] paths={@"Runtime\pythonw.exe","SFXStudio.exe","FilesStudio.exe"};
 static string Exe(int i){var path=Path.Combine(desktop,names[i],paths[i]);return i==0 && !File.Exists(path)?Path.Combine(desktop,names[i],@"Runtime\Scripts\pythonw.exe"):path;}
 static string script=Path.Combine(desktop,@"Caption Studio\App\studio.pyw");
 [DllImport("user32.dll")]static extern bool SetWindowPos(IntPtr hwnd,IntPtr after,int x,int y,int width,int height,uint flags);
 Window w; bool[] pending=new bool[3];DateTime[] wait=new DateTime[3];DispatcherTimer timer=new DispatcherTimer();
 T Get<T>(string n)where T:class{return (T)w.FindName(n);}
 Button Btn(string n){return Get<Button>(n);}
 static Stream Resource(string s){return Assembly.GetExecutingAssembly().GetManifestResourceStream(s);}
 void ImageSet(string n,string src){using(var stream=Resource(src)){
 var b=new BitmapImage();b.BeginInit();b.CacheOption=BitmapCacheOption.OnLoad;b.StreamSource=stream;b.EndInit();b.Freeze();Get<Image>(n).Source=b;}}
 static Brush ColorOf(string c){return (Brush)new BrushConverter().ConvertFromString(c);}
 static IntPtr Running(int i){
 foreach(var p in Process.GetProcessesByName(Path.GetFileNameWithoutExtension(paths[i]))){
 using(p){try{if(p.MainWindowHandle!=IntPtr.Zero&&p.MainWindowTitle.StartsWith(names[i],StringComparison.OrdinalIgnoreCase)&&string.Equals(p.MainModule.FileName,Exe(i),StringComparison.OrdinalIgnoreCase))return p.MainWindowHandle;}catch{}}}
 return IntPtr.Zero;
 }
 void Refresh(){for(int i=0;i<3;i++){
 bool active=Running(i)!=IntPtr.Zero,opening=!active&&wait[i]>DateTime.UtcNow;
 if(active&&pending[i]&&w.Topmost){pending[i]=false;SetWindowPos(new WindowInteropHelper(w).Handle,new IntPtr(-1),0,0,0,0,0x13);}
 if(active)wait[i]=DateTime.MinValue;
 Get<TextBlock>("state"+i).Text=active?"●":"";
 Get<TextBlock>("caption"+i).Text=active?"Switch":opening?"Opening…":"Open";
 Btn("go"+i).IsEnabled=!opening;}}
 static ProcessStartInfo LaunchInfo(int i){
 if(!File.Exists(Exe(i))||(i==0&&!File.Exists(script)))throw new FileNotFoundException("Could not find "+names[i]+" in the Studios folder.");
 return new ProcessStartInfo(Exe(i),i==0?"-I -B \""+script+"\"":""){WorkingDirectory=Path.Combine(desktop,names[i]),UseShellExecute=false};
 }
 static void Focus(IntPtr h){if(IsIconic(h))ShowWindowAsync(h,9);SetForegroundWindow(h);}
 void Launch(int i){
 try{pending[i]=true;if(!w.Topmost)TogglePin();IntPtr active=Running(i);
 if(active!=IntPtr.Zero)Focus(active);
 else{Process.Start(LaunchInfo(i));wait[i]=DateTime.UtcNow.AddSeconds(10);}
 Refresh();}
 catch(Exception ex){MessageBox.Show(w,ex.Message,"Studio Hub");}}
 void TogglePin(){w.Topmost=!w.Topmost;Btn("pin").Content=w.Topmost?"Unpin":"Pin";Btn("pin").Background=ColorOf(w.Topmost?"#434D6269":"#14FFFFFF");}
 bool mini;
 void Mini(bool small){
 mini=small;w.Width=small?254:382;w.Height=small?84:184;
 Get<DockPanel>("bar").Visibility=small?Visibility.Collapsed:Visibility.Visible;
 Get<DockPanel>("grip").Visibility=small?Visibility.Visible:Visibility.Collapsed;
 Btn("mini").Content=small?"›":"‹";
 for(int i=0;i<3;i++){Get<StackPanel>("labels"+i).Visibility=small?Visibility.Collapsed:Visibility.Visible;
 var pic=Get<Image>("icon"+i);pic.Width=pic.Height=small?50:65;}
 var a=SystemParameters.WorkArea;if(w.Left>=a.Left&&w.Left<a.Right&&w.Top>=a.Top&&w.Top<a.Bottom){w.Left=Math.Min(w.Left,a.Right-w.Width);w.Top=Math.Min(w.Top,a.Bottom-w.Height);}
 }
 void Init(){using(var xml=Resource("Main.xaml"))w=(Window)XamlReader.Load(xml);
 TogglePin();
 Btn("mini").Click+=(o,e)=>Mini(!mini);
 Get<DockPanel>("grip").MouseLeftButtonDown+=(o,e)=>w.DragMove();
 for(int i=0;i<3;i++){int k=i;ImageSet("icon"+i,i+".png");Btn("go"+i).Click+=(o,e)=>Launch(k);}
 Btn("exit").Click+=(o,e)=>w.Close();Btn("min").Click+=(o,e)=>w.WindowState=WindowState.Minimized;
 Btn("pin").Click+=(o,e)=>TogglePin();
 Get<DockPanel>("handle").MouseLeftButtonDown+=(o,e)=>{if(e.LeftButton==MouseButtonState.Pressed)w.DragMove();};
 w.PreviewKeyDown+=(o,e)=>{if(e.Key==Key.Escape)Mini(true);if(e.Key==Key.M)Mini(!mini);if(e.Key>=Key.D1&&e.Key<=Key.D3){int k=(int)e.Key-(int)Key.D1;if(Btn("go"+k).IsEnabled)Launch(k);}};
 w.Loaded+=(o,e)=>{Refresh();timer.Start();};timer.Interval=TimeSpan.FromSeconds(2);timer.Tick+=(o,e)=>{if(w.WindowState!=WindowState.Minimized)Refresh();};
 w.Activated+=(o,e)=>Refresh();
 var area=SystemParameters.WorkArea;w.Left=area.Left+18;w.Top=area.Top+22;double scale=Math.Min(1,Math.Min((area.Width-20)/382,(area.Height-20)/184));
 if(scale<1){w.Width=382*scale;w.Height=184*scale;Get<Grid>("surface").LayoutTransform=new ScaleTransform(scale,scale);}
 }
 void Check(){
 for(int i=0;i<3;i++){if(Directory.Exists(desktop))LaunchInfo(i);}

 w.ShowInTaskbar=false;w.Opacity=0;w.Show();w.UpdateLayout();
 Mini(true);w.UpdateLayout();Mini(false);w.UpdateLayout();
 var img=new RenderTargetBitmap(382,184,96,96,PixelFormats.Pbgra32);img.Render(Get<Grid>("surface"));
 var pixels=new byte[382*184*4];img.CopyPixels(pixels,382*4,0);int translucent=Enumerable.Range(0,382*184).Count(i=>pixels[4*i+3]>0&&pixels[4*i+3]<240);if(translucent<30000)throw new Exception("Missing alpha");File.WriteAllText("check.txt",translucent+" translucent pixels");var enc=new PngBitmapEncoder();enc.Frames.Add(BitmapFrame.Create(img));using(var f=File.Create("Hub-preview.png"))enc.Save(f);w.Close();
 }
 [STAThread] static int Main(string[] args){bool check=args.Contains("--check");try{
 if(!check)foreach(var p in Process.GetProcessesByName(Process.GetCurrentProcess().ProcessName))using(p){if(p.Id!=Process.GetCurrentProcess().Id&&p.MainWindowHandle!=IntPtr.Zero&&p.MainWindowTitle=="Studio Hub"){Focus(p.MainWindowHandle);return 0;}}
 var app=new Application();var hub=new Hub();hub.Init();if(check)hub.Check();else app.Run(hub.w);return 0;}
 catch(Exception e){if(check)File.WriteAllText("check.txt",e.ToString());else MessageBox.Show(e.Message,"Studio Hub");return 1;}}
}


