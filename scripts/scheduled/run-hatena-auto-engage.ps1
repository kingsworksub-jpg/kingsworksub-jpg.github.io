# Launches scripts/hatena-auto-engage.py in --loop --publish mode and lets it run indefinitely,
# appending its output to its own log file. Same shape as run-ameba-auto-engage.ps1.
# The Python script acquires/releases the shared job mutex itself per cycle.

$repo = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location $repo
$logDir = Join-Path $PSScriptRoot "logs"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$log = Join-Path $logDir "hatena-auto-engage.log"
& python scripts/hatena-auto-engage.py --loop --publish --log-file $log
