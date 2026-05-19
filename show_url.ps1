$ErrorActionPreference = "SilentlyContinue"

$port = 8501
$ip = "no-detectada"
$match = ipconfig | Select-String -Pattern "IPv4.*:\s+([0-9]+\.[0-9]+\.[0-9]+\.[0-9]+)" | Select-Object -First 1
if ($match) {
    $ip = $match.Matches[0].Groups[1].Value
}

$hostName = hostname
$listener = netstat -ano | Select-String ":$port\s+.*LISTENING"

Write-Host ""
Write-Host "Liga actual del sistema" -ForegroundColor Cyan
Write-Host "Local:     http://127.0.0.1:$port"
Write-Host "Red IP:    http://$ip`:$port"
Write-Host "Red nombre:http://$hostName`:$port"
Write-Host ""

if ($listener) {
    Write-Host "Estado: el puerto $port esta escuchando." -ForegroundColor Green
}
else {
    Write-Host "Estado: no veo nada escuchando en el puerto $port. Inicia el sistema primero." -ForegroundColor Yellow
}

Write-Host ""
Write-Host "Si una computadora no entra, prueba en esa computadora:"
Write-Host "powershell -NoProfile -Command `"Test-NetConnection $ip -Port $port`""
