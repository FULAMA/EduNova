#!/usr/bin/env powershell
# Alias historique conservé pour compatibilité.
$ErrorActionPreference = "Stop"
$BackendScript = Join-Path $PSScriptRoot "start_backend.ps1"
if (-not (Test-Path -LiteralPath $BackendScript)) { throw "Script backend introuvable : $BackendScript" }
& $BackendScript
