# Maya AI task runner - one entry point for common dev commands.
#
# Usage:
#   .\scripts\dev.ps1 test          # core JARVIS tests
#   .\scripts\dev.ps1 test-windows  # Windows app tests
#   .\scripts\dev.ps1 test-android  # Android unit tests
#   .\scripts\dev.ps1 lint          # ruff on core + intelligence
#   .\scripts\dev.ps1 fmt           # ruff format core
#   .\scripts\dev.ps1 doctor        # maya doctor
#   .\scripts\dev.ps1 build-app     # PyInstaller Windows app
#   .\scripts\dev.ps1 build-apk     # Android debug APK

param(
    [Parameter(Position = 0)]
    [string]$Task = "help"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$jarvis = Join-Path $root "JARVIS"
$corePy = Join-Path $jarvis ".venv\Scripts\python.exe"
$winRoot = Join-Path $root "WINDOWS APPLICATION\windows"
$winPy = Join-Path $winRoot ".venv\Scripts\python.exe"
$ruff = Join-Path $winRoot ".venv\Scripts\ruff.exe"
$mobile = Join-Path $root "MOBILE APPLICATION"

function Show-Help {
    Write-Host "Maya AI dev tasks:"
    Write-Host "  test          core JARVIS tests"
    Write-Host "  test-windows  Windows app tests"
    Write-Host "  test-android  Android unit tests"
    Write-Host "  lint          ruff check (core + intelligence)"
    Write-Host "  fmt           ruff format (core)"
    Write-Host "  doctor        maya doctor"
    Write-Host "  build-app     PyInstaller Windows app"
    Write-Host "  build-apk     Android debug APK"
}

switch ($Task) {
    "test" {
        Push-Location $jarvis
        try { & $corePy -m pytest custom/tests -q } finally { Pop-Location }
    }
    "test-windows" {
        Push-Location $winRoot
        try { & $winPy -m pytest -q } finally { Pop-Location }
    }
    "test-android" {
        Push-Location $mobile
        try { & .\gradlew.bat testDebugUnitTest } finally { Pop-Location }
    }
    "lint" {
        & $ruff check (Join-Path $jarvis "custom") (Join-Path $root "MAYA INTELLIGENCE")
    }
    "fmt" {
        & $ruff format (Join-Path $jarvis "custom")
    }
    "doctor" {
        Push-Location $jarvis
        try { & $corePy -m custom.cli doctor } finally { Pop-Location }
    }
    "build-app" {
        Push-Location $winRoot
        try { & $winPy -m PyInstaller mayaai.spec } finally { Pop-Location }
    }
    "build-apk" {
        Push-Location $mobile
        try { & .\gradlew.bat assembleDebug } finally { Pop-Location }
    }
    default {
        Show-Help
    }
}
