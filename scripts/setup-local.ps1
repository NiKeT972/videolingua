# Laptop mode: local Whisper, IndicTrans2 and XTTS voice cloning on CPU (Windows).
# Run after .\scripts\setup.ps1, from the repository root:  .\scripts\setup-local.ps1
#
# Downloads ~3-4 GB of models on the first check. Needs ~6 GB free disk.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$backend = "$root\backend"
Set-Location $backend

Write-Host "1/4  Installing faster-whisper + XTTS into the main environment..." -ForegroundColor Cyan
.\.venv\Scripts\python.exe -m pip install -e ".[local]"

Write-Host "2/4  Creating a separate environment for IndicTrans2..." -ForegroundColor Cyan
# IndicTrans2's model code needs transformers 4.51, XTTS needs 4.57+, so they live apart.
if (-not (Test-Path .venv-indictrans2)) { python -m venv .venv-indictrans2 }
.\.venv-indictrans2\Scripts\python.exe -m pip install --upgrade pip
.\.venv-indictrans2\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cpu
.\.venv-indictrans2\Scripts\python.exe -m pip install "transformers==4.51.3" "sentencepiece>=0.2" "sacremoses>=0.1.1" "indic-nlp-library-itt>=0.1.1" "regex>=2024.5" "huggingface_hub[cli]"

Write-Host "3/4  Hugging Face login (IndicTrans2 models are gated)" -ForegroundColor Cyan
Write-Host "   a) Open these pages while logged in and click 'Agree and access repository':"
Write-Host "      https://huggingface.co/ai4bharat/indictrans2-en-indic-dist-200M"
Write-Host "      https://huggingface.co/ai4bharat/indictrans2-indic-en-dist-200M"
Write-Host "   b) Create a READ token at https://huggingface.co/settings/tokens"
Read-Host "   Press Enter when both are done"
.\.venv-indictrans2\Scripts\hf.exe auth login

Write-Host "4/4  Writing local-mode settings to backend\.env" -ForegroundColor Cyan
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
$env_lines = Get-Content .env | Where-Object { $_ -notmatch '^(STT_ENGINE|TRANSLATE_ENGINE|XTTS_ENABLED|INDICTRANS2_PYTHON|WHISPER_MODEL|COQUI_TOS_AGREED)=' }
$env_lines += "STT_ENGINE=local"
$env_lines += "WHISPER_MODEL=small"
$env_lines += "TRANSLATE_ENGINE=local"
$env_lines += "XTTS_ENABLED=true"
$env_lines += "INDICTRANS2_PYTHON=$backend\.venv-indictrans2\Scripts\python.exe"
$env_lines | Set-Content .env

Write-Host ""
Write-Host "XTTS v2 is licensed for NON-COMMERCIAL use only (Coqui Public Model License):" -ForegroundColor Yellow
Write-Host "   https://coqui.ai/cpml"
$agree = Read-Host "   Have you read it and do you accept it? (y/n)"
if ($agree -eq "y") {
    Add-Content .env "COQUI_TOS_AGREED=true"
} else {
    Write-Host "   Skipped. Voice cloning stays off until you add COQUI_TOS_AGREED=true to backend\.env."
}

Write-Host ""
Write-Host "Downloading models and testing each engine (first run takes a while)..." -ForegroundColor Cyan
.\.venv\Scripts\python.exe -m videolingua.local_check --target kn
Set-Location $root
