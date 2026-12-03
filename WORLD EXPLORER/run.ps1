# MAYA AI World Explorer — one-shot launcher
# Starts the FastAPI backend and the Vite dev server.

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Backend = Join-Path $Root "backend"
$Frontend = Join-Path $Root "frontend"

# Backend venv (create once).
$Venv = Join-Path $Backend ".venv"
if (-not (Test-Path (Join-Path $Venv "Scripts\python.exe"))) {
    Write-Host "Creating backend virtualenv..." -ForegroundColor Cyan
    python -m venv $Venv
    & (Join-Path $Venv "Scripts\pip.exe") install -r (Join-Path $Backend "requirements.txt")
}

if (-not (Test-Path (Join-Path $Backend ".env"))) {
    Write-Host "No backend .env found - copying .env.example (offline globe mode)." -ForegroundColor Yellow
    Copy-Item (Join-Path $Backend ".env.example") (Join-Path $Backend ".env")
}

# Frontend deps (install once).
if (-not (Test-Path (Join-Path $Frontend "node_modules"))) {
    Write-Host "Installing frontend dependencies..." -ForegroundColor Cyan
    Push-Location $Frontend
    npm install
    Pop-Location
}

Write-Host "Starting backend on http://127.0.0.1:8765 ..." -ForegroundColor Green
Start-Process -FilePath (Join-Path $Venv "Scripts\python.exe") `
    -ArgumentList "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8765" `
    -WorkingDirectory $Backend

Start-Sleep -Seconds 2

Write-Host "Starting frontend on http://127.0.0.1:5173 ..." -ForegroundColor Green
Push-Location $Frontend
npm run dev
Pop-Location
