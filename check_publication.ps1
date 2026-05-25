param(
    [string]$Url = ""
)

$ErrorActionPreference = "SilentlyContinue"

$port = 8501
$localUrl = "http://127.0.0.1:$port"
$metricsUrl = "http://127.0.0.1:20241/ready"

Write-Host ""
Write-Host "Estado de publicacion" -ForegroundColor Cyan
Write-Host "====================="
Write-Host ""

$listener = netstat -ano | Select-String ":$port\s+.*LISTENING" | Select-Object -First 1
if ($listener) {
    Write-Host "App local:        OK, puerto $port escuchando." -ForegroundColor Green
}
else {
    Write-Host "App local:        FALLA, no veo nada escuchando en puerto $port." -ForegroundColor Red
    Write-Host "                  Abre iniciar_sistema.bat antes de probar el dominio."
}

try {
    $localResponse = Invoke-WebRequest -Uri $localUrl -UseBasicParsing -TimeoutSec 10
    Write-Host "Respuesta local:  OK, $localUrl devuelve HTTP $($localResponse.StatusCode)." -ForegroundColor Green
}
catch {
    Write-Host "Respuesta local:  FALLA, $localUrl no respondio." -ForegroundColor Red
    Write-Host "                  $($_.Exception.Message)"
}

$service = Get-Service -Name Cloudflared -ErrorAction SilentlyContinue
if ($service -and $service.Status -eq "Running") {
    Write-Host "Cloudflared:      OK, servicio corriendo." -ForegroundColor Green
}
elseif ($service) {
    Write-Host "Cloudflared:      FALLA, servicio existe pero esta $($service.Status)." -ForegroundColor Red
}
else {
    Write-Host "Cloudflared:      FALLA, no encontre el servicio Cloudflared." -ForegroundColor Red
}

try {
    $ready = Invoke-WebRequest -Uri $metricsUrl -UseBasicParsing -TimeoutSec 10
    Write-Host "Tunnel ready:     OK, $($ready.Content)" -ForegroundColor Green
}
catch {
    Write-Host "Tunnel ready:     No pude leer $metricsUrl." -ForegroundColor Yellow
}

if ($Url.Trim()) {
    $finalUrl = $Url.Trim()
    if ($finalUrl -notmatch "^https?://") {
        $finalUrl = "https://$finalUrl"
    }

    try {
        $webResponse = Invoke-WebRequest -Uri $finalUrl -UseBasicParsing -TimeoutSec 20
        Write-Host "Dominio publico:  OK, $finalUrl devuelve HTTP $($webResponse.StatusCode)." -ForegroundColor Green
    }
    catch {
        Write-Host "Dominio publico:  FALLA, $finalUrl no respondio bien." -ForegroundColor Red
        Write-Host "                  $($_.Exception.Message)"
    }
}
else {
    Write-Host ""
    Write-Host "Para probar el subdominio ejecuta:" -ForegroundColor Yellow
    Write-Host ".\check_publication.ps1 https://actividades.tudominio.com"
}

Write-Host ""
