from __future__ import annotations

import threading
import time
from collections import deque
from datetime import datetime

import cv2
import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.config import Settings
from app.models import DetectionEvent, VehicleRecord
from app.plate_match import find_best_plate_match
from app.plate_service import PlateDetection, PlateRecognizer


class PlateMonitor:
    def __init__(self, settings: Settings, session_factory: sessionmaker) -> None:
        self.settings = settings
        self.session_factory = session_factory
        self.recognizer = PlateRecognizer(settings)
        self.thread: threading.Thread | None = None
        self.stop_event = threading.Event()
        self.frame_lock = threading.Lock()
        self.status_lock = threading.Lock()
        self.latest_jpeg: bytes | None = None
        self.recent_alerts: deque[dict] = deque(maxlen=20)
        self.last_seen: dict[str, float] = {}
        self.running = False
        self.camera_connected = False

    def start(self) -> None:
        if self.thread and self.thread.is_alive():
            return

        self.stop_event.clear()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def stop(self) -> None:
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=2)

    def stream_frames(self):
        while True:
            frame = self.get_latest_frame()
            yield (
                b"--frame\r\n"
                b"Content-Type: image/jpeg\r\n\r\n" + frame + b"\r\n"
            )
            time.sleep(0.03)

    def get_latest_frame(self) -> bytes:
        with self.frame_lock:
            if self.latest_jpeg:
                return self.latest_jpeg
        return self._build_placeholder_frame()

    def get_status(self) -> dict:
        with self.status_lock:
            recent_alerts = list(self.recent_alerts)

        with self.session_factory() as session:
            registered_plates = list(
                session.execute(select(VehicleRecord.number_plate)).scalars().all()
            )

        return {
            "running": self.running,
            "camera_connected": self.camera_connected,
            "model_loaded": self.recognizer.model_loaded,
            "ocr_loaded": self.recognizer.ocr_loaded,
            "dependency_error": self.recognizer.dependency_error,
            "camera_source": str(self.settings.camera_source),
            "registered_plates": registered_plates,
            "recent_alerts": recent_alerts,
        }

    def _run(self) -> None:
        capture = None
        frame_index = 0
        self.running = True

        try:
            while not self.stop_event.is_set():
                if capture is None or not capture.isOpened():
                    capture = cv2.VideoCapture(self.settings.parsed_camera_source())
                    self.camera_connected = bool(capture and capture.isOpened())
                    if not self.camera_connected:
                        self._set_frame(self._build_status_image("Waiting for camera..."))
                        time.sleep(2)
                        continue

                success, frame = capture.read()
                if not success or frame is None:
                    self.camera_connected = False
                    capture.release()
                    capture = None
                    self._set_frame(self._build_status_image("Camera disconnected. Retrying..."))
                    time.sleep(1)
                    continue

                self.camera_connected = True
                frame_index += 1
                annotated = frame.copy()

                if frame_index % max(self.settings.detection_stride, 1) == 0:
                    detections = self.recognizer.detect(frame)
                    self._process_detections(annotated, detections)
                else:
                    self._draw_banner(annotated)

                self._set_frame(annotated)
        finally:
            self.running = False
            if capture is not None:
                capture.release()

    def _process_detections(self, frame, detections: list[PlateDetection]) -> None:
        self._draw_banner(frame)

        if not detections:
            cv2.putText(
                frame,
                "No plates detected",
                (20, 65),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (255, 255, 255),
                2,
            )
            return

        with self.session_factory() as session:
            for detection in detections:
                risk_level, record, matched_plate, match_note = self._lookup_record(
                    session, detection.normalized_plate
                )
                color = self._draw_detection(
                    frame, detection, risk_level, matched_plate=matched_plate
                )
                self._persist_event(session, detection, risk_level, record, matched_plate)
                self._remember_alert(
                    detection, risk_level, record, color, match_note, matched_plate
                )

            session.commit()

    def _lookup_record(
        self,
        session,
        normalized_plate: str,
    ) -> tuple[str, VehicleRecord | None, str | None, str]:
        registered = list(session.execute(select(VehicleRecord.number_plate)).scalars().all())
        matched_plate = normalized_plate
        match_note = ""

        plate_match = find_best_plate_match(
            normalized_plate,
            registered,
            max_distance=self.settings.fuzzy_max_distance if self.settings.fuzzy_match_enabled else 0,
        )
        if plate_match is not None:
            matched_plate = plate_match.record_plate
            if plate_match.match_type == "fuzzy":
                match_note = (
                    f"OCR read '{normalized_plate}' — matched database plate "
                    f"'{matched_plate}' (close match)."
                )

        record = session.execute(
            select(VehicleRecord).where(VehicleRecord.number_plate == matched_plate)
        ).scalar_one_or_none()
        if record is None:
            registered_text = ", ".join(registered) if registered else "(empty)"
            return (
                "unknown",
                None,
                None,
                f"OCR read '{normalized_plate}'. Not in database. Registered plates: {registered_text}",
            )
        if record.police_reported and record.challan_count > 0:
            return "police_and_challan", record, matched_plate, match_note
        if record.police_reported:
            return "police_reported", record, matched_plate, match_note
        if record.challan_count > 0:
            return "previous_challan", record, matched_plate, match_note
        return "clear", record, matched_plate, match_note

    def _persist_event(
        self,
        session,
        detection: PlateDetection,
        risk_level: str,
        record: VehicleRecord | None,
        matched_plate: str | None,
    ) -> None:
        session.add(
            DetectionEvent(
                number_plate_raw=detection.plate_text,
                number_plate_normalized=matched_plate or detection.normalized_plate,
                ocr_confidence=detection.ocr_confidence,
                matched_record=record is not None,
                risk_level=risk_level,
                camera_source=str(self.settings.camera_source),
                vehicle=record,
            )
        )

    def _remember_alert(
        self,
        detection: PlateDetection,
        risk_level: str,
        record: VehicleRecord | None,
        color: tuple[int, int, int],
        match_note: str = "",
        matched_plate: str | None = None,
    ) -> None:
        now = time.time()
        last_seen_at = self.last_seen.get(detection.normalized_plate)
        if last_seen_at and now - last_seen_at < self.settings.duplicate_cooldown_secs:
            return

        self.last_seen[detection.normalized_plate] = now
        notes = record.notes if record else match_note or "No matching record in the local database."
        if record and match_note:
            notes = f"{match_note} {record.notes}"

        alert = {
            "plate": detection.normalized_plate,
            "display_text": detection.plate_text,
            "matched_plate": matched_plate if record else None,
            "risk_level": risk_level,
            "owner_name": record.owner_name if record else "Not found",
            "challan_count": record.challan_count if record else 0,
            "police_reported": record.police_reported if record else False,
            "notes": notes,
            "ocr_confidence": round(detection.ocr_confidence, 2),
            "detected_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
            "color": color,
        }

        with self.status_lock:
            self.recent_alerts.appendleft(alert)

    def _draw_detection(
        self,
        frame,
        detection: PlateDetection,
        risk_level: str,
        matched_plate: str | None = None,
    ) -> tuple[int, int, int]:
        color_map = {
            "clear": (46, 204, 113),
            "previous_challan": (0, 215, 255),
            "police_reported": (0, 102, 255),
            "police_and_challan": (0, 0, 255),
            "unknown": (180, 180, 180),
        }
        color = color_map.get(risk_level, (255, 255, 255))
        plate_label = matched_plate or detection.normalized_plate
        if matched_plate and matched_plate != detection.normalized_plate:
            label = f"{detection.normalized_plate}->{plate_label} | {risk_level}"
        else:
            label = f"{plate_label} | {risk_level}"

        cv2.rectangle(frame, (detection.x1, detection.y1), (detection.x2, detection.y2), color, 2)
        cv2.rectangle(
            frame,
            (detection.x1, max(detection.y1 - 32, 0)),
            (min(detection.x1 + 320, frame.shape[1] - 1), detection.y1),
            color,
            -1,
        )
        cv2.putText(
            frame,
            label,
            (detection.x1 + 4, max(detection.y1 - 10, 20)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (0, 0, 0),
            2,
        )
        return color

    def _draw_banner(self, frame) -> None:
        message = "Plate monitor running"
        if self.recognizer.dependency_error:
            message = "Detection paused: runtime dependency issue"
        elif not self.recognizer.model_loaded:
            message = "Run 'py scripts/download_plate_model.py' to install a plate model"

        cv2.rectangle(frame, (0, 0), (frame.shape[1], 42), (25, 25, 25), -1)
        cv2.putText(
            frame,
            message,
            (16, 28),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.75,
            (255, 255, 255),
            2,
        )

    def _build_placeholder_frame(self) -> bytes:
        return self._encode_frame(self._build_status_image("Starting camera monitor..."))

    def _build_status_image(self, text: str):
        frame = np.zeros((480, 800, 3), dtype=np.uint8)
        frame[:] = (20, 20, 20)
        cv2.putText(
            frame,
            "Vehicle Watch Dashboard",
            (40, 140),
            cv2.FONT_HERSHEY_SIMPLEX,
            1.1,
            (255, 255, 255),
            2,
        )
        cv2.putText(
            frame,
            text,
            (40, 220),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.9,
            (0, 215, 255),
            2,
        )
        cv2.putText(
            frame,
            self.recognizer.status_message[:95],
            (40, 300),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (220, 220, 220),
            1,
        )
        return frame

    def _set_frame(self, frame) -> None:
        encoded = self._encode_frame(frame)
        with self.frame_lock:
            self.latest_jpeg = encoded

    def _encode_frame(self, frame) -> bytes:
        success, encoded = cv2.imencode(
            ".jpg",
            frame,
            [int(cv2.IMWRITE_JPEG_QUALITY), self.settings.jpeg_quality],
        )
        if not success:
            return b""
        return encoded.tobytes()
