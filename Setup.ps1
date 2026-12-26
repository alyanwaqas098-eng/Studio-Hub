$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$cap='Studios/Caption Studio'
$tools="$cap/Tools"
New-Item -ItemType Directory -Force $tools | Out-Null
foreach($exe in 'ffmpeg.exe','ffprobe.exe'){
    if (!(Test-Path "$tools/$exe")){Copy-Item (Get-Command $exe -CommandType Application -ErrorAction Stop).Source $tools}
}
foreach($name in 'Files','SFX'){Copy-Item "$tools/ffmpeg.exe" "Studios/$name Studio/Studio/" -Force}
if (!(Test-Path "$cap/Runtime/pythonw.exe")){
    if (!(Test-Path "$cap/Runtime/Scripts/python.exe")){py -3.12 -m venv "$cap/Runtime"}
    $python="$cap/Runtime/Scripts/python.exe"
    & $python -m pip install -r requirements.txt
    if ($LASTEXITCODE){throw 'Python package installation failed'}
    if (!(Test-Path "$cap/Model/model.bin")){
        & $python -c "from huggingface_hub import snapshot_download; snapshot_download('Systran/faster-whisper-small',local_dir='Studios/Caption Studio/Model',allow_patterns=['config.json','model.bin','tokenizer.json','vocabulary.txt'])"
        if ($LASTEXITCODE){throw 'Speech model download failed'}
    }
}
& ./Build.ps1
