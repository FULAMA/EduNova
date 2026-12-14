@echo off
setlocal
REM Point d'entree historique : delegue le demarrage au script PowerShell securise.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1" %*
exit /b %ERRORLEVEL%
