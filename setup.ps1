# Run once, inside this folder:  powershell -ExecutionPolicy Bypass -File setup.ps1
# Needs Python 3.11, ffmpeg on the PATH and about 15 GB of free disk space. Downloads two models of about 4.5 GB each.
$ErrorActionPreference = "Stop"; Set-Location $PSScriptRoot
function Test-Step($what) { if ($LASTEXITCODE -ne 0) { throw "$what failed" } }
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) { throw "Install ffmpeg first, for example: winget install Gyan.FFmpeg" }
if (-not (Test-Path qwen)) { py -3.11 -m venv qwen; Test-Step "Making the Python environment" }
$py = ".\qwen\Scripts\python.exe"
& $py -m pip install --upgrade pip; Test-Step "Updating pip"
& $py -m pip install torch==2.11.0 torchaudio==2.11.0 --index-url https://download.pytorch.org/whl/cu128; Test-Step "Installing PyTorch"
& $py -m pip install -r requirements.txt; Test-Step "Installing the packages"
& $py -c "from huggingface_hub import snapshot_download as d; d('Qwen/Qwen3-TTS-12Hz-1.7B-Base', local_dir='models/qwen-base'); d('Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign', local_dir='models/qwen-design')"; Test-Step "Downloading the models"
& $py -c "import torch; print('Graphics card ready:', torch.cuda.is_available())"
Write-Host "Done. Try:  python say.py examples/example-script.txt"
