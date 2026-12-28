$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$buildPython = Join-Path $PSScriptRoot '.release-env\Scripts\python.exe'
& $buildPython build.py
if ($LASTEXITCODE -ne 0) { throw 'Release build failed' }
