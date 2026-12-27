@echo off
cd /d "%~dp0"
py -3 libreged_launcher.py --recovery %*
if errorlevel 1 pause
