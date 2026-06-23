from __future__ import annotations

from dataclasses import dataclass

from app.plate_service import normalize_plate

# Common OCR confusions on plates (applied when comparing only).
_OCR_EQUIV = str.maketrans(
    {
        "O": "0",
        "0": "0",
        "I": "1",
        "1": "1",
        "L": "1",
        "B": "8",
        "8": "8",
        "S": "5",
        "5": "5",
        "Z": "2",
        "2": "2",
        "G": "6",
        "6": "6",
    }
)


@dataclass(slots=True)
class PlateMatchResult:
    record_plate: str
    distance: int
    match_type: str  # "exact" | "fuzzy"


def _ocr_key(value: str) -> str:
    normalized = normalize_plate(value)
    return normalized.translate(_OCR_EQUIV)


def _levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)

    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        curr = [i]
        for j, cb in enumerate(b, start=1):
            cost = 0 if ca == cb else 1
            curr.append(min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost))
        prev = curr
    return prev[-1]


def find_best_plate_match(
    ocr_plate: str,
    registered_plates: list[str],
    *,
    max_distance: int = 2,
) -> PlateMatchResult | None:
    if not ocr_plate or not registered_plates:
        return None

    normalized_ocr = normalize_plate(ocr_plate)
    ocr_key = _ocr_key(normalized_ocr)

    best: PlateMatchResult | None = None
    for plate in registered_plates:
        db_plate = normalize_plate(plate)
        if db_plate == normalized_ocr:
            return PlateMatchResult(record_plate=db_plate, distance=0, match_type="exact")

        db_key = _ocr_key(db_plate)
        distance = _levenshtein(ocr_key, db_key)
        if distance > max_distance:
            continue

        candidate = PlateMatchResult(
            record_plate=db_plate,
            distance=distance,
            match_type="fuzzy" if distance > 0 else "exact",
        )
        if best is None or distance < best.distance:
            best = candidate

    return best
