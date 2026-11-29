# Re-registers the two X jobs that used to run through run-claude-task.ps1:
#   blog-x-reply-task   -> scripts/scheduled/run-x-reply.ps1      (00:15, every 45 min)
#   blog-x-follow-task  -> scripts/scheduled/run-x-follow-dm.ps1  (00:35, every 45 min)
# Text generation is done inside those runners by x_llm.py (opencode / free models, no Claude Code).
# The old prompt files under scripts/scheduled/prompts are kept only as reference / style rules.
#
# Keep this file ASCII-only (Windows PowerShell 5.1 reads BOM-less UTF-8 .ps1 as ANSI).
#
# Usage: powershell -NoProfile -ExecutionPolicy Bypass -File scripts/schedule-x-tasks.ps1

$ErrorActionPreference = "Stop"
$repo = "C:\Users\norio\my-github-blog"
$user = "$env:USERDOMAIN\$env:USERNAME"
$replyRunner = Join-Path $repo "scripts\scheduled\run-x-reply.ps1"
$followRunner = Join-Path $repo "scripts\scheduled\run-x-follow-dm.ps1"

function Register-XJob($taskName, $runner, $trigger, $description) {
    $argStr = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$runner`" -LockWaitMin 15"
    $action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $argStr -WorkingDirectory $repo
    $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries `
        -DontStopIfGoingOnBatteries -RunOnlyIfNetworkAvailable -MultipleInstances IgnoreNew `
        -ExecutionTimeLimit (New-TimeSpan -Minutes 30)
    $principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
    Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Settings $settings `
        -Principal $principal -Description $description -Force | Out-Null
    Write-Host "registered $taskName"
}

# Plain 10-year repetition duration: [TimeSpan]::MaxValue is rejected by Register-ScheduledTask.
$duration = New-TimeSpan -Days 3650
$interval = New-TimeSpan -Minutes 45

$replyTrigger = New-ScheduledTaskTrigger -Once -At "00:15" `
    -RepetitionInterval $interval -RepetitionDuration $duration
Register-XJob "blog-x-reply-task" $replyRunner $replyTrigger `
    "X: reply to new replies on our own posts (Gemini via opencode, every 45 min from 00:15)"

$followTrigger = New-ScheduledTaskTrigger -Once -At "00:35" `
    -RepetitionInterval $interval -RepetitionDuration $duration
Register-XJob "blog-x-follow-task" $followRunner $followTrigger `
    "X: follow back new followers and send a short thank-you DM (Gemini via opencode, every 45 min from 00:35)"

Get-ScheduledTask -TaskName "blog-x-reply-task", "blog-x-follow-task" | Get-ScheduledTaskInfo |
    Select-Object TaskName, NextRunTime, LastTaskResult
