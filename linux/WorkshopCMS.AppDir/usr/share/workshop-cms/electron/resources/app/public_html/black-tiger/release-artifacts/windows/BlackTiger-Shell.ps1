# BLACK TIGER v4.0.0 - PowerShell Desktop & CLI Shell Launcher
$Host.UI.RawUI.WindowTitle = "BLACK TIGER v4.0.0"
Write-Host "BLACK TIGER v4.0.0 - Think Like an Attacker. Defend Like an Expert." -ForegroundColor Red
$WinDir = $PSScriptRoot
$Root = Split-Path -Parent (Split-Path -Parent $WinDir)
$BundledPy = Join-Path $Root "python\python.exe"
$LauncherPy = Join-Path $Root "backend\desktop_launcher.py"
if ((Test-Path $BundledPy) -and (Test-Path $LauncherPy)) {
    & $BundledPy $LauncherPy
} elseif (Test-Path (Join-Path $WinDir "BLACK-TIGER.exe")) {
    Start-Process -FilePath (Join-Path $WinDir "BLACK-TIGER.exe")
} elseif (Test-Path (Join-Path $Root "release-artifacts\portable\blacktiger_shell.py")) {
    python (Join-Path $Root "release-artifacts\portable\blacktiger_shell.py")
} else {
    python -m backend.btcl
}
