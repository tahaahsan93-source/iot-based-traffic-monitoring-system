from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent


def _resolve_model_path(value: str) -> Path:
    path = Path(value)
    if path.is_absolute():
        return path
    return BASE_DIR / path


@dataclass(slots=True)
class Settings:
    camera_source: str = os.getenv("CAMERA_SOURCE", "0")
    yolo_model_path: Path = _resolve_model_path(
        os.getenv("YOLO_MODEL_PATH", "models/license_plate.pt")
    )
    database_path: Path = BASE_DIR / os.getenv("DATABASE_PATH", "vehicle_watch.db")
    plate_confidence: float = float(os.getenv("PLATE_CONFIDENCE", "0.35"))
    ocr_confidence: float = float(os.getenv("OCR_CONFIDENCE", "0.30"))
    detection_stride: int = int(os.getenv("DETECTION_STRIDE", "5"))
    duplicate_cooldown_secs: int = int(os.getenv("DUPLICATE_COOLDOWN_SECS", "15"))
    fuzzy_match_enabled: bool = os.getenv("FUZZY_MATCH", "1").lower() in ("1", "true", "yes")
    fuzzy_max_distance: int = int(os.getenv("FUZZY_MAX_DISTANCE", "2"))
    jpeg_quality: int = int(os.getenv("JPEG_QUALITY", "85"))
    default_host: str = os.getenv("APP_HOST", "127.0.0.1")
    default_port: int = int(os.getenv("APP_PORT", "8000"))

    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.database_path.as_posix()}"

    def parsed_camera_source(self) -> int | str:
        if self.camera_source.isdigit():
            return int(self.camera_source)
        return self.camera_source


settings = Settings()
