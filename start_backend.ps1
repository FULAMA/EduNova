#!/usr/bin/env powershell
# Démarrage local sécurisé du backend EduNova.
$ErrorActionPreference = "Stop"
$ProjectRoot = $PSScriptRoot
Set-Location -LiteralPath $ProjectRoot
$BackendHost = if ($env:EDUNOVA_BIND_HOST) { $env:EDUNOVA_BIND_HOST.Trim() } else { "127.0.0.1" }
$Port = if ($env:EDUNOVA_PORT) { [int]$env:EDUNOVA_PORT } else { 8017 }
$PortOwners = @(Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique)
if ($PortOwners.Count -gt 0) {
    $OwnerList = $PortOwners -join ", "
    throw "Le port $Port est deja utilise (PID: $OwnerList). Aucun processus n'a ete arrete. Choisissez un autre port via EDUNOVA_PORT."
}
$LoopbackHosts = @("127.0.0.1", "localhost", "::1")
$IsLoopback = $LoopbackHosts -contains $BackendHost
if (-not $IsLoopback -and $env:EDUNOVA_ALLOW_NETWORK_BINDING -ne "true") {
    throw "L'écoute réseau est désactivée par défaut. Définissez explicitement EDUNOVA_ALLOW_NETWORK_BINDING=true après configuration de la sécurité réseau."
}
$DatabasePath = if ($env:EDUNOVA_DATABASE_PATH) { $env:EDUNOVA_DATABASE_PATH } else { Join-Path (Join-Path $ProjectRoot ".local-data") "edunova-dev.sqlite3" }
$DatabaseDirectory = Split-Path -Parent $DatabasePath
if ($DatabaseDirectory -and -not (Test-Path -LiteralPath $DatabaseDirectory)) { New-Item -ItemType Directory -Path $DatabaseDirectory -Force | Out-Null }
$env:EDUNOVA_ENVIRONMENT = "development"
$env:EDUNOVA_DATABASE_PATH = $DatabasePath
if (-not $env:EDUNOVA_ACCESS_TOKEN_EXPIRE_MINUTES) { $env:EDUNOVA_ACCESS_TOKEN_EXPIRE_MINUTES = "15" }
if (-not $env:EDUNOVA_REFRESH_TOKEN_EXPIRE_DAYS) { $env:EDUNOVA_REFRESH_TOKEN_EXPIRE_DAYS = "7" }
if (-not $env:EDUNOVA_JWT_SECRET -or $env:EDUNOVA_JWT_SECRET.Length -lt 32) {
    $Random = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $SecretBytes = New-Object byte[] 48
    $Random.GetBytes($SecretBytes)
    $Random.Dispose()
    $env:EDUNOVA_JWT_SECRET = [Convert]::ToBase64String($SecretBytes)
    Write-Warning "Secret JWT éphémère généré pour cette session locale. Les sessions seront invalidées au prochain démarrage."
}
$SeedEnabled = $env:EDUNOVA_DEV_SEED -eq "true"
if ($SeedEnabled) {
    if (-not $IsLoopback) { throw "Le seed de développement est interdit lorsque le backend écoute sur une interface réseau." }
    if (-not $env:EDUNOVA_DEV_SEED_EMAIL -or -not $env:EDUNOVA_DEV_SEED_PASSWORD -or $env:EDUNOVA_DEV_SEED_PASSWORD.Length -lt 16) {
        throw "Pour activer le seed, fournissez explicitement EDUNOVA_DEV_SEED_EMAIL et un mot de passe d'au moins 16 caractères."
    }
    Write-Warning "Seed de développement activé : utilisez uniquement une base jetable locale."
} else {
    $env:EDUNOVA_DEV_SEED = "false"
    Remove-Item Env:EDUNOVA_DEV_SEED_PASSWORD -ErrorAction SilentlyContinue
    Remove-Item Env:EDUNOVA_DEV_SEED_EMAIL -ErrorAction SilentlyContinue
}
$Python = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$ErrorActionPreference = "Continue"
if (Test-Path -LiteralPath $Python) {
    Write-Host ("EduNova API : http://" + $BackendHost + ":" + $Port) -ForegroundColor Cyan
    if ($env:EDUNOVA_DATABASE_URL) {
        $DatabaseUri = [Uri]$env:EDUNOVA_DATABASE_URL
        Write-Host ("Base PostgreSQL : " + $DatabaseUri.Host + ":" + $DatabaseUri.Port + $DatabaseUri.AbsolutePath) -ForegroundColor DarkGray
    } else {
        Write-Host ("Base SQLite : " + $DatabasePath) -ForegroundColor DarkGray
    }
    & $Python -m uvicorn src.presentation.api.main:app --host $BackendHost --port $Port --reload 2>&1
    $ExitCode = $LASTEXITCODE
} else {
    Write-Warning "Environnement virtuel absent ; utilisation de Python du PATH."
    python -m uvicorn src.presentation.api.main:app --host $BackendHost --port $Port --reload 2>&1
    $ExitCode = $LASTEXITCODE
}
if ($ExitCode -ne 0) {
    throw "Le serveur EduNova s'est arrêté avec le code $ExitCode."
}
