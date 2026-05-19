$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$db = Join-Path $root "data\actividades.db"
$backupDir = Join-Path $root "backups"

if (-not (Test-Path -LiteralPath $db)) {
    Write-Host "Todavia no existe data\actividades.db. Abre la app una vez primero." -ForegroundColor Yellow
    exit 1
}

New-Item -ItemType Directory -Force -Path $backupDir | Out-Null
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$dest = Join-Path $backupDir "actividades-$stamp.db"

Copy-Item -LiteralPath $db -Destination $dest
Write-Host "Respaldo creado:" -ForegroundColor Green
Write-Host $dest
