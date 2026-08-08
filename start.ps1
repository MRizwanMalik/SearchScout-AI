# BizScout launcher — starts API + UI
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "BizScout starting from $Root" -ForegroundColor Cyan

# Backend venv
$VenvPython = Join-Path $Root "backend\.venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
  Write-Host "Creating Python venv..." -ForegroundColor Yellow
  Push-Location (Join-Path $Root "backend")
  python -m venv .venv
  & ".\.venv\Scripts\pip.exe" install -r requirements.txt
  Pop-Location
}

# Frontend deps
if (-not (Test-Path (Join-Path $Root "frontend\node_modules"))) {
  Write-Host "Installing frontend packages..." -ForegroundColor Yellow
  Push-Location (Join-Path $Root "frontend")
  npm install
  Pop-Location
}

Write-Host "Launching API on :8000 and UI on :5173 ..." -ForegroundColor Green

Start-Process powershell -ArgumentList @(
  "-NoExit",
  "-Command",
  "cd '$Root\backend'; .\.venv\Scripts\Activate.ps1; uvicorn app.main:app --reload --host 127.0.0.1 --port 8000"
)

Start-Sleep -Seconds 2

Start-Process powershell -ArgumentList @(
  "-NoExit",
  "-Command",
  "cd '$Root\frontend'; npm run dev"
)

Start-Sleep -Seconds 3
Start-Process "http://127.0.0.1:5173"

Write-Host "Done. Close the two terminal windows to stop servers." -ForegroundColor Cyan
