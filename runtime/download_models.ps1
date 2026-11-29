$ErrorActionPreference = "Stop"
$project = Split-Path $PSScriptRoot -Parent
& python (Join-Path $project "tools/download_runtime_models.py")
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
