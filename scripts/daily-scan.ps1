# Runs one scan and appends its output to data/logs/daily-scan.log.
# Started by Windows Task Scheduler; see register-daily-scan.ps1.

$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root 'backend\.venv\Scripts\python.exe'
$logDir = Join-Path $root 'data\logs'
$log = Join-Path $logDir 'daily-scan.log'

New-Item -ItemType Directory -Force -Path $logDir | Out-Null
"--- $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" | Out-File -Append -Encoding utf8 $log
& $python -m stillopen scan 2>&1 | ForEach-Object { "$_" } | Out-File -Append -Encoding utf8 $log
exit $LASTEXITCODE
