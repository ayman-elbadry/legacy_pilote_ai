param([switch]$Stop, [switch]$ValidateOnly)
$ErrorActionPreference = 'Stop'
$projectRoot = [IO.Path]::GetFullPath($PSScriptRoot)
$statePath = Join-Path $projectRoot 'runtime/launcher.json'

function Get-OwnedProcess($record) {
    $process = Get-Process -Id ([int]$record.pid) -ErrorAction SilentlyContinue
    if ($process) {
        try {
            if (-not $process.HasExited -and $process.StartTime -and [Math]::Abs(($process.StartTime.ToUniversalTime() - [datetime]$record.started_at).TotalSeconds) -lt 2) { return $process }
        } catch { return $null } # A short-lived child can exit between enumeration and inspection.
    }
    return $null
}

if ($Stop) {
    if (-not (Test-Path -LiteralPath $statePath)) { Write-Host 'Aucun lancement enregistre.'; exit 0 }
    $saved = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json
    foreach ($record in @($saved.processes)[($saved.processes.Count - 1)..0]) {
        $owned = Get-OwnedProcess $record
        if ($owned) { Stop-Process -Id $owned.Id -ErrorAction SilentlyContinue }
    }
    $saved.status = 'stopped'
    $saved | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $statePath -Encoding UTF8
    Write-Host 'Services de ce lancement arretes. Donnees et journaux conserves.'
    exit 0
}

$pythonPath = Join-Path $projectRoot '.venv/Scripts/python.exe'
$vitePath = Join-Path $projectRoot 'frontend/node_modules/vite/bin/vite.js'
foreach ($required in @($pythonPath, $vitePath, (Join-Path $projectRoot '.env'))) {
    if (-not (Test-Path -LiteralPath $required -PathType Leaf)) { throw "Prerequis absent : $required. Voir README.md." }
}
$nodePath = (Get-Command node -ErrorAction Stop).Source
if ($ValidateOnly) { Write-Host 'Prerequis Python, Node, Vite et .env presents. Aucun service lance.'; exit 0 }

$campaignState = Join-Path $projectRoot 'experiments/reliability-v2/resume_state.json'
if (Test-Path -LiteralPath $campaignState) {
    $campaign = Get-Content -LiteralPath $campaignState -Raw | ConvertFrom-Json
    if ($campaign.status -eq 'running') { throw 'Campagne sequentielle en cours : ne pas demarrer un second worker. Attendre son arret.' }
}

if (Test-Path -LiteralPath $statePath) {
    $previous = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json
    $alive = @($previous.processes | Where-Object { Get-OwnedProcess $_ })
    if ($alive.Count -gt 0) {
        try {
            $apiCheck = Invoke-WebRequest -UseBasicParsing 'http://127.0.0.1:8000/health' -TimeoutSec 2
            $uiCheck = Invoke-WebRequest -UseBasicParsing 'http://127.0.0.1:5173' -TimeoutSec 2
            if ($apiCheck.StatusCode -ne 200 -or $uiCheck.StatusCode -ne 200 -or $alive.Count -lt 3) { throw 'Partial launch' }
        } catch { throw 'Le lancement precedent est incomplet. Executer Start-LegacyPilot.ps1 -Stop, puis relancer. Consulter runtime/launch-logs.' }
        Write-Host 'Un lancement est deja actif. Interface : http://127.0.0.1:5173 ; API : http://127.0.0.1:8000/docs'
        exit 0
    }
}
foreach ($port in @(8000, 5173)) {
    if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) { throw "Port $port occupe par un autre processus. Aucun processus utilisateur n'a ete arrete." }
}
$logDir = Join-Path $projectRoot 'runtime/launch-logs'
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$started = @()
$previousPythonPath = $env:PYTHONPATH
try {
    $env:PYTHONPATH = Join-Path $projectRoot 'backend'
    $started += Start-Process -FilePath $pythonPath -ArgumentList @('-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8000') -WorkingDirectory $projectRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logDir 'backend.out.log') -RedirectStandardError (Join-Path $logDir 'backend.err.log') -PassThru
    $started += Start-Process -FilePath $pythonPath -ArgumentList @('-m','app.workers.worker') -WorkingDirectory $projectRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logDir 'worker.out.log') -RedirectStandardError (Join-Path $logDir 'worker.err.log') -PassThru
    $started += Start-Process -FilePath $nodePath -ArgumentList @('"' + $vitePath + '"','--host','127.0.0.1','--port','5173','--strictPort') -WorkingDirectory (Join-Path $projectRoot 'frontend') -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logDir 'frontend.out.log') -RedirectStandardError (Join-Path $logDir 'frontend.err.log') -PassThru
} catch {
    # Start-Process may fail after an earlier service has started. Clean only these owned trees.
    foreach ($spawn in $started) {
        $spawn.Refresh()
        if (-not $spawn.HasExited) { & (Join-Path $env:WINDIR 'System32/taskkill.exe') /PID $spawn.Id /T /F | Out-Null }
    }
    throw
} finally { $env:PYTHONPATH = $previousPythonPath }

# Windows venv launchers can have a child interpreter: record this owned tree too.
Start-Sleep -Seconds 2
$ownedIds = @($started | ForEach-Object { $_.Id })
for ($depth=0; $depth -lt 3; $depth++) {
    $children = @(Get-CimInstance Win32_Process | Where-Object { $ownedIds -contains $_.ParentProcessId -and $ownedIds -notcontains $_.ProcessId } | ForEach-Object { [int]$_.ProcessId })
    $ownedIds += $children
}
$records = @()
foreach ($processId in $ownedIds) {
    $process = Get-Process -Id $processId -ErrorAction SilentlyContinue
    if ($process) {
        try {
            if (-not $process.HasExited -and $process.StartTime) { $records += @{pid=$process.Id; started_at=$process.StartTime.ToUniversalTime().ToString('o'); name=$process.ProcessName} }
        } catch { } # Vite/esbuild may finish a transient child during enumeration.
    }
}
@{status='running'; project=$projectRoot; processes=$records} | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $statePath -Encoding UTF8
$ready = $false
for ($attempt=0; $attempt -lt 30; $attempt++) {
    try {
        $api = Invoke-WebRequest -UseBasicParsing 'http://127.0.0.1:8000/health' -TimeoutSec 2
        $ui = Invoke-WebRequest -UseBasicParsing 'http://127.0.0.1:5173' -TimeoutSec 2
        if ($api.StatusCode -eq 200 -and $ui.StatusCode -eq 200) { $ready=$true; break }
    } catch { Start-Sleep -Milliseconds 500 }
}
if (-not $ready) { throw "Les services ne repondent pas tous. Journaux : $logDir. Arret : .\Start-LegacyPilot.ps1 -Stop" }
$started[1].Refresh()
if ($started[1].HasExited) { throw 'Le worker a quitte. Consulter runtime/launch-logs/worker.err.log et utiliser -Stop avant relance.' }
Write-Host 'LegacyPilot AI demarre : backend + worker + frontend.'
Write-Host 'Interface : http://127.0.0.1:5173'
Write-Host 'API : http://127.0.0.1:8000/docs'
Write-Host 'Arret : .\Start-LegacyPilot.ps1 -Stop'
Write-Host "Journaux : $logDir"
