# Start the dashboard using the project virtual environment.
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $Root

$py = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    Write-Error "Missing .venv. Run: powershell -ExecutionPolicy Bypass -File .\scripts\setup_windows.ps1"
}

& $py -m uvicorn app.main:app --host 127.0.0.1 --port 8000
