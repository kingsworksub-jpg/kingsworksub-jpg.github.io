param([switch]$DryRun)

# Keep this file ASCII-only (see job-common.ps1).
#
# Windows Task Scheduler entry point for casual X posts (NOT blog promotion).
# Runs scripts/x-normal-post.py in --loop --publish mode. The Python loop picks
# a daily target of 15-30 posts, waits a random interval between posts, and
# acquires the shared X job mutex per cycle itself (so it must NOT be wrapped in
# Invoke-WithJobLock, which would hold the lock all day and block other X jobs).
#
# -DryRun starts the same loop without --publish (no posting, no state writes).
# Ctrl+C stops the manual run; Disable-ScheduledTask stops the scheduled copy.

$repo = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location $repo
$logDir = Join-Path $PSScriptRoot "logs"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$log = Join-Path $logDir "x-normal-post.log"

$pyArgs = @("--loop", "--log-file", $log)
if (-not $DryRun) { $pyArgs += "--publish" }
& python scripts/x-normal-post.py @pyArgs
