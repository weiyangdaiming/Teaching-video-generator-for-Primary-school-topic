# Windows Packaging

This folder packages the project as a Windows desktop application with PyInstaller.

## Build

Run these commands in PowerShell on Windows:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\packaging\windows\build_windows.ps1
```

To skip tests during packaging:

```powershell
.\packaging\windows\build_windows.ps1 -SkipTests
```

The packaged app is written to:

```text
dist\MathVideoGenerator\MathVideoGenerator.exe
```

## Runtime Files

The executable keeps writable files beside the app:

- `.env` for provider keys and runtime settings
- `data\mathvideo.db` for job records
- `outputs\<job_id>\` for generated lesson plans, slides, audio, subtitles, and videos

Use `mock` providers in `.env` for offline testing. Real DeepSeek, OpenAI, or vocu.ai generation requires valid API keys.

## External Requirements

The app can locate bundled `imageio-ffmpeg` for ffmpeg when available, but a system ffmpeg installation is still recommended for video generation. Install TeX Live or another `xelatex` distribution before running LaTeX/PDF pipeline steps.
