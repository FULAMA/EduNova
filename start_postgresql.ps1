#!/usr/bin/env powershell
# Démarrage local PostgreSQL isolé d'EduNova, puis de la plateforme.
param([switch]$PrepareOnly)

$ErrorActionPreference = "Stop"
$ProjectRoot = $PSScriptRoot
Set-Location -LiteralPath $ProjectRoot
$LocalData = Join-Path $ProjectRoot ".local-data"
if (-not (Test-Path -LiteralPath $LocalData)) {
    New-Item -ItemType Directory -Path $LocalData -Force | Out-Null
}

$PostgreSQLRoot = @(
    "C:\Program Files\PostgreSQL\18",
    "C:\Program Files\PostgreSQL\17"
) | Where-Object { Test-Path -LiteralPath (Join-Path $_ "bin\initdb.exe") } | Select-Object -First 1
if (-not $PostgreSQLRoot) {
    throw "PostgreSQL 18 ou 17 n'a pas été trouvé dans C:\Program Files\PostgreSQL."
}

$Version = Split-Path -Leaf $PostgreSQLRoot
$Port = if ($env:EDUNOVA_POSTGRES_PORT) { [int]$env:EDUNOVA_POSTGRES_PORT } else { 55432 }
if ($Port -lt 1 -or $Port -gt 65535) { throw "EDUNOVA_POSTGRES_PORT doit être compris entre 1 et 65535." }
$ClusterPath = Join-Path $LocalData "postgresql-$Version-edunova-dev"
$PasswordPath = Join-Path $LocalData "edunova-postgresql-dev-password.txt"
$LogPath = Join-Path $LocalData "postgresql-edunova-dev.log"
$InitDb = Join-Path $PostgreSQLRoot "bin\initdb.exe"
$PgCtl = Join-Path $PostgreSQLRoot "bin\pg_ctl.exe"
$Psql = Join-Path $PostgreSQLRoot "bin\psql.exe"

if (-not (Test-Path -LiteralPath (Join-Path $ClusterPath "PG_VERSION"))) {
    if (Test-Path -LiteralPath $ClusterPath) {
        throw "Le répertoire de données existe sans PG_VERSION. Il n'a pas été modifié."
    }
    $SecretBytes = [System.Security.Cryptography.RandomNumberGenerator]::GetBytes(32)
    $Password = [Convert]::ToBase64String($SecretBytes).TrimEnd("=").Replace("+", "-").Replace("/", "_")
    [System.IO.File]::WriteAllText($PasswordPath, $Password + [Environment]::NewLine)
    & $InitDb -D $ClusterPath -U edunova -A scram-sha-256 --pwfile=$PasswordPath --no-locale --encoding=UTF8
    if ($LASTEXITCODE -ne 0) { throw "L'initialisation de PostgreSQL a échoué ($LASTEXITCODE)." }
} elseif (-not (Test-Path -LiteralPath $PasswordPath)) {
    throw "Le mot de passe local PostgreSQL est absent. Le cluster existant n'a pas été modifié."
}

$Password = [System.IO.File]::ReadAllText($PasswordPath).Trim()
if (-not $Password) { throw "Le mot de passe local PostgreSQL est vide." }

& $PgCtl -D $ClusterPath status *> $null
if ($LASTEXITCODE -ne 0) {
    $PortOwner = @(Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue)
    if ($PortOwner.Count -gt 0) {
        throw "Le port PostgreSQL $Port est déjà utilisé. Choisissez un autre port avec EDUNOVA_POSTGRES_PORT."
    }
    & $PgCtl -D $ClusterPath -o "-h 127.0.0.1 -p $Port" -l $LogPath -w start
    if ($LASTEXITCODE -ne 0) { throw "Le démarrage de PostgreSQL a échoué ($LASTEXITCODE). Voir $LogPath." }
}

$env:PGPASSWORD = $Password
try {
    $DatabaseExists = & $Psql -X -w -h 127.0.0.1 -p $Port -U edunova -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='edunova'"
    if ($LASTEXITCODE -ne 0) { throw "Impossible de vérifier la base EduNova sur PostgreSQL." }
    if (($DatabaseExists | Out-String).Trim() -ne "1") {
        & $Psql -X -w -h 127.0.0.1 -p $Port -U edunova -d postgres -v ON_ERROR_STOP=1 -c "CREATE DATABASE edunova"
        if ($LASTEXITCODE -ne 0) { throw "Impossible de créer la base EduNova." }
    }
} finally {
    Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue
}

$env:EDUNOVA_DATABASE_URL = "postgresql://edunova:$Password@127.0.0.1:$Port/edunova"
Write-Host "Base EduNova PostgreSQL neuve prête sur 127.0.0.1:$Port." -ForegroundColor Green
Write-Host "Le schéma courant et ses migrations seront installés au démarrage de l'API." -ForegroundColor DarkGray
if (-not $PrepareOnly) {
    & (Join-Path $ProjectRoot "start.ps1")
}
