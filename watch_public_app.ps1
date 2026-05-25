$ErrorActionPreference = "SilentlyContinue"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$startScript = Join-Path $root "start_public_app.ps1"
$dataDir = Join-Path $root "data"
$logDir = Join-Path $dataDir "logs"
$watchLog = Join-Path $logDir "watchdog.log"

New-Item -ItemType Directory -Path $logDir -Force | Out-Null

$createdNew = $false
$mutex = New-Object System.Threading.Mutex($true, "ControlActividadesWatchdog", [ref]$createdNew)
if (-not $createdNew) {
    Add-Content -Path $watchLog -Value "[$(Get-Date -Format "yyyy-MM-dd HH:mm:ss")] El vigilante ya estaba corriendo. Saliendo."
    exit 0
}

try {
    while ($true) {
        $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
        Add-Content -Path $watchLog -Value "[$timestamp] Revisando sistema..."
        powershell -NoProfile -ExecutionPolicy Bypass -File $startScript | Add-Content -Path $watchLog
        Start-Sleep -Seconds 300
    }
}
finally {
    $mutex.ReleaseMutex()
    $mutex.Dispose()
}
