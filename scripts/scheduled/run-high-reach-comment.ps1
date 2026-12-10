# Launches scripts/x-high-reach-comment.py in --loop --publish mode and lets it run
# indefinitely, appending its output to its own log file. Same shape as
# run-following-reply.ps1 / run-x-auto-like.ps1.
#
# The Python script picks a new random wait after every cycle (35-65 min in the
# daytime, 100-170 min at night), so the comments do not fall on a fixed grid.
# One process per day is enough; Task Scheduler starts it at logon and once a
# day as a safety net (see scripts/schedule-high-reach-comment.ps1).
#
# -DryRun starts the same loop without --publish (no posting, no state writes),
# useful for checking the log before enabling live posting.
#
# The Python script acquires "Local\kingsworksub-blog-x-jobs" per cycle and
# skips the cycle when another X job is using the shared data/x_user_data
# Chromium profile, so no wrapper mutex is needed here.
#
# --log-file is used instead of PowerShell *>> redirection: *>> decodes native
# process output through the console codepage first, which mangles Japanese text.

param([switch]$DryRun)

$repo = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location $repo
$logDir = Join-Path $PSScriptRoot "logs"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$log = Join-Path $logDir "x-high-reach-comment.log"

$pyArgs = @("--loop", "--log-file", $log)
if (-not $DryRun) { $pyArgs += "--publish" }
& python scripts/x-high-reach-comment.py @pyArgs
