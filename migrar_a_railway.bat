@echo off
cd /d "%~dp0"
title Migrar base a Railway
echo.
echo Iniciando migracion a Railway...
echo.
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0migrar_a_railway.ps1"
echo.
echo Proceso terminado con codigo %ERRORLEVEL%.
pause
