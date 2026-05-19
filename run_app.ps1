$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

$port = 8501
$address = "0.0.0.0"
$networkIp = "tu-ip-local"

try {
    $match = ipconfig | Select-String -Pattern "IPv4.*:\s+([0-9]+\.[0-9]+\.[0-9]+\.[0-9]+)" | Select-Object -First 1
    if ($match) {
        $networkIp = $match.Matches[0].Groups[1].Value
    }
}
catch {
    $networkIp = "192.168.1.78"
}

Write-Host ""
Write-Host "Iniciando sistema de actividades..." -ForegroundColor Cyan
Write-Host "Liga local: http://127.0.0.1:$port"
Write-Host "Liga red:   http://$networkIp`:$port"
Write-Host ""

if (Get-Command python -ErrorAction SilentlyContinue) {
    python -m streamlit run app.py --server.address $address --server.port $port
    exit $LASTEXITCODE
}

if (Get-Command py -ErrorAction SilentlyContinue) {
    py -m streamlit run app.py --server.address $address --server.port $port
    exit $LASTEXITCODE
}

if (Get-Command streamlit -ErrorAction SilentlyContinue) {
    streamlit run app.py --server.address $address --server.port $port
    exit $LASTEXITCODE
}

$streamlitCandidates = @()
$streamlitCandidates += Get-ChildItem -Path "$env:LOCALAPPDATA\Packages\PythonSoftwareFoundation.Python.*\LocalCache\local-packages\Python*\Scripts\streamlit.exe" -ErrorAction SilentlyContinue

foreach ($candidate in $streamlitCandidates) {
    if (Test-Path -LiteralPath $candidate.FullName) {
        & $candidate.FullName run app.py --server.address $address --server.port $port
        exit $LASTEXITCODE
    }
}

Write-Host "No encontre streamlit/python en PATH." -ForegroundColor Yellow
Write-Host "Abre Anaconda Prompt o la terminal donde usas Jupyter y ejecuta:"
Write-Host ""
Write-Host "cd /d `"$root`""
Write-Host "pip install -r requirements.txt"
Write-Host "streamlit run app.py --server.address 0.0.0.0 --server.port 8501"
Write-Host ""
exit 1
