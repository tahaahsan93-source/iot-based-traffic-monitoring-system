from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.templating import Jinja2Templates

from app.camera import PlateMonitor
from app.config import settings
from app.database import SessionLocal, init_db


templates = Jinja2Templates(directory="app/templates")
monitor = PlateMonitor(settings=settings, session_factory=SessionLocal)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    monitor.start()
    try:
        yield
    finally:
        monitor.stop()


app = FastAPI(
    title="Vehicle Watch Dashboard",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "request": request,
            "camera_source": settings.camera_source,
            "model_path": str(settings.yolo_model_path),
        },
    )


@app.get("/video_feed")
async def video_feed():
    return StreamingResponse(
        monitor.stream_frames(),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


@app.get("/api/status", response_class=JSONResponse)
async def api_status():
    return JSONResponse(monitor.get_status())
