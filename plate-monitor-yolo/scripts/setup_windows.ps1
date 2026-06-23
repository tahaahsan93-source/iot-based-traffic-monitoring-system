# Creates .venv with Python 3.12 (recommended), installs deps, downloads plate weights.
# Run from repo root:  powershell -ExecutionPolicy Bypass -File .\scripts\setup_windows.ps1

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $Root

function Find-Python312 {
    $candidates = @(
        (Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe"),
        "C:\Python312\python.exe"
    )
    foreach ($path in $candidates) {
        if ($path -and (Test-Path $path)) {
            return (Resolve-Path $path).Path
        }
    }
    if (Get-Command py -ErrorAction SilentlyContinue) {
        try {
            $out = & py -3.12 -c "import sys; print(sys.executable)"
            if ($LASTEXITCODE -eq 0 -and $out) {
                return $out.Trim()
            }
        } catch { }
    }
    return $null
}

Write-Host "Tip: Install Microsoft VC++ 2015-2022 x64 if PyTorch fails to load (WinError 126):"
Write-Host "  winget install -e --id Microsoft.VCRedist.2015+.x64 --accept-package-agreements"
Write-Host ""

$py = Find-Python312
if (-not $py) {
    Write-Error "Python 3.12 not found. Install from https://www.python.org/downloads/ then re-run."
}

Write-Host "Using Python: $py"
& $py -m venv "$Root\.venv"
& "$Root\.venv\Scripts\python.exe" -m pip install --upgrade pip "setuptools>=65,<82" wheel
& "$Root\.venv\Scripts\pip.exe" install -r "$Root\requirements.txt"

& "$Root\.venv\Scripts\python.exe" "$Root\scripts\download_plate_model.py"

Write-Host ""
Write-Host "Smoke test (imports torch + ultralytics)..."
& "$Root\.venv\Scripts\python.exe" -c "import torch; from ultralytics import YOLO; print('OK torch', torch.__version__)"

Write-Host ""
Write-Host "Done. Run:  powershell -ExecutionPolicy Bypass -File .\scripts\run.ps1"
