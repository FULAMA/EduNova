$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $ProjectRoot
$env:PYTHONDONTWRITEBYTECODE = "1"
$PytestTemp = Join-Path $env:TEMP ("edunova-pytest-check-" + [guid]::NewGuid().ToString("N"))

Write-Host "=== EduNova Engineering Check ===" -ForegroundColor Cyan
Write-Host ""
Write-Host "[1/4] Compilation Python..." -ForegroundColor Yellow
python -m compileall -q src tests
if ($LASTEXITCODE -ne 0) { throw "Échec de la compilation Python." }
Write-Host "OK" -ForegroundColor Green

Write-Host ""
Write-Host "[2/4] Ruff - analyse..." -ForegroundColor Yellow
ruff check src tests
if ($LASTEXITCODE -ne 0) { throw "Ruff a détecté des erreurs." }
Write-Host "OK" -ForegroundColor Green

Write-Host ""
Write-Host "[3/4] Vérification Git..." -ForegroundColor Yellow
git diff --check
if ($LASTEXITCODE -ne 0) { throw "Git signale des problèmes de whitespace." }
Write-Host "OK" -ForegroundColor Green

Write-Host ""
Write-Host "[4/4] Tests..." -ForegroundColor Yellow
pytest -q --basetemp $PytestTemp
$TestExitCode = $LASTEXITCODE
if (Test-Path -LiteralPath $PytestTemp) { Remove-Item -LiteralPath $PytestTemp -Recurse -Force }
if ($TestExitCode -ne 0) { throw "Les tests ont échoué." }
Write-Host "OK" -ForegroundColor Green
Write-Host ""
Write-Host "=== EDUNOVA CHECK PASSED ===" -ForegroundColor Green
