@echo off
rem Double-click to install Voice Studio, update it, or add features
cd /d "%~dp0"
set "P=py -3.11"
%P% -V >nul 2>nul || set "P=python"
%P% -V >nul 2>nul || (echo Install Python 3.11 first. Open PowerShell and run:  winget install Python.Python.3.11 & pause & exit /b)
%P% update.py --ask
echo.
pause
