# Registers blog-x-amazon-series-task: posts fixed Amazon affiliate series items
# from data/x-amazon-series-posts.json at random intervals (about 10/day by default).
#
# Each post includes a #PR disclosure tag and an Amazon.co.jp affiliate link
# (tag=x-img-22). The Python loop acquires the shared X job mutex per cycle.
#
# Keep this file ASCII-only.
#
# Usage: powershell -NoProfile -ExecutionPolicy Bypass -File scripts/schedule-x-amazon-series.ps1
#        Dry run: powershell -NoProfile -ExecutionPolicy Bypass -File scripts/scheduled/run-x-amazon-series.ps1 -DryRun
#        Stop: Stop-ScheduledTask -TaskName blog-x-amazon-series-task
#        Disable: Disable-ScheduledTask -TaskName blog-x-amazon-series-task

$taskName = "blog-x-amazon-series-task"
$repo = "C:\Users\norio\my-github-blog"
$runner = Join-Path $repo "scripts\scheduled\run-x-amazon-series.ps1"
$logDir = Join-Path $repo "scripts\scheduled\logs"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null

$triggerDaily = New-ScheduledTaskTrigger -Daily -At "07:05"
$triggerLogon = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"

$action = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$runner`"" `
    -WorkingDirectory $repo

$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -RunOnlyIfNetworkAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero)
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited

Register-ScheduledTask -TaskName $taskName -Trigger $triggerDaily, $triggerLogon -Action $action -Settings $settings `
    -Principal $principal `
    -Description "X: fixed Amazon affiliate series posts, ~10/day, 07:00-23:59, #PR" `
    -Force | Out-Null

Write-Host "registered $taskName (daily 07:05 + at logon, ~10 posts/day, log: $logDir\x-amazon-series.log)"
Get-ScheduledTask -TaskName $taskName | Get-ScheduledTaskInfo | Select-Object TaskName, NextRunTime, LastTaskResult
