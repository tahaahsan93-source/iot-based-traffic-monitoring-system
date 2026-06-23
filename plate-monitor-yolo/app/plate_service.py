from __future__ import annotations

import re
from dataclasses import dataclass

import cv2

from app.config import Settings


PLATE_PATTERN = re.compile(r"[^A-Z0-9]")


def _format_ml_runtime_error(exc: BaseException) -> str:
    message = str(exc)
    if "WinError 126" in message or "DLL load failed" in message:
        return (
            f"{message} "
            "(Install Microsoft Visual C++ 2015-2022 Redistributable x64; use Python 3.12 venv — see README.)"
        )
    return message


def normalize_plate(value: str) -> str:
    return PLATE_PATTERN.sub("", value.upper())


@dataclass(slots=True)
class PlateDetection:
    x1: int
    y1: int
    x2: int
    y2: int
    plate_text: str
    normalized_plate: str
    ocr_confidence: float


class PlateRecognizer:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.model = None
        self.reader = None
        self.model_loaded = False
        self.ocr_loaded = False
        self.dependency_error: str | None = None

        try:
            from ultralytics import YOLO

            if settings.yolo_model_path.exists():
                self.model = YOLO(str(settings.yolo_model_path))
                self.model_loaded = True
        except Exception as exc:  # pragma: no cover - dependency/runtime specific
            self.dependency_error = f"YOLO failed to load: {_format_ml_runtime_error(exc)}"

        try:
            import easyocr

            self.reader = easyocr.Reader(["en"], gpu=False)
            self.ocr_loaded = True
        except Exception as exc:  # pragma: no cover - dependency/runtime specific
            suffix = _format_ml_runtime_error(exc)
            if self.dependency_error:
                self.dependency_error += f" | OCR failed to load: {suffix}"
            else:
                self.dependency_error = f"OCR failed to load: {suffix}"

    def detect(self, frame) -> list[PlateDetection]:
        if self.model is None or self.reader is None:
            return []

        results = self.model.predict(
            source=frame,
            conf=self.settings.plate_confidence,
            verbose=False,
        )
        detections: list[PlateDetection] = []

        for result in results:
            boxes = getattr(result, "boxes", None)
            if boxes is None:
                continue

            for box in boxes:
                x1, y1, x2, y2 = [int(value) for value in box.xyxy[0].tolist()]
                crop = frame[max(y1, 0) : max(y2, 0), max(x1, 0) : max(x2, 0)]
                if crop.size == 0:
                    continue

                plate_text, ocr_confidence = self._read_text(crop)
                normalized_plate = normalize_plate(plate_text)
                if not normalized_plate or ocr_confidence < self.settings.ocr_confidence:
                    continue

                detections.append(
                    PlateDetection(
                        x1=x1,
                        y1=y1,
                        x2=x2,
                        y2=y2,
                        plate_text=plate_text,
                        normalized_plate=normalized_plate,
                        ocr_confidence=ocr_confidence,
                    )
                )

        return detections

    def _preprocess_plate_crop(self, crop):
        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
        height, width = gray.shape[:2]
        if width < 120:
            scale = 120 / max(width, 1)
            gray = cv2.resize(
                gray,
                None,
                fx=scale,
                fy=scale,
                interpolation=cv2.INTER_CUBIC,
            )
        gray = cv2.bilateralFilter(gray, 9, 75, 75)
        _, gray = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)

    def _bbox_center(self, bbox) -> tuple[float, float]:
        xs = [float(point[0]) for point in bbox]
        ys = [float(point[1]) for point in bbox]
        return sum(xs) / len(xs), sum(ys) / len(ys)

    def _combine_multiline_ocr(self, crop, results) -> tuple[str, float]:
        """Merge OCR boxes top-to-bottom (e.g. KHI over 9876) into one plate string."""
        fragments: list[tuple[float, float, str, str, float]] = []
        min_fragment_conf = max(self.settings.ocr_confidence * 0.5, 0.12)

        for bbox, text, confidence in results:
            normalized = normalize_plate(text)
            if not normalized or float(confidence) < min_fragment_conf:
                continue
            center_x, center_y = self._bbox_center(bbox)
            fragments.append((center_y, center_x, normalized, text.strip(), float(confidence)))

        if not fragments:
            return "", 0.0

        fragments.sort(key=lambda item: (item[0], item[1]))
        row_threshold = max(crop.shape[0] * 0.18, 12.0)

        rows: list[list[tuple[float, float, str, str, float]]] = []
        for fragment in fragments:
            if not rows:
                rows.append([fragment])
                continue
            last_row = rows[-1]
            last_row_y = sum(item[0] for item in last_row) / len(last_row)
            if abs(fragment[0] - last_row_y) <= row_threshold:
                last_row.append(fragment)
            else:
                rows.append([fragment])

        combined_parts: list[str] = []
        display_rows: list[str] = []
        confidences: list[float] = []

        for row in rows:
            row.sort(key=lambda item: item[1])
            combined_parts.extend(item[2] for item in row)
            display_rows.append(" ".join(item[3] for item in row if item[3]))
            confidences.extend(item[4] for item in row)

        combined = "".join(combined_parts)
        display_text = " / ".join(display_rows)
        avg_confidence = sum(confidences) / len(confidences)
        return display_text or combined, avg_confidence

    def _read_text(self, crop) -> tuple[str, float]:
        if self.reader is None:
            return "", 0.0

        processed = self._preprocess_plate_crop(crop)
        rgb_crop = cv2.cvtColor(processed, cv2.COLOR_BGR2RGB)
        results = self.reader.readtext(rgb_crop, detail=1)

        combined_text, combined_confidence = self._combine_multiline_ocr(crop, results)
        if len(normalize_plate(combined_text)) >= 5:
            return combined_text, combined_confidence

        # Fallback: single best line on raw crop (some fonts read better without thresholding).
        rgb_raw = cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)
        raw_results = self.reader.readtext(rgb_raw, detail=1)
        raw_combined, raw_confidence = self._combine_multiline_ocr(crop, raw_results)
        if len(normalize_plate(raw_combined)) >= len(normalize_plate(combined_text)):
            return raw_combined, raw_confidence

        return combined_text, combined_confidence

    @property
    def status_message(self) -> str:
        if self.dependency_error:
            return self.dependency_error
        if not self.model_loaded:
            return "Plate model not found. Run 'py scripts/download_plate_model.py'."
        if not self.ocr_loaded:
            return "OCR engine is unavailable."
        return "Plate detection ready."
