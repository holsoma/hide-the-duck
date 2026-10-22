"""Local JPEG/PNG inference using a trained, single-class duck checkpoint.

Importing this module does not import PyTorch, Pillow or Ultralytics. The adapter
does not download checkpoints or write uploaded images. CLI output is explicit.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import re
import threading
import time
import warnings
from pathlib import Path
from typing import Any

from hide_duck.inference import BoundingBox, Prediction, Timing

MAX_IMAGE_BYTES = 16 * 1024 * 1024
MAX_IMAGE_PIXELS = 24_000_000
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png"}


def select_device(requested: str = "auto") -> str:
    """Choose CUDA, then Apple MPS, then CPU; fail for unavailable explicit devices."""
    if not isinstance(requested, str):
        raise ValueError(  # noqa: TRY004 - configuration errors have one public error type
            "Device must be auto, cpu, mps or a CUDA device number"
        )
    requested = requested.strip().lower()
    if not re.fullmatch(r"auto|cpu|mps|cuda(?::\d+)?|\d+", requested):
        raise ValueError("Device must be auto, cpu, mps or a CUDA device number")
    if requested == "cpu":
        return "cpu"
    try:
        import torch
    except ImportError as error:
        raise RuntimeError(
            "PyTorch is missing. Install the training requirements for this machine."
        ) from error
    mps_backend = getattr(torch.backends, "mps", None)
    mps_available = mps_backend is not None and mps_backend.is_available()
    cuda_available = torch.cuda.is_available()
    if requested == "auto":
        if cuda_available:
            return "0"
        return "mps" if mps_available else "cpu"
    if requested == "mps":
        if not mps_available:
            raise ValueError("Apple MPS is unavailable. Use --device cpu on this machine.")
        return "mps"
    index = int(requested.removeprefix("cuda:") if requested != "cuda" else "0")
    if not cuda_available or index >= torch.cuda.device_count():
        raise ValueError(f"CUDA device {index} is unavailable. Use --device cpu.")
    return str(index)


def _unit_interval(value: float, label: str) -> float:
    if isinstance(value, bool):
        raise ValueError(  # noqa: TRY004 - configuration errors have one public error type
            f"{label} must be a finite number between 0 and 1"
        )
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError(f"{label} must be a finite number between 0 and 1") from error
    if not math.isfinite(result) or not 0 <= result <= 1:
        raise ValueError(f"{label} must be a finite number between 0 and 1")
    return result


def _decode_image(image_bytes: bytes) -> Any:
    if not isinstance(image_bytes, bytes) or not image_bytes:
        raise ValueError("Supply non-empty JPEG or PNG image bytes")
    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise ValueError("Images must be no larger than 16 MiB")
    try:
        from PIL import Image, ImageOps, UnidentifiedImageError
    except ImportError as error:
        raise RuntimeError("Pillow is missing. Install the training requirements.") from error
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(image_bytes)) as original:
                if original.format not in {"JPEG", "PNG"}:
                    raise ValueError("Only JPEG and PNG photographs are supported")
                if original.width * original.height > MAX_IMAGE_PIXELS:
                    raise ValueError("Images must contain no more than 24 million pixels")
                if getattr(original, "n_frames", 1) != 1:
                    raise ValueError("Supply a still image, rather than an animated PNG")
                original.load()
                image = ImageOps.exif_transpose(original).convert("RGB")
                image.info.clear()
                return image
    except (
        UnidentifiedImageError,
        OSError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ) as error:
        raise ValueError("The image could not be decoded as a complete JPEG or PNG") from error


def _load_model(checkpoint: Path) -> Any:
    try:
        from ultralytics import YOLO
    except ImportError as error:
        raise RuntimeError(
            "Ultralytics is missing. Install requirements/training.txt after installing "
            "the correct PyTorch build for this machine."
        ) from error
    return YOLO(str(checkpoint))


def _finite_number(value: Any, label: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as error:
        raise RuntimeError(f"The detector returned an invalid {label}") from error
    if not math.isfinite(number):
        raise RuntimeError(f"The detector returned a non-finite {label}")
    return number


def _tensor_list(value: Any) -> list[Any]:
    return value.detach().cpu().tolist()


class UltralyticsDuckDetector:
    """Adapter for a local checkpoint whose only class is ``0: duck``.

    Timing contains image decoding plus the model's reported preprocessing,
    inference and postprocessing durations. It is not an end-to-end latency
    benchmark and excludes checkpoint loading, queueing and PNG rendering.
    """

    def __init__(
        self,
        checkpoint: Path,
        device: str = "auto",
        confidence: float = 0.25,
        iou: float = 0.7,
        image_size: int = 640,
    ) -> None:
        self.confidence = _unit_interval(confidence, "Confidence")
        self.iou = _unit_interval(iou, "IoU")
        if isinstance(image_size, bool) or not isinstance(image_size, int):
            raise ValueError(  # noqa: TRY004 - configuration errors have one public error type
                "Image size must be an integer between 32 and 4096"
            )
        if not 32 <= image_size <= 4096:
            raise ValueError("Image size must be an integer between 32 and 4096")
        self.image_size = image_size
        self.checkpoint = Path(checkpoint).expanduser().resolve()
        if not self.checkpoint.is_file():
            raise FileNotFoundError(f"Trained duck checkpoint does not exist: {self.checkpoint}")
        if self.checkpoint.suffix.lower() != ".pt":
            raise ValueError("Supply the trained Ultralytics best.pt checkpoint")
        digest = hashlib.sha256()
        with self.checkpoint.open("rb") as checkpoint_file:
            for chunk in iter(lambda: checkpoint_file.read(1024 * 1024), b""):
                digest.update(chunk)
        self.version = f"sha256:{digest.hexdigest()}"
        self.device = select_device(device)
        self._model = _load_model(self.checkpoint)
        if self._model.names != {0: "duck"} or self._model.task != "detect":
            raise ValueError(
                "The checkpoint must be a detection model with exactly {0: 'duck'}. "
                "A generic COCO checkpoint cannot serve as the trained duck detector."
            )
        self._lock = threading.Lock()

    def predict(self, image_bytes: bytes, *, confidence: float | None = None) -> Prediction:
        """Predict with an optional threshold for this image, preserving the default."""
        selected_confidence = (
            self.confidence if confidence is None else _unit_interval(confidence, "Confidence")
        )
        started = time.perf_counter()
        image = _decode_image(image_bytes)
        decoding_ms = (time.perf_counter() - started) * 1000
        width, height = image.size
        with self._lock:
            results = self._model.predict(
                source=image,
                device=self.device,
                conf=selected_confidence,
                iou=self.iou,
                imgsz=self.image_size,
                save=False,
                save_txt=False,
                save_conf=False,
                show=False,
                verbose=False,
                stream=False,
                augment=False,
            )
            if len(results) != 1:
                raise RuntimeError("The detector must return exactly one image result")
            result = results[0]
            if tuple(result.orig_shape) != (height, width):
                raise RuntimeError("The detector returned dimensions that do not match the image")
            conversion_started = time.perf_counter()
            boxes = self._convert_boxes(result.boxes, width, height, confidence=selected_confidence)
            conversion_ms = (time.perf_counter() - conversion_started) * 1000
            speed = result.speed
            durations = [
                _finite_number(speed.get(key), f"{key} duration")
                for key in ("preprocess", "inference", "postprocess")
            ]
            if any(duration < 0 for duration in durations):
                raise RuntimeError("The detector returned a negative processing duration")
        return Prediction(
            model="Ultralytics YOLO duck detector",
            version=self.version,
            image_width=width,
            image_height=height,
            boxes=boxes,
            timing=Timing(
                preprocessing_ms=decoding_ms + durations[0],
                inference_ms=durations[1],
                postprocessing_ms=conversion_ms + durations[2],
            ),
        )

    def _convert_boxes(
        self, result_boxes: Any, width: int, height: int, *, confidence: float
    ) -> list[BoundingBox]:
        if result_boxes is None:
            raise RuntimeError("The detector did not return a detection-box result")
        coordinates = _tensor_list(result_boxes.xyxy)
        confidences = _tensor_list(result_boxes.conf)
        classes = _tensor_list(result_boxes.cls)
        if not len(coordinates) == len(confidences) == len(classes):
            raise RuntimeError("The detector returned inconsistent box data")
        boxes = []
        for row, raw_confidence, raw_class in zip(coordinates, confidences, classes):
            if _finite_number(raw_class, "class identifier") != 0:
                raise RuntimeError("The duck detector returned a class other than 0: duck")
            box_confidence = _finite_number(raw_confidence, "confidence")
            if not 0 <= box_confidence <= 1:
                raise RuntimeError("The detector returned a confidence outside 0 to 1")
            if len(row) != 4:
                raise RuntimeError("The detector returned a box without four coordinates")
            x1, y1, x2, y2 = [_finite_number(value, "box coordinate") for value in row]
            if x1 >= x2 or y1 >= y2:
                raise RuntimeError("The detector returned an empty or reversed box")
            x1, x2 = max(0.0, min(width, x1)), max(0.0, min(width, x2))
            y1, y2 = max(0.0, min(height, y1)), max(0.0, min(height, y2))
            if x1 >= x2 or y1 >= y2:
                raise RuntimeError("The detector returned a box outside the image")
            if box_confidence >= confidence:
                boxes.append(BoundingBox(x1, y1, x2, y2, "duck", box_confidence))
        return boxes


def render_prediction(image_bytes: bytes, prediction: Prediction) -> bytes:
    """Render the same oriented pixels used by the detector to an in-memory PNG."""
    image = _decode_image(image_bytes)
    if image.size != (prediction.image_width, prediction.image_height):
        raise ValueError("Prediction dimensions do not match the oriented photograph")
    from PIL import ImageDraw

    drawing = ImageDraw.Draw(image)
    line_width = max(2, round(min(image.size) / 200))
    for box in prediction.boxes:
        coordinates = (box.x_min, box.y_min, box.x_max, box.y_max)
        if not all(math.isfinite(value) for value in (*coordinates, box.confidence)):
            raise ValueError("Prediction contains non-finite box values")
        if not (
            0 <= box.x_min < box.x_max <= image.width
            and 0 <= box.y_min < box.y_max <= image.height
            and 0 <= box.confidence <= 1
            and box.label == "duck"
        ):
            raise ValueError("Prediction contains an invalid duck box")
        drawing.rectangle(coordinates, outline="#d4f57a", width=line_width)
        text = f"duck {box.confidence:.2f}"
        text_box = drawing.textbbox((0, 0), text)
        text_width = text_box[2] - text_box[0]
        text_height = text_box[3] - text_box[1]
        left = max(0, min(box.x_min, image.width - text_width - 8))
        top = max(0, box.y_min - text_height - 8)
        drawing.rectangle((left, top, left + text_width + 8, top + text_height + 8), fill="#14352b")
        drawing.text((left + 4, top + 4 - text_box[1]), text, fill="#d4f57a")
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def _source_images(source: Path) -> list[Path]:
    source = source.expanduser().resolve()
    if source.is_file() and source.suffix.lower() in IMAGE_SUFFIXES:
        return [source]
    if source.is_dir():
        images = sorted(
            (
                path
                for path in source.iterdir()
                if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
            ),
            key=lambda path: path.name.casefold(),
        )
        if images:
            return images
    raise ValueError("Source must be a local JPEG/PNG or a folder containing JPEG/PNG images")


def run_predictions(
    checkpoint: Path,
    source: Path,
    output: Path,
    *,
    device: str = "auto",
    confidence: float = 0.25,
    iou: float = 0.7,
    image_size: int = 640,
) -> dict[str, object]:
    """Write annotated PNG and JSON files for explicitly selected local photographs."""
    images = _source_images(source)
    output = output.expanduser().resolve()
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError("Prediction output must be a new or empty folder")
    detector = UltralyticsDuckDetector(checkpoint, device, confidence, iou, image_size)
    output.mkdir(parents=True, exist_ok=True)
    completed = []
    for image_path in images:
        if image_path.stat().st_size > MAX_IMAGE_BYTES:
            raise ValueError(f"Image exceeds 16 MiB: {image_path.name}")
        image_bytes = image_path.read_bytes()
        prediction = detector.predict(image_bytes)
        # Include source filename as well as contents, so equal stems and exact
        # duplicate images cannot overwrite one another within a batch.
        identity = hashlib.sha256(image_path.name.encode("utf-8") + b"\0" + image_bytes).hexdigest()
        stem = re.sub(r"[^A-Za-z0-9_-]+", "_", image_path.stem).strip("_")[:64] or "image"
        filename = f"{stem}_{identity[:20]}"
        png_path = output / f"{filename}.png"
        json_path = output / f"{filename}.json"
        if png_path.exists() or json_path.exists():
            raise ValueError("Prediction filenames collided; no files were overwritten")
        png_path.write_bytes(render_prediction(image_bytes, prediction))
        report = prediction.as_dict()
        report["source_filename"] = image_path.name
        report["source_sha256"] = hashlib.sha256(image_bytes).hexdigest()
        report["device"] = detector.device
        report["settings"] = {"confidence": confidence, "iou": iou, "image_size": image_size}
        report["timing_note"] = (
            "Image decoding plus model preprocessing, inference and postprocessing; "
            "excludes checkpoint loading, queueing and PNG rendering."
        )
        json_path.write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
        completed.append(
            {
                "source": image_path.name,
                "image": png_path.name,
                "prediction": json_path.name,
                "detections": len(prediction.boxes),
            }
        )
    return {
        "model_version": detector.version,
        "device": detector.device,
        "output": str(output),
        "images": completed,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkpoint", type=Path, help="Local trained best.pt duck checkpoint")
    parser.add_argument("source", type=Path, help="Local JPEG/PNG or folder of images")
    parser.add_argument("--output", type=Path, required=True, help="New or empty output folder")
    parser.add_argument("--device", default="auto", help="auto, mps, cpu or CUDA device number")
    parser.add_argument("--conf", type=float, default=0.25, help="Minimum duck confidence")
    parser.add_argument("--iou", type=float, default=0.7, help="Overlap suppression threshold")
    parser.add_argument("--imgsz", type=int, default=640, help="Model input image size")
    args = parser.parse_args()
    try:
        report = run_predictions(
            args.checkpoint,
            args.source,
            args.output,
            device=args.device,
            confidence=args.conf,
            iou=args.iou,
            image_size=args.imgsz,
        )
    except (ValueError, FileNotFoundError, RuntimeError) as error:
        parser.exit(1, f"Prediction failed: {error}\n")
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
