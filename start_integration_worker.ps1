[CmdletBinding()]
param(
    [ValidateRange(0.1, 300)]
    [double]$PollIntervalSeconds = 2,
    [ValidateRange(1, 1000)]
    [int]$BatchSize = 100
)

$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $ProjectRoot

$Python = Join-Path $ProjectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $Python)) {
    $PythonCommand = Get-Command python -ErrorAction SilentlyContinue
    if ($null -eq $PythonCommand) {
        throw 'Python est introuvable. Installez les dépendances du projet avant de lancer le worker.'
    }
    $Python = $PythonCommand.Source
}

$env:EDUNOVA_INTEGRATION_WORKER_POLL_SECONDS = [string]$PollIntervalSeconds
$env:EDUNOVA_INTEGRATION_WORKER_BATCH_SIZE = [string]$BatchSize
& $Python -m src.infrastructure.events.worker
exit $LASTEXITCODE
