@echo off
REM Abre el emulador de PiCore en Windows (doble clic). Necesita Python 3.9 o mas reciente instalado (https://www.python.org/downloads/, marcando "Add python.exe to PATH").
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"
echo Arrancando el emulador de PiCore... (se abre el navegador; para salir, cierra esta ventana)
where py >nul 2>nul
if %errorlevel%==0 (
  py tools\emulate.py --open %*
) else (
  python tools\emulate.py --open %*
)
if errorlevel 1 (
  echo.
  echo No se pudo arrancar. Comprueba que Python 3.9 o mas reciente esta instalado: abre otra ventana y escribe  py --version
)
pause
