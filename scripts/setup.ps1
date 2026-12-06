# One-time setup on Windows. Run from the repository root:  .\scripts\setup.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) {
    Write-Host "FFmpeg not found. Installing with winget..." -ForegroundColor Yellow
    winget install --id Gyan.FFmpeg -e --accept-source-agreements --accept-package-agreements
    Write-Host "Close and reopen PowerShell after this script so ffmpeg is on PATH." -ForegroundColor Yellow
}

Write-Host "Setting up backend..." -ForegroundColor Cyan
Set-Location "$root\backend"
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev,lipsync]"
if (-not (Test-Path .env)) { Copy-Item .env.example .env; Write-Host "Created backend\.env: add your GROQ_API_KEY." -ForegroundColor Yellow }

Write-Host "Setting up frontend..." -ForegroundColor Cyan
Set-Location "$root\frontend"
npm install
if (-not (Test-Path .env.local)) { Copy-Item .env.example .env.local }

Set-Location $root
Write-Host "Done. Add your keys to backend\.env, then run .\scripts\dev.ps1" -ForegroundColor Green
