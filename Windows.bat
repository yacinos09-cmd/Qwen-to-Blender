@echo off
cd /d "%~dp0"
where py >nul 2>&1
if errorlevel 1 (
 python atelier.py
) else (
 py -3 atelier.py
)
if errorlevel 1 (
 echo Installez Python 3.11 ou plus recent depuis https://www.python.org/downloads/
 pause
)
