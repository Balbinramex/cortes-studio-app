@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
set "modo="
if /i "%~1"=="--teste" set "modo=--teste"
if exist "runtime\python.exe" (
  set "PATH=%~dp0runtime;%PATH%"
  set "PYTHONNOUSERSITE=1"
  "runtime\python.exe" -B -X utf8 iniciar_windows.py %modo%
  if errorlevel 1 exit /b 1
  exit /b 0
)
py -3.12 -X utf8 iniciar_windows.py %modo%
if not errorlevel 1 exit /b 0
if /i "%~1"=="--teste" exit /b 1
echo Confira o Python 3.12 e a secao Windows do README.
pause
exit /b 1
