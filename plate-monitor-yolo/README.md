# Vehicle Watch Dashboard

Python + YOLO starter project for:

- reading a live camera feed
- detecting vehicle number plates
- running OCR on the plate text
- matching the plate against a local vehicle database
- flagging plates that have previous challans or a police report
- showing the live feed and alerts in a web dashboard

## Important note

This starter uses a **local demo SQLite database**. It does **not** connect to any official challan or police system by default. To use real data, replace the local lookup logic with your authorized API or database integration.

## Stack

- `FastAPI` for the web app and API
- `OpenCV` for the live camera feed
- `Ultralytics YOLO` for plate detection
- `EasyOCR` for reading the number plate text
- `SQLite + SQLAlchemy` for local records

## Project structure

```text
app/
  camera.py
  config.py
  database.py
  main.py
  models.py
  plate_service.py
  templates/index.html
models/
scripts/
  setup_windows.ps1
  run.ps1
  download_plate_model.py
requirements.txt
vehicle_watch.db   # created at runtime
```

## Prerequisites (Windows)

1. **Python 3.12 (recommended)** — PyTorch and EasyOCR are unreliable on very new Python versions (for example 3.14). Install [Python 3.12](https://www.python.org/downloads/) and ensure `py -3.12` works.
2. **Microsoft Visual C++ 2015–2022 Redistributable (x64)** — required so PyTorch (`torch`) can load its DLLs. If imports fail with `WinError 126` or “DLL load failed”, install from Microsoft or run:

```powershell
winget install -e --id Microsoft.VCRedist.2015+.x64 --accept-package-agreements
```

## Setup

### Automated (Windows)

From the project folder:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup_windows.ps1
powershell -ExecutionPolicy Bypass -File .\scripts\run.ps1
```

### Manual

1. Create a virtual environment with Python 3.12:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

2. Install dependencies:

```powershell
pip install -r requirements.txt
```

3. Download a ready-made public license plate YOLO model:

```powershell
.\.venv\Scripts\python.exe scripts\download_plate_model.py
```

This downloads a small pre-trained license plate detector into `models/license_plate.pt`.
If you later train your own model, replace that file with your custom weights.

4. Run the app (always use this venv so `torch` matches Python 3.12):

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

5. Open:

[`http://127.0.0.1:8000`](http://127.0.0.1:8000)

## Camera source

By default the app uses your local webcam:

```powershell
set CAMERA_SOURCE=0
```

For an IP camera / RTSP stream:

```powershell
set CAMERA_SOURCE=rtsp://username:password@camera-ip/stream
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

## Demo database records

The app auto-seeds a few sample vehicles:

- `ABC123` -> clear
- `LEA1234` -> previous challans
- `KHI9876` -> police reported

## Next upgrades

- replace the local SQLite lookup with a real challan/police API
- add user login and audit logs
- store snapshots for flagged vehicles
- add a search page for manual plate lookup
- train or swap in a stronger regional license plate detection model
