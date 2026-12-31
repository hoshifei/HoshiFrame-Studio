<# Start the editor from the source: scripts\run-dev.ps1 [arguments of cli.py]
   Without arguments the editor runs in this window and shows errors. Example: scripts\run-dev.ps1 --doctor #>
$root = Split-Path $PSScriptRoot -Parent
$python = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'Run scripts\setup-dev.ps1 first.' }
if ($args.Count) { & $python (Join-Path $root 'cli.py') @args } else { & $python (Join-Path $root 'studio.py') }
exit $LASTEXITCODE
