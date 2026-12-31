<# Run tests: scripts\test.ps1            the short set, about two minutes
             scripts\test.ps1 blade flat  named tests #>
$root = Split-Path $PSScriptRoot -Parent
$python = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'Run scripts\setup-dev.ps1 first.' }
$list = if ($args.Count) { $args } else { 'foundation', 'projects', 'timing', 'dsp', 'volume numbers', 'strip peaks', 'recording engine', 'shaders', 'flat', 'blade', 'workflow' }
$failed = 0
Push-Location $root
try {
    foreach ($t in $list) {
        & $python -m ('tests.' + ($t -split ' ')[0]) @(($t -split ' ') | Select-Object -Skip 1)
        if ($LASTEXITCODE) { $failed++; Write-Host "FAILED $t" }
    }
    & $python -m tools.privacy; if ($LASTEXITCODE) { $failed++ }
} finally { Pop-Location }
if ($failed) { Write-Host "$failed failed"; exit 1 }
Write-Host 'All passed'
