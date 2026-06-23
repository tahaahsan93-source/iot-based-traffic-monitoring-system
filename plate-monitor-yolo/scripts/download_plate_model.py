from __future__ import annotations

from pathlib import Path
from urllib.request import urlretrieve


MODEL_URL = (
    "https://github.com/morsetechlab/Yolov11-License-Plate-Detection/"
    "releases/download/v1.0.0/license-plate-finetune-v1n.pt"
)
BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_PATH = BASE_DIR / "models" / "license_plate.pt"


def main() -> None:
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)

    if MODEL_PATH.exists():
        print(f"Model already exists at: {MODEL_PATH}")
        return

    print(f"Downloading model to: {MODEL_PATH}")
    urlretrieve(MODEL_URL, MODEL_PATH)
    print("Download complete.")


if __name__ == "__main__":
    main()
