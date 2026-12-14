#!/usr/bin/env powershell
# Démarrage du frontend EduNova.
$ErrorActionPreference = "Stop"
$ProjectRoot = $PSScriptRoot
$FrontendPath = Join-Path $ProjectRoot "frontend"
$FrontendPort = if ($env:EDUNOVA_FRONTEND_PORT) { [int]$env:EDUNOVA_FRONTEND_PORT } else { 5173 }
$env:EDUNOVA_FRONTEND_PORT = "$FrontendPort"
Set-Location -LiteralPath $FrontendPath
if (-not (Test-Path -LiteralPath (Join-Path $FrontendPath "package.json"))) { throw "package.json introuvable dans $FrontendPath." }
if (-not (Test-Path -LiteralPath (Join-Path $FrontendPath "node_modules"))) { throw "Dépendances frontend absentes. Exécutez npm ci dans $FrontendPath." }
if (-not $env:VITE_API_URL) {
    $ApiPort = if ($env:EDUNOVA_PORT) { $env:EDUNOVA_PORT } else { "8017" }
    $env:VITE_API_URL = "http://127.0.0.1:" + $ApiPort
}
Write-Host ("Frontend : http://127.0.0.1:" + $FrontendPort) -ForegroundColor Cyan
Write-Host ("API : " + $env:VITE_API_URL) -ForegroundColor DarkGray
$ErrorActionPreference = "Continue"
npm run dev -- --host 127.0.0.1 --port $FrontendPort 2>&1
$ExitCode = $LASTEXITCODE
if ($ExitCode -ne 0) {
    throw "Le serveur frontend s'est arrêté avec le code $ExitCode."
}
