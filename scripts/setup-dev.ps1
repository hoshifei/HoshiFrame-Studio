<# Prepare a development environment: scripts\setup-dev.ps1
   Needs Windows x64 and Python 3.14 from python.org. Changes only the folder .venv. #>
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$python = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) {
    if (-not (Get-Command py -ErrorAction SilentlyContinue)) { throw 'Install Python 3.14 (64 bit) with the py launcher from https://www.python.org first.' }
    & py -3.14 -m venv (Join-Path $root '.venv')
    if ($LASTEXITCODE) { throw 'Python 3.14 was not found. Install the 64 bit version from https://www.python.org.' }
}
& $python -m pip install --disable-pip-version-check -r (Join-Path $root 'requirements.txt')
if ($LASTEXITCODE) { throw 'The packages could not be installed.' }
& $python -m pip check
if ($LASTEXITCODE) { throw 'The packages do not fit together.' }
Write-Host 'Ready. Start the editor with scripts\run-dev.ps1'
