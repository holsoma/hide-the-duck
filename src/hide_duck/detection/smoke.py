"""A small, explicit Ultralytics detector smoke test."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any


def run_smoke_test(
    image: Path,
    checkpoint: str,
    output_dir: Path,
    device: str | None = None,
) -> dict[str, Any]:
    """Run one prediction and return machine-readable feasibility evidence."""
    if not image.is_file():
        raise FileNotFoundError(f"Sample image does not exist: {image}")
    try:
        import torch
        import ultralytics
        from ultralytics import YOLO
    except ImportError as error:
        raise RuntimeError(
            "Detector dependencies are missing. Install requirements/training.txt after "
            "installing the correct PyTorch build for this machine."
        ) from error

    output_dir.mkdir(parents=True, exist_ok=True)
    model = YOLO(checkpoint)
    started = time.perf_counter()
    results = model.predict(source=str(image), device=device, verbose=False)
    elapsed_ms = (time.perf_counter() - started) * 1000
    first = results[0]
    first.save(filename=str(output_dir / "prediction.jpg"))

    report = {
        "checkpoint": checkpoint,
        "image": str(image.resolve()),
        "device_requested": device or "auto",
        "device_available": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu",
        "elapsed_ms_including_initialisation": round(elapsed_ms, 2),
        "detections": len(first.boxes),
        "torch_version": torch.__version__,
        "ultralytics_version": ultralytics.__version__,
        "licence_review": "REQUIRED before checkpoint adoption",
    }
    (output_dir / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--checkpoint", default="yolo11n.pt")
    parser.add_argument("--device", default=None)
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/smoke/detector"))
    args = parser.parse_args()
    print(json.dumps(run_smoke_test(args.image, args.checkpoint, args.output_dir, args.device), indent=2))


if __name__ == "__main__":
    main()
