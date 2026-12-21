@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
set "PATH=%CD%\.venv\Scripts;%PATH%"
if not exist ".venv\Scripts\python.exe" (
  echo Preparando o Python 3.12. Confira o README se esta etapa falhar.
  py -3.12 -m venv .venv || goto erro
)
if not exist ".venv\preparado-080" (
  ".venv\Scripts\python.exe" -m pip install -r requirements-windows.txt || goto erro
  ".venv\Scripts\python.exe" -c "import tkinter, cv2, faster_whisper, PIL, yt_dlp" || goto erro
  echo 0.8.0 > ".venv\preparado-080"
)
set "modo="
if /i "%~1"=="--teste" set "modo=--teste"
".venv\Scripts\python.exe" -X utf8 "work\CortesLive\windows.py" %modo%
if errorlevel 1 goto erro
exit /b 0
:erro
if /i "%~1"=="--teste" exit /b 1
echo Veja a mensagem acima e consulte a secao Windows do README.
pause
exit /b 1
