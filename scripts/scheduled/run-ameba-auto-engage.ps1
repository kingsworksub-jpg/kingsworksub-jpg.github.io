# Launches scripts/ameba-auto-engage.py in --loop --publish mode and lets it run indefinitely,
# appending its output to its own log file. Same shape as run-x-auto-like.ps1 (see that file's
# header comment for why --log-file is used instead of PowerShell's *>> redirect, and why this
# script does not need to hold the kingsworksub-blog-x-jobs mutex itself -- the python script
# acquires/releases it per cycle internally).

$repo = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location $repo
$logDir = Join-Path $PSScriptRoot "logs"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$log = Join-Path $logDir "ameba-auto-engage.log"
& python scripts/ameba-auto-engage.py --loop --publish --log-file $log
