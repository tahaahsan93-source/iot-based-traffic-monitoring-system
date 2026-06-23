# Vehicle Watch Dashboard — Project Report

**Project name:** Vehicle Watch / Plate Monitor YOLO  
**Location:** `C:\Users\Hamza\plate-monitor-yolo`  
**Report date:** May 2026  
**Type:** Proof-of-concept (local demo)

---

## 1. Executive summary

Vehicle Watch is a real-time license plate monitoring application built with Python. It captures live video from a webcam or IP camera, detects number plates using a YOLO-based model, reads plate text with OCR, and compares the result against a local vehicle database. Vehicles with previous challans or police flags are highlighted on a web dashboard.

The system is designed as a **local demonstration prototype**. It does not connect to official government or police databases unless that integration is added later. It is suitable for learning, demos, and as a foundation for a production system with proper data sources and authorization.

---

## 2. Project objectives

| Objective | Status |
|-----------|--------|
| Live camera feed in a web browser | Implemented |
| Automatic license plate detection (YOLO) | Implemented |
| OCR of plate characters | Implemented |
| Match plates against a local database | Implemented |
| Flag challans / police reports | Implemented |
| Web dashboard with alerts | Implemented |
| Official challan/police API integration | Not implemented (future) |

---

## 3. System architecture

```
┌─────────────┐     ┌──────────────────────────────────────────┐
│  Webcam /   │     │           FastAPI application           │
│  RTSP cam   │────▶│  ┌────────────┐    ┌─────────────────┐  │
└─────────────┘     │  │ PlateMonitor│───▶│ PlateRecognizer │  │
                    │  │  (thread)   │    │ YOLO + EasyOCR  │  │
                    │  └──────┬──────┘    └────────┬────────┘  │
                    │         │                     │          │
                    │         ▼                     ▼          │
                    │  ┌────────────┐    ┌─────────────────┐  │
                    │  │ MJPEG feed │    │ plate_match.py  │  │
                    │  │ /video_feed│    │ fuzzy DB lookup │  │
                    │  └────────────┘    └────────┬────────┘  │
                    │                            │          │
                    │                            ▼          │
                    │                   ┌─────────────────┐  │
                    │                   │ SQLite (local)  │  │
                    │                   └─────────────────┘  │
                    └──────────────────────────────────────────┘
                              │
                              ▼
                    ┌──────────────────┐
                    │ Browser dashboard │
                    │ http://127.0.0.1  │
                    └──────────────────┘
```

### Processing pipeline

1. **Capture** — OpenCV reads frames from `CAMERA_SOURCE` (default: webcam `0`).
2. **Detect** — Ultralytics YOLO (`models/license_plate.pt`) finds plate bounding boxes.
3. **Read** — EasyOCR extracts text; multi-line plates (e.g. `KHI` over `9876`) are merged top-to-bottom.
4. **Match** — Text is normalized (uppercase, alphanumeric only) and matched to SQLite with optional fuzzy matching for OCR errors.
5. **Alert** — Risk level is assigned; events are logged; the dashboard updates every 2 seconds.

---

## 4. Technology stack

| Layer | Technology | Role |
|-------|------------|------|
| Web framework | FastAPI | HTTP API, page routes, lifespan hooks |
| ASGI server | Uvicorn | Serves app on port 8000 |
| Video | OpenCV | Camera capture, frame annotation, JPEG encoding |
| Detection | Ultralytics YOLO | Pre-trained license plate detector |
| OCR | EasyOCR | Character recognition on plate crops |
| Database | SQLite + SQLAlchemy | Vehicle records and detection history |
| Frontend | HTML/CSS/JavaScript (Jinja2 template) | Live dashboard UI |
| ML runtime | PyTorch (CPU) | Required by YOLO and EasyOCR |

---

## 5. Project structure

```
plate-monitor-yolo/
├── app/
│   ├── main.py              # FastAPI app, routes
│   ├── camera.py            # Live capture, alerts, video stream
│   ├── plate_service.py     # YOLO + OCR logic
│   ├── plate_match.py       # Fuzzy database matching
│   ├── database.py          # DB init and demo seed data
│   ├── models.py            # SQLAlchemy models
│   ├── config.py            # Environment-based settings
│   └── templates/
│       └── index.html       # Web dashboard
├── models/
│   └── license_plate.pt     # Downloaded YOLO weights
├── scripts/
│   ├── setup_windows.ps1    # One-shot Windows setup
│   ├── run.ps1              # Start server
│   └── download_plate_model.py
├── requirements.txt
├── vehicle_watch.db         # Created at runtime
├── README.md
└── PROJECT_REPORT.md        # This document
```

---

## 6. Core features

### 6.1 Live video

- Streamed as MJPEG at `/video_feed`.
- Overlays show plate boxes, risk color, and matched plate number.
- Status banners when the camera or ML stack is unavailable.

### 6.2 Plate detection and OCR

- Configurable confidence thresholds (`PLATE_CONFIDENCE`, `OCR_CONFIDENCE`).
- Detection runs every N frames (`DETECTION_STRIDE`, default 5) to reduce CPU load.
- Image preprocessing (resize, threshold) improves OCR on small crops.
- **Multi-line plates** — OCR fragments sorted vertically and concatenated (e.g. `KHI` + `9876` → `KHI9876`).

### 6.3 Database matching

- **Exact match** on normalized plate strings.
- **Fuzzy match** (optional, default on) — tolerates small OCR errors and common character confusions (O/0, I/1, etc.).
- When a record is found, the **database plate** is shown as the primary result; OCR text appears as “Camera read: …” only if different.

### 6.4 Risk levels

| Level | Meaning | Example demo plate |
|-------|---------|-------------------|
| `clear` | In DB, no flags | `ABC123` |
| `previous_challan` | Unpaid/prior challans | `LEA1234` |
| `police_reported` | Police flag | `KHI9876` (also has challan in demo) |
| `police_and_challan` | Both flags | — |
| `unknown` | Not in database | Any other plate |

### 6.5 Web dashboard

- System health tiles (monitor, camera, YOLO, OCR).
- List of registered plates in the database.
- Scrollable detection log with owner, challan count, police flag, confidence, and timestamp.

### 6.6 API endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Dashboard HTML |
| `/video_feed` | GET | MJPEG live stream |
| `/api/status` | GET | JSON: health, plates, recent alerts |

---

## 7. Database design

### Table: `vehicle_records`

| Field | Type | Description |
|-------|------|-------------|
| `number_plate` | string (unique) | Normalized plate ID |
| `owner_name` | string | Owner name |
| `challan_count` | integer | Number of challans |
| `police_reported` | boolean | Police flag |
| `notes` | text | Free-text notes |

### Table: `detection_events`

Logs each detection: raw OCR text, normalized plate, confidence, risk level, match status, camera source, timestamp, and optional link to `vehicle_records`.

Demo data is seeded once on first run if the database is empty.

---

## 8. Configuration (environment variables)

| Variable | Default | Purpose |
|----------|---------|---------|
| `CAMERA_SOURCE` | `0` | Webcam index or RTSP URL |
| `YOLO_MODEL_PATH` | `models/license_plate.pt` | Detector weights |
| `DATABASE_PATH` | `vehicle_watch.db` | SQLite file |
| `PLATE_CONFIDENCE` | `0.35` | YOLO detection threshold |
| `OCR_CONFIDENCE` | `0.30` | Minimum OCR confidence |
| `DETECTION_STRIDE` | `5` | Run detection every N frames |
| `DUPLICATE_COOLDOWN_SECS` | `15` | Seconds between repeat alerts |
| `FUZZY_MATCH` | `1` | Enable fuzzy DB matching |
| `FUZZY_MAX_DISTANCE` | `2` | Max edit distance for fuzzy match |

---

## 9. Installation and running (Windows)

### Prerequisites

1. **Python 3.12** (recommended; avoid 3.14 for PyTorch compatibility).
2. **Microsoft Visual C++ 2015–2022 Redistributable (x64)** for PyTorch DLLs.

### Quick start

```powershell
cd C:\Users\Hamza\plate-monitor-yolo
powershell -ExecutionPolicy Bypass -File .\scripts\setup_windows.ps1
powershell -ExecutionPolicy Bypass -File .\scripts\run.ps1
```

Open: [http://127.0.0.1:8000](http://127.0.0.1:8000)

For stability during demos, run **without** `--reload`:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

---

## 10. Known limitations

1. **Demo data only** — Not connected to real challan or police systems.
2. **OCR accuracy** — Depends on lighting, angle, plate font, and motion blur; fuzzy matching mitigates but does not eliminate errors.
3. **YOLO model** — Public pre-trained model; may perform poorly on non-standard plates or regions not represented in training data.
4. **CPU inference** — Slow on low-end PCs; real-time performance improves with GPU (not configured by default).
5. **Single camera** — One `PlateMonitor` instance per app process.
6. **Webcam conflicts** — Other apps using the camera can cause OpenCV grab errors.
7. **Development reload** — `uvicorn --reload` can hang when the camera thread is active; prefer restart without reload for long sessions.

---

## 11. Issues encountered during development (resolved)

| Issue | Cause | Resolution |
|-------|-------|------------|
| Detection paused | PyTorch DLL / Python 3.14 | Python 3.12 venv + VC++ redistributable |
| Plate in DB but “unknown” | OCR misread vs exact match | Fuzzy matching + multi-line OCR merge |
| Wrong number in UI | Display showed OCR not DB plate | Show canonical DB plate when matched |
| `ERR_NETWORK_CHANGED` / page not loading | Stuck uvicorn reload + hung server | Kill process, restart without reload |
| Stacked plate `KHI` / `9876` | OCR read one line only | Top-to-bottom fragment combination |

---

## 12. Security and compliance notes

- Intended for **authorized local testing** only.
- Storing or querying real challan/police data may require legal approval and secure APIs.
- No authentication on the dashboard; do not expose port 8000 to the public internet without adding auth and HTTPS.
- Detection logs may contain personal data; handle according to local privacy laws.

---

## 13. Recommended future work

1. Integrate official vehicle/challan APIs (with proper credentials).
2. Add admin UI to register/edit/delete plates.
3. GPU support and optional ONNX runtime for faster inference.
4. Train or fine-tune YOLO on local plate styles (e.g. Pakistan format).
5. User login, role-based access, and audit trail.
6. Save snapshot images for flagged detections.
7. Manual plate search and reporting export (PDF/CSV).
8. Docker deployment and multi-camera support.

---

## 14. Conclusion

Vehicle Watch successfully demonstrates an end-to-end pipeline from live video to plate recognition to database-driven alerts in a browser dashboard. The project is functional as a **local proof-of-concept** for traffic monitoring, parking enforcement demos, or coursework.

Production use would require stronger models, official data integration, security hardening, and hardware suited to continuous video processing. The current codebase provides a clear foundation for those next steps.

---

## 15. References

- [Ultralytics YOLO](https://docs.ultralytics.com/)
- [EasyOCR](https://github.com/JaidedAI/EasyOCR)
- [FastAPI](https://fastapi.tiangolo.com/)
- Pre-trained weights: [Yolov11 License Plate Detection](https://github.com/morsetechlab/Yolov11-License-Plate-Detection) (public release)
