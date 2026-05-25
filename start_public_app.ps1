$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

$port = 8501
$address = "0.0.0.0"
$localUrl = "http://127.0.0.1:$port"
$dataDir = Join-Path $root "data"
$logDir = Join-Path $dataDir "logs"
$pidFile = Join-Path $dataDir "streamlit.pid"
$stdoutLog = Join-Path $logDir "streamlit.out.log"
$stderrLog = Join-Path $logDir "streamlit.err.log"

New-Item -ItemType Directory -Path $dataDir -Force | Out-Null
New-Item -ItemType Directory -Path $logDir -Force | Out-Null

function Test-AppReady {
    try {
        $response = Invoke-WebRequest -Uri $localUrl -UseBasicParsing -TimeoutSec 5
        return ($response.StatusCode -eq 200)
    }
    catch {
        return $false
    }
}

$listener = netstat -ano | Select-String ":$port\s+.*LISTENING" | Select-Object -First 1
if ($listener) {
    if (Test-AppReady) {
        Write-Host "El sistema ya esta corriendo en $localUrl" -ForegroundColor Green
        Write-Host "Cloudflare debe apuntar a: HTTP -> localhost:$port"
        exit 0
    }

    Write-Host "El puerto $port esta ocupado, pero la app no responde." -ForegroundColor Yellow
    Write-Host "Ejecuta detener_sistema.bat y vuelve a intentar."
    exit 1
}

$launches = @()

$python = Get-Command python -ErrorAction SilentlyContinue
if ($python) {
    $launches += [pscustomobject]@{
        File = $python.Source
        Args = @("-m", "streamlit", "run", "app.py", "--server.address", $address, "--server.port", "$port", "--server.headless", "true")
    }
}

$py = Get-Command py -ErrorAction SilentlyContinue
if ($py) {
    $launches += [pscustomobject]@{
        File = $py.Source
        Args = @("-m", "streamlit", "run", "app.py", "--server.address", $address, "--server.port", "$port", "--server.headless", "true")
    }
}

$streamlit = Get-Command streamlit -ErrorAction SilentlyContinue
if ($streamlit) {
    $launches += [pscustomobject]@{
        File = $streamlit.Source
        Args = @("run", "app.py", "--server.address", $address, "--server.port", "$port", "--server.headless", "true")
    }
}

$streamlitCandidates = Get-ChildItem -Path "$env:LOCALAPPDATA\Packages\PythonSoftwareFoundation.Python.*\LocalCache\local-packages\Python*\Scripts\streamlit.exe" -ErrorAction SilentlyContinue
foreach ($candidate in $streamlitCandidates) {
    $launches += [pscustomobject]@{
        File = $candidate.FullName
        Args = @("run", "app.py", "--server.address", $address, "--server.port", "$port", "--server.headless", "true")
    }
}

foreach ($launch in $launches) {
    if (-not (Test-Path -LiteralPath $launch.File)) {
        continue
    }

    Write-Host "Iniciando sistema en segundo plano..." -ForegroundColor Cyan
    Write-Host "Comando: $($launch.File)"

    $process = Start-Process `
        -FilePath $launch.File `
        -ArgumentList $launch.Args `
        -WorkingDirectory $root `
        -WindowStyle Hidden `
        -PassThru `
        -RedirectStandardOutput $stdoutLog `
        -RedirectStandardError $stderrLog

    Set-Content -Path $pidFile -Value $process.Id

    for ($i = 1; $i -le 20; $i++) {
        Start-Sleep -Seconds 1
        if (Test-AppReady) {
            Write-Host "Listo. Sistema publicado localmente en $localUrl" -ForegroundColor Green
            Write-Host "PID: $($process.Id)"
            Write-Host "Logs: $logDir"
            Write-Host "Cloudflare debe apuntar a: HTTP -> localhost:$port"
            exit 0
        }
    }

    Write-Host "No pude confirmar arranque. Revisa logs:" -ForegroundColor Yellow
    Write-Host $stdoutLog
    Write-Host $stderrLog
    exit 1
}

Write-Host "No encontre Python, py o Streamlit para iniciar la app." -ForegroundColor Red
Write-Host "Abre una terminal donde funcione Streamlit y ejecuta:"
Write-Host "streamlit run app.py --server.address 0.0.0.0 --server.port 8501"
exit 1
