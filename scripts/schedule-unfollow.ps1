# Registers blog-x-unfollow-task (daily 00:00 local time) in Task Scheduler. No admin rights needed:
# Interactive/Limited principal like the other blog-x-* tasks. The shared data/x_user_data profile
# is serialized by x-unfollow-non-mutual.py itself via the kingsworksub-blog-x-jobs mutex.
# Kept ASCII-only: Windows PowerShell 5.1 reads BOM-less UTF-8 .ps1 files as ANSI and breaks on
# Japanese string literals (2026-11-07).

$taskName = "blog-x-unfollow-task"
$repo = "C:\Users\norio\my-github-blog"
$pythonPath = (Get-Command python).Source
$log = Join-Path $repo "scripts\scheduled\logs\x-unfollow.log"
New-Item -ItemType Directory -Force -Path (Split-Path $log) | Out-Null

$trigger = New-ScheduledTaskTrigger -Daily -At "00:00"
$action = New-ScheduledTaskAction -Execute $pythonPath `
    -Argument "scripts\x-unfollow-non-mutual.py --log-file `"$log`"" `
    -WorkingDirectory $repo
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -RunOnlyIfNetworkAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 3)
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited

Register-ScheduledTask -TaskName $taskName -Trigger $trigger -Action $action -Settings $settings `
    -Principal $principal -Description "X: unfollow 50-100 non-mutual accounts daily at 00:00" -Force | Out-Null

Write-Host "registered $taskName (daily 00:00, log: $log)"
Get-ScheduledTask -TaskName $taskName | Get-ScheduledTaskInfo | Select-Object TaskName, NextRunTime
