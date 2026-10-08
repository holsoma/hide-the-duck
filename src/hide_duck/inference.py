"""Detector-independent inference contract shared by local and cloud adapters."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict, dataclass
from typing import Protocol


@dataclass(frozen=True)
class BoundingBox:
    x_min: float
    y_min: float
    x_max: float
    y_max: float
    label: str
    confidence: float

    def __post_init__(self) -> None:
        if self.x_min > self.x_max or self.y_min > self.y_max:
            raise ValueError("Bounding-box minimum coordinates must not exceed maximums")
        if not 0 <= self.confidence <= 1:
            raise ValueError("Confidence must be between 0 and 1")


@dataclass(frozen=True)
class Timing:
    preprocessing_ms: float
    inference_ms: float
    postprocessing_ms: float


@dataclass(frozen=True)
class Prediction:
    model: str
    version: str
    image_width: int
    image_height: int
    boxes: Sequence[BoundingBox]
    timing: Timing

    def as_dict(self) -> dict[str, object]:
        return asdict(self)


class Detector(Protocol):
    """Contract implemented by each source, exported or remote detector."""

    def predict(self, image_bytes: bytes) -> Prediction:
        """Decode one JPEG or PNG and return pixel-coordinate detections."""


@dataclass(frozen=True)
class InferenceError:
    code: str
    message: str
