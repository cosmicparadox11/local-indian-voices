# Installs the voice engine and its two models:  powershell -ExecutionPolicy Bypass -File setup.ps1
# The same as option 3 in "Install or Update.bat". Needs Python 3.11, ffmpeg and about 15 GB of free disk space.
Set-Location $PSScriptRoot
if (Get-Command py -ErrorAction SilentlyContinue) { py -3.11 update.py base }
elseif (Get-Command python -ErrorAction SilentlyContinue) { python update.py base }
else { throw "Install Python 3.11 first:  winget install Python.Python.3.11" }
exit $LASTEXITCODE
