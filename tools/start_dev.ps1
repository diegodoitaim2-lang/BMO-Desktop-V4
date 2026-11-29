$ErrorActionPreference = 'Stop'
$project = Split-Path -Parent $PSScriptRoot
$pythonDir = Join-Path $project '.venv\Scripts'
$electron = Join-Path $project 'node_modules\electron\dist\electron.exe'
foreach ($required in @($electron, (Join-Path $pythonDir 'python.exe'), (Join-Path $project 'dist\index.html'))) {
    if (!(Test-Path -LiteralPath $required -PathType Leaf)) {
        Add-Type -AssemblyName System.Windows.Forms
        [void][Windows.Forms.MessageBox]::Show("Arquivo necessário para iniciar o BMO ausente: $required", 'BMO Desktop')
        exit 1
    }
}
$env:PATH = "$pythonDir;$env:PATH"
$env:PYTHONUTF8 = '1'
$env:BMO_ELECTRON_LOAD_DIST = '1'
Start-Process -FilePath $electron -ArgumentList '.' -WorkingDirectory $project
