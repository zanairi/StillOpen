# Schedules the daily scan for the current Windows user. No admin rights needed.
# Remove it with: Unregister-ScheduledTask -TaskName 'StillOpen daily scan'

param([string]$At = '12:00')

$script = Join-Path $PSScriptRoot 'daily-scan.ps1'
$action = New-ScheduledTaskAction -Execute 'powershell.exe' `
    -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$script`""
$trigger = New-ScheduledTaskTrigger -Daily -At $At
# StartWhenAvailable runs a missed scan as soon as the computer is on again.
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 30)

Register-ScheduledTask -TaskName 'StillOpen daily scan' -Action $action `
    -Trigger $trigger -Settings $settings -Force
