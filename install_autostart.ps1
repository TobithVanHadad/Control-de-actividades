$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$taskBaseName = "ControlActividades"
$startScript = Join-Path $root "start_public_app.ps1"
$silentBat = Join-Path $root "iniciar_publicacion_silencioso.bat"

if (-not (Test-Path -LiteralPath $startScript)) {
    Write-Host "No encontre start_public_app.ps1 en $root" -ForegroundColor Red
    exit 1
}

$powershell = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
$argument = "-NoProfile -ExecutionPolicy Bypass -File `"$startScript`""
$action = New-ScheduledTaskAction -Execute $powershell -Argument $argument -WorkingDirectory $root

$logonTrigger = New-ScheduledTaskTrigger -AtLogOn
$watchTrigger = New-ScheduledTaskTrigger -Once -At (Get-Date).Date `
    -RepetitionInterval (New-TimeSpan -Minutes 5) `
    -RepetitionDuration (New-TimeSpan -Days 3650)

$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -MultipleInstances IgnoreNew `
    -RestartCount 3 `
    -RestartInterval (New-TimeSpan -Minutes 1)

Register-ScheduledTask `
    -TaskName "$taskBaseName Arranque" `
    -Action $action `
    -Trigger $logonTrigger `
    -Settings $settings `
    -Description "Inicia el sistema de actividades al iniciar sesion." `
    -Force | Out-Null

Register-ScheduledTask `
    -TaskName "$taskBaseName Vigilante" `
    -Action $action `
    -Trigger $watchTrigger `
    -Settings $settings `
    -Description "Revisa cada 5 minutos que el sistema de actividades este vivo." `
    -Force | Out-Null

Start-ScheduledTask -TaskName "$taskBaseName Vigilante"

Write-Host ""
Write-Host "Autoarranque instalado." -ForegroundColor Green
Write-Host "Tareas creadas:"
Write-Host "- $taskBaseName Arranque"
Write-Host "- $taskBaseName Vigilante"
Write-Host ""
Write-Host "La app intentara mantenerse viva en http://127.0.0.1:8501"
Write-Host "Cloudflare debe apuntar a HTTP -> localhost:8501"
Write-Host ""
