$ErrorActionPreference = "SilentlyContinue"

$port = 8501
$connections = Get-NetTCPConnection -LocalPort $port -State Listen

if (-not $connections) {
    Write-Host "No hay sistema escuchando en el puerto $port." -ForegroundColor Yellow
    exit 0
}

$pids = $connections | Select-Object -ExpandProperty OwningProcess -Unique

foreach ($processId in $pids) {
    Write-Host "Deteniendo proceso $processId en puerto $port..." -ForegroundColor Cyan
    Stop-Process -Id $processId -Force
}

Write-Host "Listo. Puerto $port liberado." -ForegroundColor Green
