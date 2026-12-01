# Registers (or re-registers) the note / Hatena follow-automation jobs in Windows Task Scheduler.
#   blog-note-engage-task   -> scripts/scheduled/run-note-auto-engage.ps1
#   blog-hatena-engage-task -> scripts/scheduled/run-hatena-auto-engage.ps1
# Both runners start a --loop --publish Python process that runs indefinitely, so the tasks
# are triggered at logon with no execution time limit. Mutex contention is handled inside Python.
#
# Keep this file ASCII-only (Windows PowerShell 5.1 reads BOM-less UTF-8 .ps1 as ANSI).
#
# Usage: powershell -NoProfile -ExecutionPolicy Bypass -File scripts/schedule-blog-engage.ps1
# NOTE: Do not run this until a dry run and a logged-in one-cycle --publish run look clean.

$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
$user = "$env:USERDOMAIN\$env:USERNAME"
$noteRunner = Join-Path $repo "scripts\scheduled\run-note-auto-engage.ps1"
$hatenaRunner = Join-Path $repo "scripts\scheduled\run-hatena-auto-engage.ps1"

function Register-EngageJob($taskName, $runner, $description) {
    $argStr = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$runner`""
    $action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $argStr -WorkingDirectory $repo
    $trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
    $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries `
        -DontStopIfGoingOnBatteries -RunOnlyIfNetworkAvailable -MultipleInstances IgnoreNew `
        -ExecutionTimeLimit (New-TimeSpan -Seconds 0)
    $principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
    Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Settings $settings `
        -Principal $principal -Description $description -Force | Out-Null
    Write-Host "registered $taskName"
}

Register-EngageJob "blog-note-engage-task" $noteRunner `
    "note: like (suki) articles and follow their authors found by keyword search"
Register-EngageJob "blog-hatena-engage-task" $hatenaRunner `
    "Hatena Blog: star entries and subscribe (reader) to blogs found by bookmark search"

Get-ScheduledTask -TaskName "blog-note-engage-task", "blog-hatena-engage-task" |
    Select-Object TaskName, State
