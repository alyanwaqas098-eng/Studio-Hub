$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$fw = 'C:/Windows/Microsoft.NET/Framework64/v4.0.30319'
foreach ($name in 'SFX','Files') {
    Push-Location "Studios/$name Studio/Studio/Source"
    try {
        & ./compile.ps1
        if ($LASTEXITCODE) { throw "Failed to build $name" }
        Copy-Item Main.xaml ../Main.xaml -Force
        Copy-Item "${name}Studio.exe" ../../ -Force
    } finally { Pop-Location }
}
Push-Location Hub
try {
    & "$fw/csc.exe" /nologo /target:winexe /optimize+ /win32icon:Hub.ico /out:StudioHub.exe /r:"$fw/WPF/PresentationFramework.dll" /r:"$fw/WPF/WindowsBase.dll" /r:"$fw/WPF/PresentationCore.dll" /r:"$fw/System.Xaml.dll" /resource:Main.xaml /resource:0.png /resource:1.png /resource:2.png Hub.cs
    if ($LASTEXITCODE) { throw 'Hub build failed' }
    Copy-Item StudioHub.exe '../Studio Hub.exe' -Force
} finally { Pop-Location }
