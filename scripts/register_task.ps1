<#
.SYNOPSIS
  Registers a daily Windows Task Scheduler job that sends the sales report.

.EXAMPLE
  .\scripts\register_task.ps1                 # every day at 09:00
  .\scripts\register_task.ps1 -Time 18:30     # custom time
  .\scripts\register_task.ps1 -Remove         # delete the task
#>
param(
    [string]$Time = "09:00",
    [string]$TaskName = "SalesReportBot-Daily",
    [switch]$Remove
)

$ErrorActionPreference = "Stop"

if ($Remove) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    Write-Host "Removed scheduled task '$TaskName'."
    return
}

$ProjectDir = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $ProjectDir "venv\Scripts\python.exe"
$Main = Join-Path $ProjectDir "main.py"

if (-not (Test-Path $Python)) { throw "venv not found at $Python. Create it first (see README)." }
if (-not (Test-Path (Join-Path $ProjectDir ".env"))) { throw ".env not found. Copy .env.example to .env and fill it in." }

$action = New-ScheduledTaskAction -Execute $Python -Argument "`"$Main`" send" -WorkingDirectory $ProjectDir
$trigger = New-ScheduledTaskTrigger -Daily -At $Time
# StartWhenAvailable: if the PC was off at $Time, run as soon as it is back on.
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 10) `
    -RestartCount 2 -RestartInterval (New-TimeSpan -Minutes 5)

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger `
    -Settings $settings -Description "Sends the daily Google Sheets sales report to Telegram" -Force | Out-Null

Write-Host "Scheduled task '$TaskName' registered: daily at $Time."
Write-Host "Test it now:  Start-ScheduledTask -TaskName $TaskName"
Write-Host "Logs:         $ProjectDir\logs\bot.log"
