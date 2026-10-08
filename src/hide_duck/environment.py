"""Environment checks used before model feasibility work."""

from __future__ import annotations

import importlib.metadata
import importlib.util
import os
import platform
import sys
from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class EnvironmentReport:
    """Serializable snapshot of the local model-development environment."""

    python: str
    platform: str
    torch: str | None
    ultralytics: str | None
    wandb: str | None
    cuda_available: bool | None
    cuda_device: str | None
    wandb_entity_set: bool
    wandb_project: str

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _version(package: str) -> str | None:
    try:
        return importlib.metadata.version(package)
    except importlib.metadata.PackageNotFoundError:
        return None


def inspect_environment() -> EnvironmentReport:
    """Inspect optional dependencies without requiring them to be installed."""
    torch_version = _version("torch")
    cuda_available: bool | None = None
    cuda_device: str | None = None
    if torch_version and importlib.util.find_spec("torch"):
        import torch

        cuda_available = torch.cuda.is_available()
        if cuda_available:
            cuda_device = torch.cuda.get_device_name(0)

    wandb_entity = os.getenv("WANDB_ENTITY", "")
    return EnvironmentReport(
        python=sys.version.split()[0],
        platform=platform.platform(),
        torch=torch_version,
        ultralytics=_version("ultralytics"),
        wandb=_version("wandb"),
        cuda_available=cuda_available,
        cuda_device=cuda_device,
        wandb_entity_set=bool(wandb_entity and not wandb_entity.startswith("replace-with-")),
        wandb_project=os.getenv("WANDB_PROJECT", "hide-the-duck"),
    )
