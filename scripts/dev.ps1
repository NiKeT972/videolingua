# Starts the backend and frontend in two new PowerShell windows (Windows).
# Run from the repository root:  .\scripts\dev.ps1

$root = Split-Path -Parent $PSScriptRoot

Start-Process powershell -ArgumentList "-NoExit", "-Command", @"
cd '$root\backend'
.\.venv\Scripts\Activate.ps1
uvicorn videolingua.main:app --reload --port 8000
"@

Start-Process powershell -ArgumentList "-NoExit", "-Command", @"
cd '$root\frontend'
npm run dev
"@

Start-Sleep -Seconds 6
Start-Process "http://localhost:3000"
