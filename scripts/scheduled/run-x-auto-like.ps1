# Launches scripts/x-auto-like.py in --loop --publish mode and lets it run indefinitely,
# appending its output to its own log file. Unlike run-claude-task.ps1, this script does not
# acquire the kingsworksub-blog-x-jobs mutex itself -- x-auto-like.py takes/releases that mutex
# per like-cycle internally (ctypes WaitForSingleObject), so it never blocks here before starting
# and a brief wait inside a single cycle is enough to avoid colliding with blog-x-reply-task /
# blog-x-follow-task / blog-automation-task over the shared data/x_user_data Chromium profile.
#
# Uses --log-file (python opens it directly as UTF-8) rather than PowerShell's *>> redirect --
# *>> decodes the native process's output through the console codepage first, which mangled the
# Japanese text in the log (2026-11-06 found while verifying this task before enabling it).

$repo = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location $repo
$logDir = Join-Path $PSScriptRoot "logs"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$log = Join-Path $logDir "x-auto-like.log"
& python scripts/x-auto-like.py --loop --publish --log-file $log
