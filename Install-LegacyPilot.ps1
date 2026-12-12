param([string]$PythonCommand = 'python', [switch]$ValidateOnly)
$ErrorActionPreference = 'Stop'
$projectRoot = [IO.Path]::GetFullPath($PSScriptRoot)
$previousPythonPath = $env:PYTHONPATH
Push-Location -LiteralPath $projectRoot
try {
    $python = (Get-Command $PythonCommand -ErrorAction Stop).Source
    $version = & $python -c "import sys; print('%d.%d' % sys.version_info[:2])"
    if ($LASTEXITCODE -ne 0 -or $version -ne '3.14') { throw 'Python 3.14 is required for the tested code syntax. Install it separately; no system Python will be modified.' }
    $node = (Get-Command node -ErrorAction Stop).Source
    $npm = (Get-Command npm.cmd -ErrorAction Stop).Source
    $git = (Get-Command git -ErrorAction Stop).Source
    $nodeVersion = & $node --version
    if ([int]($nodeVersion.TrimStart('v').Split('.')[0]) -lt 20) { throw 'Node.js 20 or later is required. Install Node separately.' }
    & $git --version
    Write-Host "Python $version ; Node $nodeVersion ; Git and npm available."
    if ($ValidateOnly) { Write-Host 'Prerequisites checked. No installation performed.'; exit 0 }
    if (-not (Test-Path -LiteralPath '.venv/Scripts/python.exe')) {
        & $python -m venv .venv
        if ($LASTEXITCODE -ne 0) { throw 'Could not create project virtual environment.' }
    }
    $venvPython = Join-Path $projectRoot '.venv/Scripts/python.exe'
    & $venvPython -m pip install -r backend/requirements-dev.txt
    if ($LASTEXITCODE -ne 0) { throw 'Python dependencies failed. Check network, package index and backend/requirements-dev.txt. Existing system Python unchanged.' }
    Push-Location -LiteralPath (Join-Path $projectRoot 'frontend')
    try {
        & $npm ci --legacy-peer-deps
        if ($LASTEXITCODE -ne 0) { throw 'npm ci failed. Check network and package-lock.json.' }
        & $npm run build
        if ($LASTEXITCODE -ne 0) { throw 'Production frontend build failed.' }
    } finally { Pop-Location }
    if (-not (Test-Path -LiteralPath '.env')) {
        $configuration = Get-Content -LiteralPath '.env.example' -Raw
        $configuration = $configuration -replace '(?m)^PYTHON3_PATH=.*$', ('PYTHON3_PATH=' + $venvPython.Replace('\','/'))
        $py2 = Join-Path $env:LOCALAPPDATA 'LegacyPilot Python27/python.exe'
        if (Test-Path -LiteralPath $py2) {
            $configuration = $configuration -replace '(?m)^PYTHON2_PATH=.*$', ('PYTHON2_PATH=' + $py2.Replace('\','/'))
        }
        [IO.File]::WriteAllText((Join-Path $projectRoot '.env'), $configuration, [Text.UTF8Encoding]::new($false))
        Write-Host 'Created private .env. Configure GROQ_API_KEY and an available LLM_MODEL yourself. No key is bundled.'
    } else { Write-Host 'Existing .env preserved.' }
    $env:PYTHONPATH = Join-Path $projectRoot 'backend'
    & $venvPython -c "from app.core.config import Settings; from app.database.session import database, initialize; s=Settings().prepare(); e,_=database(s); initialize(e); e.dispose(); print('SQLite initialized')"
    if ($LASTEXITCODE -ne 0) { throw 'Application database initialization failed.' }
    Write-Host 'If Python 2.7.18 is absent, local Python 2 baseline stays BLOCKED. Configure PYTHON2_PATH after a separate approved installation.'
    Write-Host 'No Python 2, model, Docker or system software has been installed.'
    Write-Host 'Start: powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Start-LegacyPilot.ps1'
} finally { $env:PYTHONPATH = $previousPythonPath; Pop-Location }
