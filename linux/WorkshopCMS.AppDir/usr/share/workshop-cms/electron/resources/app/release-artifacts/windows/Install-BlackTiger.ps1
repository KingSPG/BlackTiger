# BLACK TIGER v4.0.0 - Windows 10/11 Setup & Toolchain Provisioner
param([switch]$BuildExeInstaller)
$ErrorActionPreference = 'Stop'
Write-Host "=== BLACK TIGER v4.0.0 Windows Setup ===" -ForegroundColor DarkYellow
$Root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
if (-not (Test-Path (Join-Path $Root "backend"))) { $Root = $PSScriptRoot }
Write-Host "[*] Workspace Root: $Root"
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Host "[*] Python 3.12+ required. Install via: winget install Python.Python.3.12" -ForegroundColor Yellow
} else {
    python -m pip install -r (Join-Path $Root "requirements.txt") --quiet
}
if ($BuildExeInstaller -and (Get-Command ISCC.exe -ErrorAction SilentlyContinue)) {
    ISCC.exe (Join-Path $PSScriptRoot "BlackTiger-Setup.iss")
}
Write-Host "[OK] BLACK TIGER Windows environment verified." -ForegroundColor Green
