@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONUTF8=1
where ffmpeg >nul 2>nul || (echo [ERROR] ffmpeg was not found in PATH. & pause & exit /b 1)
where curl >nul 2>nul || (echo [ERROR] curl was not found in PATH. & pause & exit /b 1)
if not exist .venv\Scripts\python.exe (py -3 -m venv .venv || python -m venv .venv || (echo [ERROR] Python 3.11 or newer is required. & pause & exit /b 1))
.venv\Scripts\python -m pip install --upgrade pip || (pause & exit /b 1)
.venv\Scripts\python -m pip install -r requirements.txt || (pause & exit /b 1)
.venv\Scripts\python -m geo.render device || (pause & exit /b 1)
echo Ready. Run render.bat
pause
