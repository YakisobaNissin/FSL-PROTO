$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot

$base = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'
if ($env:FSL_PYTHON312) { $base = $env:FSL_PYTHON312 }
if (-not (Test-Path -LiteralPath $base)) {
    if (-not (Get-Command py -ErrorAction SilentlyContinue)) { throw 'Install 64-bit Python 3.12 first.' }
    $base = & py -3.12 -c 'import sys; print(sys.executable)'
    if ($LASTEXITCODE -ne 0) { throw 'Install 64-bit Python 3.12 first.' }
}
& $base -c 'import sys; raise SystemExit(sys.version_info[:2] != (3,12))'
if ($LASTEXITCODE -ne 0) { throw 'FSL_PYTHON312 must point to Python 3.12.' }

function Initialize-Environment($folder, $requirements) {
    $python = Join-Path $folder 'Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $python)) {
        & $base -m venv $folder
        if ($LASTEXITCODE -ne 0) { throw "Could not create $folder." }
    }
    $stamp = Join-Path $folder 'requirements.sha256'
    $hash = (Get-FileHash -LiteralPath $requirements -Algorithm SHA256).Hash
    if (-not (Test-Path -LiteralPath $stamp) -or (Get-Content -LiteralPath $stamp -Raw).Trim() -ne $hash) {
        & $base -m pip --python $python install -r $requirements
        if ($LASTEXITCODE -ne 0) { throw "Could not install $requirements." }
        Set-Content -LiteralPath $stamp -Value $hash
    }
}

Initialize-Environment '.venv-browser' 'requirements-browser.txt'
Initialize-Environment '.venv-letters' 'requirements-letters.txt'
& '.\.venv-browser\Scripts\python.exe' combined_app.py
exit $LASTEXITCODE
