@echo off
cd /d "%~dp0"
set PY=
where py >nul 2>nul && set PY=py -3
if not defined PY set PY=python
%PY% -m pip install -q -r requirements.txt
%PY% lector_pdf.py %*
if errorlevel 1 pause
