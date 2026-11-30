param([int]$Camera = 0)
$ErrorActionPreference = 'Stop'
$appRoot = Split-Path -Parent $PSScriptRoot
$python = Join-Path $appRoot '.venv-browser/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $python)) {
    throw 'Initialize the main app environments using Launch-FSL.ps1 first.'
}
& $python (Join-Path $PSScriptRoot 'capture.py') --camera $Camera
exit $LASTEXITCODE
