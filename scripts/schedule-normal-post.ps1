# Registers blog-x-normal-post-task: keeps ONE long-lived process alive that
# posts casual tweets (NOT blog promotion) at random intervals.
#
# scripts/x-normal-post.py --loop picks a fresh daily target between 15 and 30
# posts, then spaces them across 07:00-23:59 using random waits based on the
# remaining time and remaining posts. Each cycle acquires the shared X job
# mutex, so it never touches data/x_user_data at the same time as the other X
# jobs. Text generation uses the free opencode model chain and every post still
# goes through x_content_guard + duplicate checks.
#
# The task starts at logon and once a day at 06:55 as a safety net;
# MultipleInstances=IgnoreNew prevents a second loop. ExecutionTimeLimit is
# unlimited because the process is meant to stay alive all day.
#
# Keep this file ASCII-only: Windows PowerShell 5.1 reads BOM-less UTF-8 .ps1
# files as ANSI and breaks on Japanese string literals.
#
# Usage: powershell -NoProfile -ExecutionPolicy Bypass -File scripts/schedule-normal-post.ps1
#        Dry run: powershell -NoProfile -ExecutionPolicy Bypass -File scripts/scheduled/run-normal-post.ps1 -DryRun
#        Stop: Stop-ScheduledTask -TaskName blog-x-normal-post-task
#        Disable: Disable-ScheduledTask -TaskName blog-x-normal-post-task

$taskName = "blog-x-normal-post-task"
$repo = "C:\Users\norio\my-github-blog"
$runner = Join-Path $repo "scripts\scheduled\run-normal-post.ps1"
$logDir = Join-Path $repo "scripts\scheduled\logs"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null

$triggerDaily = New-ScheduledTaskTrigger -Daily -At "06:55"
$triggerLogon = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"

$action = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$runner`"" `
    -WorkingDirectory $repo

# PT0S == unlimited: the loop is meant to stay alive all day.
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -RunOnlyIfNetworkAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero)
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited

Register-ScheduledTask -TaskName $taskName -Trigger $triggerDaily, $triggerLogon -Action $action -Settings $settings `
    -Principal $principal `
    -Description "X: casual tweets (not blog promo), random intervals, 15-30 posts/day, 07:00-23:59" `
    -Force | Out-Null

Write-Host "registered $taskName (daily 06:55 + at logon, random 15-30 posts/day, log: $logDir\x-normal-post.log)"
Get-ScheduledTask -TaskName $taskName | Get-ScheduledTaskInfo | Select-Object TaskName, NextRunTime, LastTaskResult
