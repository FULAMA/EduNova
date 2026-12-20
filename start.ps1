#!/usr/bin/env powershell
# Démarrage coordonné du backend et du frontend EduNova.
$ErrorActionPreference = "Stop"
$ProjectRoot = $PSScriptRoot
$BackendScript = Join-Path $ProjectRoot "start_backend.ps1"
$FrontendScript = Join-Path $ProjectRoot "start_frontend.ps1"
if (-not (Test-Path -LiteralPath $BackendScript) -or -not (Test-Path -LiteralPath $FrontendScript)) {
    throw "Scripts de démarrage introuvables dans $ProjectRoot."
}
$BackendHost = if ($env:EDUNOVA_BIND_HOST) { $env:EDUNOVA_BIND_HOST.Trim() } else { "127.0.0.1" }
$BackendPort = if ($env:EDUNOVA_PORT) { [int]$env:EDUNOVA_PORT } else { 8017 }
$FrontendPort = if ($env:EDUNOVA_FRONTEND_PORT) { [int]$env:EDUNOVA_FRONTEND_PORT } else { 5173 }
foreach ($PortToCheck in @($BackendPort, $FrontendPort)) {
    $Owners = @(Get-NetTCPConnection -State Listen -LocalPort $PortToCheck -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique)
    if ($Owners.Count -gt 0) {
        throw "Le port $PortToCheck est deja utilise (PID: $($Owners -join ', ')). Aucun processus n'a ete arrete et aucun service EduNova n'a ete lance. Choisissez des ports libres avec EDUNOVA_PORT et EDUNOVA_FRONTEND_PORT."
    }
}
$env:EDUNOVA_PORT = "$BackendPort"
$env:EDUNOVA_FRONTEND_PORT = "$FrontendPort"
$LoopbackHosts = @("127.0.0.1", "localhost", "::1")
if (($LoopbackHosts -notcontains $BackendHost) -and $env:EDUNOVA_ALLOW_NETWORK_BINDING -ne "true") {
    throw "L'écoute réseau nécessite EDUNOVA_ALLOW_NETWORK_BINDING=true et une configuration de sécurité adaptée."
}
$env:EDUNOVA_BIND_HOST = $BackendHost
$env:EDUNOVA_ENVIRONMENT = "development"
if (-not $env:EDUNOVA_DATABASE_PATH) { $env:EDUNOVA_DATABASE_PATH = Join-Path (Join-Path $ProjectRoot ".local-data") "edunova-dev.sqlite3" }
$DatabaseDirectory = Split-Path -Parent $env:EDUNOVA_DATABASE_PATH
if ($DatabaseDirectory -and -not (Test-Path -LiteralPath $DatabaseDirectory)) { New-Item -ItemType Directory -Path $DatabaseDirectory -Force | Out-Null }
if (-not $env:EDUNOVA_JWT_SECRET -or $env:EDUNOVA_JWT_SECRET.Length -lt 32) {
    $Random = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $SecretBytes = New-Object byte[] 48
    $Random.GetBytes($SecretBytes)
    $Random.Dispose()
    $env:EDUNOVA_JWT_SECRET = [Convert]::ToBase64String($SecretBytes)
}
if ($env:EDUNOVA_DEV_SEED -eq "true") {
    if ($LoopbackHosts -notcontains $BackendHost) { throw "Le seed de développement est interdit sur une interface réseau." }
    if (-not $env:EDUNOVA_DEV_SEED_EMAIL -or -not $env:EDUNOVA_DEV_SEED_PASSWORD -or $env:EDUNOVA_DEV_SEED_PASSWORD.Length -lt 16) {
        throw "Le seed exige un email explicite et un mot de passe d'au moins 16 caractères."
    }
} else {
    $env:EDUNOVA_DEV_SEED = "false"
    Remove-Item Env:EDUNOVA_DEV_SEED_PASSWORD -ErrorAction SilentlyContinue
    Remove-Item Env:EDUNOVA_DEV_SEED_EMAIL -ErrorAction SilentlyContinue
}
$BackendArgs = '-NoProfile -ExecutionPolicy Bypass -File "' + $BackendScript + '"'
$FrontendArgs = '-NoProfile -ExecutionPolicy Bypass -File "' + $FrontendScript + '"'
$Backend = Start-Process -FilePath "powershell.exe" -ArgumentList $BackendArgs -WorkingDirectory $ProjectRoot -PassThru
Start-Sleep -Seconds 2
$Frontend = Start-Process -FilePath "powershell.exe" -ArgumentList $FrontendArgs -WorkingDirectory $ProjectRoot -PassThru
Write-Host "EduNova démarré en mode développement." -ForegroundColor Green
Write-Host ("Backend : http://" + $BackendHost + ":" + $BackendPort + " (PID " + $Backend.Id + ")") -ForegroundColor Cyan
Write-Host ("Frontend : http://127.0.0.1:" + $FrontendPort + " (PID " + $Frontend.Id + ")") -ForegroundColor Cyan
if ($env:EDUNOVA_DATABASE_URL) {
    $DatabaseUri = [Uri]$env:EDUNOVA_DATABASE_URL
    Write-Host ("Base PostgreSQL : " + $DatabaseUri.Host + ":" + $DatabaseUri.Port + $DatabaseUri.AbsolutePath) -ForegroundColor DarkGray
} else {
    Write-Host ("Base SQLite : " + $env:EDUNOVA_DATABASE_PATH) -ForegroundColor DarkGray
}
Write-Host ("Seed : " + $env:EDUNOVA_DEV_SEED) -ForegroundColor DarkGray
