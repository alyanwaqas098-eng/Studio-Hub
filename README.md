# Studio Hub

A starter open-source Windows toolkit for video editors. Keep a small remote above your editor and switch between three independent studios.

- **Caption Studio** transcribes speech locally and exports animated captions.
- **SFX Studio** previews sounds, trims selections and lets you drag files into your editor.
- **Files Studio** keeps a floating file shelf with previews, favorites and linked folders.

This is an early release. More updates are planned. Bugs, ideas, testing and pull requests are welcome.

## Windows 11 setup

1. Extract the source ZIP into a short writable path, for example C:\StudioHub.
2. Install Python 3.12 x64 with Tk and the Python launcher. Install a standalone FFmpeg build with ffmpeg.exe and ffprobe.exe on PATH. Windows .NET Framework 4.8 is required.
3. Open PowerShell in the extracted folder. Review and run `.\Setup.ps1`. This compiles the Windows apps, installs Python packages and downloads the small Whisper model. The first setup requires internet access and several GB free.
4. Open **Studio Hub.exe**. Press M for the mini remote. Press Ctrl+M in Files Studio for compact mode.

## Optional media

Download individual packs from [Releases](https://github.com/alyanwaqas098-eng/Studio-Hub/releases). Extract each ZIP directly into the project root, merging Studios. Restart SFX Studio. Open **Free Library** for Sounds, LUTs, Motion and Arrows. Background tracks appear under **Music**. MOGRT templates require a compatible editor.

Files imported into My Files are local copies. Linked folders refer to the originals. Keep a backup before updating. Do not commit user libraries, settings, caches or recordings.

## Contributing

Run `.\Build.ps1` after changing C# or the source XAML. Test on Windows and describe your changes in a pull request. Please keep sample media and personal paths out of issues and commits.

Original project code is MIT licensed. Fonts and computer vision models retain their included licenses. Runtime dependencies and release media are separate from the MIT license. No blanket reuse or relicensing of third-party media is implied.
