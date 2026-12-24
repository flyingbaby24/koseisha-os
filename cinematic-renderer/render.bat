@echo off
rem  render.bat            finished film (EN and JA titles) from the data already fetched
rem  render.bat refresh    read the current ThoughtMap release first, then rebuild everything
rem  render.bat proto      three prototypes and the comparison film
rem  render.bat still 30   one frame at 30 s, for checking direction changes
rem  render.bat thumbs     thumbnail candidates
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONUTF8=1
set PY=.venv\Scripts\python
if not exist %PY%.exe (echo Run setup.bat first. & pause & exit /b 1)
if "%LOOK%"=="" set LOOK=suminagashi
if /i "%1"=="still" (%PY% -m geo.render still --cut film --look %LOOK% --at %2 && start "" build\stills & exit /b)
if /i "%1"=="thumbs" (%PY% -m geo.render thumbs --cut film --look %LOOK% && start "" output\thumbnails & exit /b)
if /i "%1"=="refresh" (
  %PY% -m geo.fetch --refresh || goto fail
  rmdir /s /q build\plates 2>nul
  del /q build\space.npz 2>nul
  for /d %%d in (build\parts-*) do rmdir /s /q "%%d"
)
if not exist data\tm\receipt.json (%PY% -m geo.fetch || goto fail)
if not exist build\space.npz (%PY% -m geo.space || goto fail)
if /i "%1"=="proto" (
  for %%l in (tide suminagashi liquid) do (%PY% -m geo.render video --cut proto --look %%l || goto fail)
  %PY% -m geo.compare || goto fail
  goto done
)
%PY% -m geo.render video --cut film --look %LOOK% --lang en || goto fail
%PY% -m geo.render video --cut film --look %LOOK% --lang ja --share en || goto fail
%PY% -m geo.verify output\film-%LOOK%-en.mp4 --look %LOOK% --lang en || goto fail
%PY% -m geo.verify output\film-%LOOK%-ja.mp4 --look %LOOK% --lang ja --quick || goto fail
%PY% -m geo.report || goto fail
:done
echo Finished. See the output folder.
start "" output
pause
exit /b 0
:fail
echo [ERROR] Stopped. The message above shows the reason.
pause
exit /b 1
