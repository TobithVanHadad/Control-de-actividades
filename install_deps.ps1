$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

Write-Host ""
Write-Host "Instalando dependencias del sistema..." -ForegroundColor Cyan
Write-Host ""

if (Get-Command python -ErrorAction SilentlyContinue) {
    python -m pip install -r requirements.txt
    exit $LASTEXITCODE
}

if (Get-Command py -ErrorAction SilentlyContinue) {
    py -m pip install -r requirements.txt
    exit $LASTEXITCODE
}

if (Get-Command pip -ErrorAction SilentlyContinue) {
    pip install -r requirements.txt
    exit $LASTEXITCODE
}

$pipCandidates = @()
$pipCandidates += Get-ChildItem -Path "$env:LOCALAPPDATA\Packages\PythonSoftwareFoundation.Python.*\LocalCache\local-packages\Python*\Scripts\pip.exe" -ErrorAction SilentlyContinue

foreach ($candidate in $pipCandidates) {
    if (Test-Path -LiteralPath $candidate.FullName) {
        & $candidate.FullName install -r requirements.txt
        exit $LASTEXITCODE
    }
}

Write-Host "No encontre python/pip en PATH." -ForegroundColor Yellow
Write-Host "Abre Anaconda Prompt o la terminal donde usas Jupyter y ejecuta:"
Write-Host ""
Write-Host "cd /d `"$root`""
Write-Host "pip install -r requirements.txt"
Write-Host ""
exit 1
