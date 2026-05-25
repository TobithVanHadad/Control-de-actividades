$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$vbs = Join-Path $root "iniciar_vigilante_silencioso.vbs"

if (-not (Test-Path -LiteralPath $vbs)) {
    Write-Host "No encontre iniciar_vigilante_silencioso.vbs" -ForegroundColor Red
    exit 1
}

$startup = [Environment]::GetFolderPath("Startup")
$shortcutPath = Join-Path $startup "Control Actividades Vigilante.lnk"
$wscript = "$env:SystemRoot\System32\wscript.exe"

$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($shortcutPath)
$shortcut.TargetPath = $wscript
$shortcut.Arguments = "`"$vbs`""
$shortcut.WorkingDirectory = $root
$shortcut.WindowStyle = 7
$shortcut.Description = "Mantiene vivo el sistema de actividades para Cloudflare Tunnel."
$shortcut.Save()

Start-Process -FilePath $wscript -ArgumentList "`"$vbs`"" -WindowStyle Hidden

Write-Host ""
Write-Host "Vigilante instalado en el inicio de Windows." -ForegroundColor Green
Write-Host "Shortcut: $shortcutPath"
Write-Host "La app se revisara cada 5 minutos mientras tu sesion de Windows este abierta."
Write-Host ""
