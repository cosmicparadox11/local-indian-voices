@echo off
rem Double-click to open Voice Studio
title Voice Studio
cd /d "%~dp0"
if not exist qwen\Scripts\python.exe (echo Double-click "Install or Update.bat" first. & pause & exit /b)
:go
qwen\Scripts\python.exe studio\studio.py %*
if %errorlevel%==75 goto go
pause
