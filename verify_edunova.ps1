#!/usr/bin/env powershell
# Vérification non destructive des services EduNova.
$ErrorActionPreference = "Stop"
$ProjectRoot = $PSScriptRoot
$FrontendRoot = Join-Path $ProjectRoot "frontend"
$BackendHost = "127.0.0.1"
$BackendPort = if ($env:EDUNOVA_PORT) { [int]$env:EDUNOVA_PORT } else { 8017 }
$FrontendPort = if ($env:EDUNOVA_FRONTEND_PORT) { [int]$env:EDUNOVA_FRONTEND_PORT } else { 5173 }
$BackendUrl = "http://" + $BackendHost + ":" + $BackendPort
$FrontendUrl = "http://" + $BackendHost + ":" + $FrontendPort
$Results = [System.Collections.Generic.List[object]]::new()
function Add-Check([string]$Name, [bool]$Passed, [string]$Detail) {
    $Results.Add([pscustomobject]@{ Name = $Name; Passed = $Passed; Detail = $Detail })
}
Add-Check "Racine du projet" (Test-Path -LiteralPath (Join-Path $ProjectRoot "pyproject.toml")) $ProjectRoot
Add-Check "Frontend package.json" (Test-Path -LiteralPath (Join-Path $FrontendRoot "package.json")) $FrontendRoot
Add-Check "Dépendances frontend" (Test-Path -LiteralPath (Join-Path $FrontendRoot "node_modules")) "frontend/node_modules"
try {
    $Health = Invoke-WebRequest -Uri ($BackendUrl + "/health") -Method GET -UseBasicParsing -TimeoutSec 5
    Add-Check "API health" ($Health.StatusCode -eq 200) ("HTTP " + $Health.StatusCode)
} catch {
    Add-Check "API health" $false $_.Exception.Message
}
try {
    $Origin = "http://127.0.0.1:" + $FrontendPort
    $Cors = Invoke-WebRequest -Uri ($BackendUrl + "/health") -Method OPTIONS -Headers @{
        Origin = $Origin
        "Access-Control-Request-Method" = "GET"
    } -UseBasicParsing -TimeoutSec 5
    $AllowOrigin = $Cors.Headers["Access-Control-Allow-Origin"]
    Add-Check "CORS frontend" ($Cors.StatusCode -in @(200, 204) -and $AllowOrigin -eq $Origin) ("HTTP " + $Cors.StatusCode + ", Allow-Origin=" + $AllowOrigin)
} catch {
    Add-Check "CORS frontend" $false $_.Exception.Message
}
try {
    $Frontend = Invoke-WebRequest -Uri $FrontendUrl -Method GET -UseBasicParsing -TimeoutSec 5
    Add-Check "Frontend HTTP" ($Frontend.StatusCode -eq 200) ("HTTP " + $Frontend.StatusCode)
} catch {
    Add-Check "Frontend HTTP" $false $_.Exception.Message
}
$Results | Format-Table -AutoSize
$Failures = @($Results | Where-Object { -not $_.Passed })
if ($Failures.Count -gt 0) {
    Write-Error ($Failures.Count.ToString() + " contrôle(s) en échec.")
    exit 1
}
Write-Host "Tous les contrôles non destructifs sont réussis." -ForegroundColor Green
