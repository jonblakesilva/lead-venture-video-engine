@echo off
rem Windows: double-click this file to start. Installs what is missing, checks the computer, opens the app.
setlocal
cd /d "%~dp0"
title Video Engine

where winget >nul 2>nul
if %errorlevel%==0 (
  where python >nul 2>nul || (echo. & echo == Installing Python & winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements)
  where node >nul 2>nul || (echo. & echo == Installing Node.js & winget install -e --id OpenJS.NodeJS.LTS --accept-source-agreements --accept-package-agreements)
  where ffmpeg >nul 2>nul || (echo. & echo == Installing FFmpeg & winget install -e --id Gyan.FFmpeg --accept-source-agreements --accept-package-agreements)
)

set "PY=python"
where py >nul 2>nul && set "PY=py -3"
%PY% -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>nul
if errorlevel 1 goto need_restart
where node >nul 2>nul || goto need_restart
where ffmpeg >nul 2>nul || goto need_restart

if not exist ".venv\Scripts\python.exe" (
  echo. & echo == Setting up a private Python space for this project ^(first time only^)
  %PY% -m venv .venv || goto failed
)
set "VPY=.venv\Scripts\python.exe"

if not exist ".venv\.installed" (
  echo. & echo == Installing the Python parts ^(a few minutes the first time^)
  "%VPY%" -m pip install --quiet --upgrade pip
  "%VPY%" -m pip install --quiet -r requirements.txt || goto failed
  "%VPY%" -m pip install --quiet -r requirements-media.txt keyring || echo Photo extras did not install. Videos still work.
  echo done> ".venv\.installed"
)

if not exist "node_modules\remotion" (
  echo. & echo == Installing the video parts ^(a few minutes the first time^)
  call npm install --no-fund --no-audit || goto failed
)

echo. & echo == Checking this computer
"%VPY%" scripts\doctor.py || goto fix

echo. & echo == Opening the app. Leave this window open while you work. Close it to stop.
"%VPY%" scripts\app.py --open
goto end

:need_restart
echo.
echo Python 3.11+, Node.js 22+ and FFmpeg are needed.
echo If they were just installed above, close this window and double-click this file again.
echo Otherwise install them from python.org, nodejs.org and ffmpeg.org, then try again.
goto end
:fix
echo.
echo Fix the lines marked FIX above, then double-click this file again.
goto end
:failed
echo.
echo Something failed to install. Check your internet and double-click this file again.
:end
echo.
pause
