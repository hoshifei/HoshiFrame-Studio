$ErrorActionPreference = 'Stop'
$runtime = Join-Path $PSScriptRoot '.venv\Scripts\pythonw.exe'
$entry = Join-Path $PSScriptRoot 'studio.py'
if (-not (Test-Path -LiteralPath $runtime)) { throw 'Install the private .venv runtime first. See INSTALLATION.md.' }
$target = Join-Path $PSScriptRoot 'HoshiFrame Studio.lnk'
$shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($target)
$shortcut.TargetPath = $runtime
$shortcut.Arguments = '"' + $entry + '"'
$shortcut.WorkingDirectory = $PSScriptRoot
$shortcut.Description = 'HoshiFrame Studio • Local development build'
$shortcut.IconLocation = (Join-Path $PSScriptRoot 'HoshiFrame.ico') + ',0'
$shortcut.Save()
