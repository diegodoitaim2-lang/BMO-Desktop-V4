# Run from any working directory; isolated tests do not touch the user's BMO data.
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Push-Location $projectRoot
try {
    & python tools/run_recovery_checks.py
    if ($LASTEXITCODE -ne 0) { throw 'Os testes de recuperacao falharam. Consulte test-results/recovery.' }
    Write-Host 'Testes locais aprovados. Provedor real, instalador e audio precisam de validacao propria.'
} finally {
    Pop-Location
}
