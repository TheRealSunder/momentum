@echo off
setlocal
cd /d "%~dp0"
where npm.cmd >nul 2>nul
if errorlevel 1 (
  echo Install Node.js 22.12 or newer with npm first.
  pause
  exit /b 1
)
if not exist "node_modules\electron\dist\electron.exe" (
  call npm ci --no-audit --no-fund
  if errorlevel 1 (
    pause
    exit /b 1
  )
)
powershell.exe -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop'; $root=(Get-Location).Path; $link=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $root 'Timado.lnk')); $link.TargetPath=Join-Path $root 'node_modules\electron\dist\electron.exe'; $link.Arguments=[char]34 + $root + [char]34; $link.WorkingDirectory=$root; $link.IconLocation=(Join-Path $root 'Timado.ico') + ',0'; $link.Description='Timado focus timer'; $link.Save()"
if errorlevel 1 (
  pause
  exit /b 1
)
start "" "%~dp0Timado.lnk"
