@echo off
if exist "%~dp0runtime\python.exe" (
  call "%~dp0Cortes-Studio.cmd" %*
  exit /b
)
setlocal
cd /d "%~dp0"
set "mudou="
py -3.12 -c "import tkinter" >nul 2>&1 || call :instalar Python.Python.3.12
where ffmpeg >nul 2>&1 || call :instalar Gyan.FFmpeg
where deno >nul 2>&1 || call :instalar DenoLand.Deno
if defined mudou (
 echo Feche esta janela e abra Cortes Studio novamente pelo menu Iniciar.
 pause
 exit /b 0
)
call Cortes-Studio.cmd
exit /b %errorlevel%
:instalar
echo Componente ausente: %1
choice /m "Instalar pelo WinGet agora" /c SN
if errorlevel 2 exit /b 0
winget install -e --id %1
if errorlevel 1 (
 echo Instalacao incompleta. Confira as instrucoes no README.
 pause
) else (
 set "mudou=1"
)
exit /b 0
