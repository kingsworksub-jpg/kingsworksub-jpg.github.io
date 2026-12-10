param([switch]$DryRun)

# Keep this file ASCII-only.
#
# Windows Task Scheduler entry point for the fixed Amazon affiliate series.
# Runs scripts/x-amazon-series-post.py in --loop --publish mode.
# The Python loop posts the next unposted item from data/x-amazon-series-posts.json,
# up to X_AMAZON_SERIES_POSTS_PER_DAY (default 10) per day.
#
# The loop acquires the shared X job mutex per cycle itself, so do NOT wrap this
# in Invoke-WithJobLock.

$repo = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location $repo
$logDir = Join-Path $PSScriptRoot "logs"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$log = Join-Path $logDir "x-amazon-series.log"

$pyArgs = @("--loop", "--log-file", $log)
if (-not $DryRun) { $pyArgs += "--publish" }
& python scripts/x-amazon-series-post.py @pyArgs
