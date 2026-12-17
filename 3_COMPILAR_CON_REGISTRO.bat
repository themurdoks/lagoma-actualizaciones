@echo off
rem Compila el .exe guardando todo lo que pasa en registro_compilacion.txt
cd /d "%~dp0"
set NOPAUSE=1
echo INICIO %date% %time% > "registro_compilacion.txt"
call "1_CREAR_EXE.bat" >> "registro_compilacion.txt" 2>&1
echo FIN codigo=%errorlevel% %date% %time% >> "registro_compilacion.txt"
