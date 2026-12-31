<# Build installer, portable ZIP, source archive and SHA256SUMS.txt into dist: scripts\build-release.ps1 [options of tools.release]
   Needs Inno Setup 6 or 7 and a clean Git state. Uploads nothing. #>
$root = Split-Path $PSScriptRoot -Parent
$python = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'Run scripts\setup-dev.ps1 first.' }
Push-Location $root
try { & $python -m tools.release @args; exit $LASTEXITCODE } finally { Pop-Location }
