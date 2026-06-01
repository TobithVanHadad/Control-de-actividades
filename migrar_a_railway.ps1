$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

Write-Host ""
Write-Host "Migracion de SQLite local a Railway Postgres" -ForegroundColor Cyan
Write-Host "Esta herramienta no guarda tu URL en archivos." -ForegroundColor Yellow
Write-Host ""

if (!(Test-Path -LiteralPath "data\actividades.db")) {
    Write-Host "No encontre data\actividades.db en esta carpeta." -ForegroundColor Red
    exit 1
}

$databaseUrl = Read-Host "Pega aqui la DATABASE_PUBLIC_URL de Railway"
if ([string]::IsNullOrWhiteSpace($databaseUrl) -or !$databaseUrl.StartsWith("postgresql://")) {
    Write-Host "La URL debe empezar con postgresql://. Vuelve a intentarlo." -ForegroundColor Red
    exit 1
}

$resetAnswer = Read-Host "Si Railway ya tiene datos de prueba y quieres borrarlos, escribe RESET. Si no, presiona Enter"

function Find-Python {
    $candidates = @()

    $pythonCommand = Get-Command python -ErrorAction SilentlyContinue
    if ($pythonCommand) {
        $candidates += $pythonCommand.Source
    }

    $pyCommand = Get-Command py -ErrorAction SilentlyContinue
    if ($pyCommand) {
        $candidates += $pyCommand.Source
    }

    $candidates += "$env:LOCALAPPDATA\Microsoft\WindowsApps\PythonSoftwareFoundation.Python.3.11_qbz5n2kfra8p0\python.exe"
    $candidates += "$env:LOCALAPPDATA\Microsoft\WindowsApps\python.exe"
    $candidates += "$env:LOCALAPPDATA\Microsoft\WindowsApps\python3.11.exe"
    $candidates += "$env:USERPROFILE\AppData\Local\Programs\Python\Python311\python.exe"
    $candidates += "$env:USERPROFILE\AppData\Local\Programs\Python\Python312\python.exe"

    foreach ($candidate in $candidates | Where-Object { $_ } | Select-Object -Unique) {
        try {
            & $candidate --version *> $null
            if ($LASTEXITCODE -eq 0) {
                return $candidate
            }
        }
        catch {
        }
    }

    return $null
}

$python = Find-Python
if (!$python) {
    Write-Host "No encontre python. Abre PowerShell donde instalaste Streamlit y ejecuta:" -ForegroundColor Red
    Write-Host "cd `"$root`""
    Write-Host "`$env:DATABASE_URL=`"TU_URL_DE_RAILWAY`""
    Write-Host "python cloud\migrate_sqlite_to_postgres.py"
    exit 1
}

Write-Host "Python detectado: $python" -ForegroundColor DarkGray

$env:DATABASE_URL = $databaseUrl

Write-Host ""
Write-Host "Instalando/validando dependencias..." -ForegroundColor Cyan
& $python -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

Write-Host ""
Write-Host "Migrando datos a Railway..." -ForegroundColor Cyan
if ($resetAnswer -eq "RESET") {
    & $python cloud\migrate_sqlite_to_postgres.py --reset
}
else {
    & $python cloud\migrate_sqlite_to_postgres.py
}

$exitCode = $LASTEXITCODE
$env:DATABASE_URL = ""

if ($exitCode -eq 0) {
    Write-Host ""
    Write-Host "Migracion terminada. Ahora pon esa misma URL en Secrets de Streamlit Cloud." -ForegroundColor Green
}

exit $exitCode
