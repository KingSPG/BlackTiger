# BLACK TIGER v4.0.0 - PowerShell Interactive Security Shell
$Host.UI.RawUI.WindowTitle = "BLACK TIGER v4.0.0 Shell"
Write-Host "BLACK TIGER v4.0.0 - Think Like an Attacker. Defend Like an Expert." -ForegroundColor Red
$Root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
if (Test-Path (Join-Path $Root "release-artifacts\portable\blacktiger_shell.py")) {
    python (Join-Path $Root "release-artifacts\portable\blacktiger_shell.py")
} elseif (Test-Path (Join-Path $Root "blacktiger_shell.py")) {
    python (Join-Path $Root "blacktiger_shell.py")
} else {
    python -m backend.btcl
}
