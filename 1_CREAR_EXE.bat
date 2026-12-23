@echo off
chcp 65001 >nul
title Crear Lector PDF La Goma.exe
cd /d "%~dp0"
set PY=
rem Prefiere versiones de Python con soporte completo de las librerias
for %%V in (3.13 3.12 3.14 3.11) do if not defined PY ( py -%%V -c "import sys" >nul 2>nul && set "PY=py -%%V" )
if not defined PY ( where py >nul 2>nul && set "PY=py -3" )
if not defined PY ( where python >nul 2>nul && set "PY=python" )
if not defined PY (
    echo No se encontro Python. Instalalo desde https://www.python.org/downloads/
    echo IMPORTANTE: marca "Add python.exe to PATH".
    start https://www.python.org/downloads/
    if not defined NOPAUSE pause
    exit /b 1
)
echo Usando: %PY%
%PY% --version
echo ================================================
echo   Creando "Lector PDF La Goma.exe"  (tarda 2-4 minutos; la primera vez baja pywebview)
echo ================================================
%PY% -m pip install --upgrade pip
%PY% -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto error
%PY% -m PyInstaller --noconfirm --clean "LectorPDF.spec"
if not exist "dist\Lector PDF La Goma.exe" goto error
copy /y "dist\Lector PDF La Goma.exe" "Lector PDF La Goma.exe" >nul
rmdir /s /q build >nul 2>nul
rmdir /s /q dist >nul 2>nul
del /q "Lector PDF La Goma.spec" >nul 2>nul
echo.
echo LISTO: "Lector PDF La Goma.exe" esta en esta misma carpeta.
echo Abrelo con doble clic: se instala (o actualiza la 9.x) en este equipo.
echo Abrelo con doble clic. En la tarjeta "Version de prueba" puedes instalarla.
echo Tambien puedes copiarlo a otra PC con Windows 10/11; no necesita Python.
if not defined NOPAUSE explorer /select,"%~dp0Lector PDF La Goma.exe"
if not defined NOPAUSE pause
exit /b 0
:error
echo.
echo No se pudo crear el .exe. Revisa los mensajes de arriba (o tu conexion a internet).
if not defined NOPAUSE pause
exit /b 1
