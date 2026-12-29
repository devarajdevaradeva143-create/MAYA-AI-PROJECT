#requires -Version 5.1
<#
.SYNOPSIS
  Build the Maya AI native cores into native\bin.

.DESCRIPTION
  Builds the Rust security sidecar (maya_core.exe) and the C++ audio DSP DLL
  (maya_native.dll). The Python bridge finds them in native\bin during
  development and PyInstaller bundles them into _internal\native.

  Toolchain: Rust (stable-x86_64-pc-windows-gnu) + MinGW-w64 g++. On this
  laptop w64devkit lives at C:\Users\devar\w64devkit\w64devkit and the windres
  wrapper at C:\Users\devar\windres_wrap; override with W64DEVKIT_HOME or PATH.

.PARAMETER SkipTests
  Skip `cargo test --release` (faster rebuilds).

.PARAMETER Clean
  Remove the Rust target folder before building.
#>
[CmdletBinding()]
param(
    [switch]$SkipTests,
    [switch]$Clean
)

$ErrorActionPreference = "Stop"
$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
$BinDir = Join-Path $Here "bin"
$RustManifest = Join-Path $Here "rust\maya_core\Cargo.toml"
$CppSource = Join-Path $Here "cpp\maya_native\maya_native.cpp"
$CppOutput = Join-Path $BinDir "maya_native.dll"

$ToolDirs = @(
    (Join-Path $env:USERPROFILE ".cargo\bin"),
    "C:\Users\devar\windres_wrap"
)
if ($env:W64DEVKIT_HOME) {
    $ToolDirs += (Join-Path $env:W64DEVKIT_HOME "bin")
} else {
    $ToolDirs += "C:\Users\devar\w64devkit\w64devkit\bin"
}
foreach ($dir in $ToolDirs) {
    if ((Test-Path $dir) -and ($env:PATH -notlike "*$dir*")) {
        $env:PATH = "$dir;$env:PATH"
    }
}

foreach ($tool in @("cargo", "g++")) {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) {
        throw "Required tool '$tool' was not found. Install Rust (GNU toolchain) and MinGW-w64 g++ first."
    }
}

New-Item -ItemType Directory -Force -Path $BinDir | Out-Null

if ($Clean) {
    $target = Join-Path $Here "rust\maya_core\target"
    if (Test-Path $target) {
        Remove-Item -Recurse -Force $target
    }
}

Write-Host "[1/3] Rust security core (maya_core.exe)" -ForegroundColor Cyan
if (-not $SkipTests) {
    & cargo test --release --manifest-path $RustManifest
    if ($LASTEXITCODE -ne 0) {
        throw "Rust tests failed"
    }
}
& cargo build --release --manifest-path $RustManifest
if ($LASTEXITCODE -ne 0) {
    throw "Rust build failed"
}
$RustExe = Join-Path $Here "rust\maya_core\target\release\maya_core.exe"
Copy-Item -Force $RustExe (Join-Path $BinDir "maya_core.exe")

Write-Host "[2/3] C++ audio core (maya_native.dll)" -ForegroundColor Cyan
& g++ -O3 -std=c++17 -shared -ffp-contract=off -Wall -Wextra `
    -static-libgcc -static-libstdc++ -o $CppOutput $CppSource
if ($LASTEXITCODE -ne 0) {
    throw "C++ build failed"
}

Write-Host "[3/3] Verifying outputs" -ForegroundColor Cyan
$rustVer = & (Join-Path $BinDir "maya_core.exe") --version
if ($LASTEXITCODE -ne 0) {
    throw "maya_core.exe --version failed"
}
$PythonExe = Join-Path (Split-Path -Parent $Here) ".venv\Scripts\python.exe"
if (Test-Path $PythonExe) {
    $probe = @"
import ctypes, pathlib
lib = ctypes.CDLL(str(pathlib.Path(r'$BinDir') / 'maya_native.dll'))
lib.maya_native_version.restype = ctypes.c_char_p
print('maya_native', lib.maya_native_version().decode('utf-8'))
"@
    & $PythonExe -c $probe
    if ($LASTEXITCODE -ne 0) {
        throw "maya_native.dll failed to load"
    }
}

Write-Host "Built native cores:" -ForegroundColor Green
Get-ChildItem $BinDir | Select-Object Name, Length, LastWriteTime | Format-Table -AutoSize
Write-Host "Rust: $rustVer"
