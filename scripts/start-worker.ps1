$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
$env:PYTHONPATH = (Join-Path (Get-Location) 'backend')
& .\.venv\Scripts\python.exe -m app.workers.worker
