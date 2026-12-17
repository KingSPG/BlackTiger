# BLACK TIGER v4.0.0 - Windows 10/11 Setup & Desktop Shortcut Installer
param([switch]$NoLaunch)
$ErrorActionPreference = 'Stop'
Write-Host "=== BLACK TIGER v4.0.0 Windows Setup ===" -ForegroundColor DarkYellow
$WinDir = $PSScriptRoot
$SetupExe = Join-Path $WinDir "BLACK-TIGER-Setup-4.0.0-x64.exe"
$LauncherExe = Join-Path $WinDir "BLACK-TIGER.exe"
$Root = Split-Path -Parent (Split-Path -Parent $WinDir)
if (-not (Test-Path (Join-Path $Root "backend"))) { $Root = $WinDir }

if (Test-Path $SetupExe) {
    Write-Host "[*] Launching self-contained NSIS setup installer..." -ForegroundColor Cyan
    Start-Process -FilePath $SetupExe
    exit 0
}

if (Test-Path $LauncherExe) {
    $DesktopPath = [Environment]::GetFolderPath("Desktop")
    $ShortcutPath = Join-Path $DesktopPath "BLACK TIGER.lnk"
    $WScriptShell = New-Object -ComObject WScript.Shell
    $Shortcut = $WScriptShell.CreateShortcut($ShortcutPath)
    $Shortcut.TargetPath = $LauncherExe
    $Shortcut.WorkingDirectory = $Root
    $Shortcut.Description = "BLACK TIGER Cybersecurity Platform"
    $IcoPath = Join-Path $WinDir "blacktiger.ico"
    if (Test-Path $IcoPath) { $Shortcut.IconLocation = $IcoPath }
    $Shortcut.Save()
    Write-Host "[OK] Desktop shortcut created: $ShortcutPath" -ForegroundColor Green
    if (-not $NoLaunch) { Start-Process -FilePath $LauncherExe -WorkingDirectory $Root }
    exit 0
}

if (Get-Command python -ErrorAction SilentlyContinue) {
    python (Join-Path $Root "backend\desktop_launcher.py")
} else {
    Write-Host "[!] Download BLACK-TIGER-Setup-4.0.0-x64.exe (bundles Python 3.12 automatically)." -ForegroundColor Yellow
}
