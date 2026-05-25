$ErrorActionPreference = "SilentlyContinue"

$startup = [Environment]::GetFolderPath("Startup")
$shortcutPath = Join-Path $startup "Control Actividades Vigilante.lnk"

if (Test-Path -LiteralPath $shortcutPath) {
    Remove-Item -LiteralPath $shortcutPath -Force
}

Get-Process powershell | Where-Object {
    $_.CommandLine -like "*watch_public_app.ps1*"
} | Stop-Process -Force

Write-Host ""
Write-Host "Vigilante removido del inicio de Windows." -ForegroundColor Green
Write-Host ""
