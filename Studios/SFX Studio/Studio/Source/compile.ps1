$fw="C:/Windows/Microsoft.NET/Framework64/v4.0.30319"
& "$fw/csc.exe" /nologo /target:winexe /win32icon:SFX.ico /optimize+ /out:SFXStudio.exe /r:"$fw/WPF/PresentationFramework.dll" /r:"$fw/WPF/WindowsBase.dll" /r:"$fw/WPF/PresentationCore.dll" /r:"$fw/System.Xaml.dll" App.cs

