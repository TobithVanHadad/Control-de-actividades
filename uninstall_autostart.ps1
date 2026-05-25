$ErrorActionPreference = "SilentlyContinue"

$tasks = @("ControlActividades Arranque", "ControlActividades Vigilante")

foreach ($task in $tasks) {
    Unregister-ScheduledTask -TaskName $task -Confirm:$false
}

Write-Host ""
Write-Host "Autoarranque desinstalado." -ForegroundColor Green
Write-Host ""
