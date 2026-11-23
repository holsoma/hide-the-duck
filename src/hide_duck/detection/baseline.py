"""Train and validate the reviewed real-only rubber-duck baseline."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import logging
import os
import platform
import re
import subprocess
import sys
import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from hide_duck.tracking.wandb import WandbStartError

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CONFIG = ROOT / "configs" / "baseline.yaml"
METRIC_NOTE = (
    "Metrics use Ultralytics' native detector evaluation. AP uses a confidence sweep. "
    "Precision and recall use the library-selected operating "
    "point on validation data; they are not measured at the deployed confidence threshold. "
    "No held-out test split is supplied to training or routine validation."
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, indent=2, default=str, allow_nan=False) + "\n", "utf-8")


def _hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_torch() -> Any:
    try:
        import torch
    except ImportError as error:
        raise RuntimeError(
            "PyTorch is missing. Install requirements/training.txt in your virtual environment."
        ) from error
    return torch


def select_device(requested: str = "auto", torch_module: Any = None) -> str:
    """Prefer CUDA, then Apple Silicon MPS, then CPU; reject unavailable requests."""
    torch_module = torch_module or _load_torch()
    cuda_available = bool(torch_module.cuda.is_available())
    mps_backend = getattr(getattr(torch_module, "backends", None), "mps", None)
    mps_available = bool(mps_backend and mps_backend.is_available())
    requested = str(requested).lower()
    if requested == "auto":
        return "0" if cuda_available else "mps" if mps_available else "cpu"
    if requested == "cpu":
        return requested
    if requested == "mps":
        if not mps_available:
            raise ValueError("MPS is unavailable in this PyTorch installation. Use --device cpu.")
        return requested
    if requested.startswith("cuda:"):
        requested = requested.removeprefix("cuda:")
    if (requested.isdigit() and cuda_available
            and int(requested) < torch_module.cuda.device_count()):
        return requested
    raise ValueError(f"Requested device {requested!r} is unavailable. Use auto, cpu, mps or 0.")


def _load_config(path: Path | None) -> dict[str, Any]:
    path = (path or DEFAULT_CONFIG).expanduser().resolve()
    with path.open(encoding="utf-8") as stream:
        config = yaml.safe_load(stream)
    if not isinstance(config, dict):
        raise TypeError("Baseline configuration must be a YAML mapping.")
    for section in ("experiment", "model", "training", "validation"):
        if not isinstance(config.get(section), dict):
            raise TypeError(f"Baseline configuration needs the {section!r} section.")
    if config.get("data", {}).get("synthetic_sampling_ratio", 0) != 0:
        raise ValueError("The baseline must use real data only: synthetic_sampling_ratio = 0.")
    if config.get("tracking", {}).get("mode", "disabled") not in {"disabled", "online", "offline"}:
        raise ValueError("tracking.mode must be disabled, online or offline.")
    config["source_config"] = str(path)
    return config


def _positive_int(value: Any, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{name} must be a positive integer.")
    return value


def _training_arguments(config: dict[str, Any], selected_device: str) -> dict[str, Any]:
    training = config["training"]
    workers = training["workers"]
    if isinstance(workers, bool) or not isinstance(workers, int) or workers < 0:
        raise ValueError("workers must be a non-negative integer.")
    if training["optimiser"] != "AdamW":
        raise ValueError("This baseline uses the explicit AdamW optimiser.")
    lr0 = float(training["learning_rate"])
    if not 0 < lr0 < 1:
        raise ValueError("learning_rate must be between 0 and 1.")
    augmentation = training.get("ordinary_augmentation", {})
    allowed = {
        "hsv_h", "hsv_s", "hsv_v", "degrees", "translate", "scale", "shear",
        "perspective", "flipud", "fliplr", "mosaic", "mixup", "copy_paste", "close_mosaic",
    }
    if not isinstance(augmentation, dict) or set(augmentation) - allowed:
        raise ValueError("ordinary_augmentation contains unsupported settings.")
    validation = config["validation"]
    return {
        "epochs": _positive_int(training["epochs"], "epochs"),
        "patience": _positive_int(training["patience"], "patience"),
        "batch": _positive_int(training["batch_size"], "batch_size"),
        "imgsz": _positive_int(config["model"]["image_size"], "image_size"),
        "workers": workers,
        "device": selected_device,
        "optimizer": "AdamW",
        "lr0": lr0,
        "lrf": float(training["final_learning_rate_fraction"]),
        "weight_decay": float(training["weight_decay"]),
        "warmup_epochs": float(training["warmup_epochs"]),
        "warmup_bias_lr": float(training["warmup_bias_learning_rate"]),
        "seed": int(config["experiment"]["seed"]),
        "deterministic": bool(training["deterministic"]),
        "amp": bool(training["amp"]),
        "cache": False,
        "cos_lr": False,
        "pretrained": True,
        "single_cls": False,
        "val": True,
        "split": "val",
        "plots": True,
        "save": True,
        "resume": False,
        "conf": float(validation["confidence_floor"]),
        "iou": float(validation["nms_iou"]),
        "max_det": _positive_int(validation["max_detections"], "max_detections"),
        **augmentation,
    }


def _audit_dataset(data: Path, reviews: Path | None, validator: Callable | None) -> dict:
    if validator is None:
        from hide_duck.data.dataset import validate_dataset

        validator = validate_dataset
    # This must run before importing Ultralytics, fetching weights or creating a run.
    report = validator(
        data.expanduser().resolve(), reviews=reviews, require_review=True, require_real=True
    )
    for split in ("train", "val"):
        if report.get("counts", {}).get(split, {}).get("images", 0) < 1:
            raise ValueError(f"Reviewed real-only dataset needs non-empty {split} images.")
        if report["counts"][split].get("objects", 0) < 1:
            raise ValueError(f"The {split} split needs at least one labelled duck.")
    return report


def _new_run(output: Path, name: str) -> Path:
    output = output.expanduser().resolve()
    output.mkdir(parents=True, exist_ok=True)
    name = re.sub(r"[^a-zA-Z0-9_-]+", "-", str(name)).strip("-") or "baseline"
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run = output / f"{name}-{timestamp}-{uuid.uuid4().hex[:8]}"
    run.mkdir(exist_ok=False)
    return run


def _train_val_yaml(run: Path, audit: dict) -> Path:
    """Write an absolute, run-owned data file without a test key or download hook."""
    split_paths = audit.get("split_paths", {})
    dataset_root = Path(audit["dataset_root"]).resolve()
    config = {
        "path": str(dataset_root),
        "train": str(Path(split_paths.get("train", dataset_root / "images/train")).resolve()),
        "val": str(Path(split_paths.get("val", dataset_root / "images/val")).resolve()),
        "names": {0: "duck"},
    }
    path = run / "data.train-val.yaml"
    path.write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
    return path


def _capture_environment(run: Path, torch_module: Any, selected_device: str) -> dict:
    versions = {}
    for package in ("hide-the-duck", "torch", "torchvision", "ultralytics", "numpy", "PyYAML", "wandb"):
        try:
            versions[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            versions[package] = None
    try:
        freeze = subprocess.run(
            [sys.executable, "-m", "pip", "freeze"], capture_output=True, text=True,
            check=True, timeout=30,
        ).stdout
    except (OSError, subprocess.SubprocessError) as error:
        freeze = f"# pip freeze unavailable: {type(error).__name__}\n"
    (run / "requirements-freeze.txt").write_text(freeze, encoding="utf-8")
    git = {}
    for key, arguments in (
        ("commit", ["rev-parse", "HEAD"]),
        ("branch", ["rev-parse", "--abbrev-ref", "HEAD"]),
        ("working_tree", ["status", "--porcelain"]),
    ):
        try:
            git[key] = subprocess.run(
                ["git", "-C", str(ROOT), *arguments], capture_output=True, text=True,
                check=True, timeout=5,
            ).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            git[key] = None
    hardware = {
        "selected_device": selected_device,
        "platform": platform.platform(),
        "machine": platform.machine(),
        "python": platform.python_version(),
        "torch_version": str(torch_module.__version__),
        "cuda_available": bool(torch_module.cuda.is_available()),
    }
    if selected_device.isdigit():
        hardware["cuda_name"] = torch_module.cuda.get_device_name(int(selected_device))
    mps_backend = getattr(getattr(torch_module, "backends", None), "mps", None)
    hardware["mps_available"] = bool(mps_backend and mps_backend.is_available())
    return {"versions": versions, "git": git, "hardware": hardware}


def _model_factory(run: Path) -> Callable:
    # Keep logging configuration in this run, rather than the user's global settings.
    config_dir = run / "ultralytics-config"
    config_dir.mkdir(exist_ok=True)
    os.environ["YOLO_CONFIG_DIR"] = str(config_dir)
    os.environ["YOLO_OFFLINE"] = "true"
    os.environ["YOLO_AUTOINSTALL"] = "false"
    os.environ["ULTRALYTICS_API_KEY"] = ""
    try:
        from ultralytics import YOLO, settings
    except ImportError as error:
        raise RuntimeError("Install requirements/training.txt to train the detector.") from error
    # Also isolates settings when a notebook has already imported Ultralytics.
    settings.file = config_dir / "settings.json"
    flags = {
        "sync", "wandb", "clearml", "comet", "dvc", "mlflow", "raytune",
        "tensorboard", "hub", "neptune", "vscode_msg", "openvino_msg",
    }
    values = {key: False for key in flags if key in settings}
    values.update({key: "" for key in ("api_key", "openai_api_key") if key in settings})
    settings.update(values)
    return YOLO


def _tracking_options(effective: dict, mode: str | None, project: str | None,
                      entity: str | None, job_type: str) -> dict:
    options = effective.setdefault("tracking", {})
    options["mode"] = mode if mode is not None else options.get("mode", "disabled")
    if options["mode"] not in {"disabled", "online", "offline"}:
        raise ValueError("tracking.mode must be disabled, online or offline.")
    if options["mode"] != "disabled":
        from hide_duck.config import load_environment

        load_environment()
        options["project"] = project or os.getenv("WANDB_PROJECT") or options.get("project") or "hide-the-duck"
        options["entity"] = entity or os.getenv("WANDB_ENTITY") or options.get("entity") or None
        if options["entity"] and options["entity"].startswith("replace-with-"):
            raise ValueError("Set WANDB_ENTITY in .env, remove its placeholder, or pass --wandb-entity.")
        tags = options.get("tags", [])
        if not isinstance(tags, list) or any(not isinstance(tag, str) for tag in tags):
            raise ValueError("W&B tags must be a list of strings.")
        options["tags"] = tags
        options["job_type"] = job_type
    return options


def _start_tracking(run: Path, effective: dict, audit: dict, report: dict):
    if effective["tracking"]["mode"] == "disabled":
        return None
    from hide_duck.tracking.wandb import WandbTracker

    return WandbTracker(run, effective["tracking"], effective, audit, report)


def _checkpoint(value: str | Path, output: Path) -> str:
    value = str(value)
    path = Path(value).expanduser()
    if path.is_file():
        if path.suffix.lower() != ".pt":
            raise ValueError("Starting checkpoint must be a local .pt file.")
        return str(path.resolve())
    if value == "yolo11n.pt":
        cache = output.expanduser().resolve() / "pretrained"
        cache.mkdir(parents=True, exist_ok=True)
        # Only this known generic pretrained asset may be fetched on first use.
        return str(cache / "yolo11n.pt")
    raise FileNotFoundError(f"Checkpoint does not exist: {value}")


def _metrics(results: Any) -> dict[str, float]:
    box = results.box
    return {
        "precision": float(box.mp),
        "recall": float(box.mr),
        "map50": float(box.map50),
        "map50_95": float(box.map),
    }


def _validate_model(
    model: Any, run: Path, data_yaml: Path, arguments: dict, checkpoint: Path
) -> dict:
    names = getattr(model, "names", {})
    if getattr(model, "task", None) != "detect":
        raise ValueError("Checkpoint must be an object detection model with task='detect'.")
    if names not in ({0: "duck"}, {"0": "duck"}, ["duck"]):
        raise ValueError("Checkpoint must have exactly one class: class 0 named duck.")
    selected = {key: arguments[key] for key in (
        "imgsz", "batch", "workers", "device", "conf", "iou", "max_det",
    )}
    results = model.val(
        data=str(data_yaml), split="val", project=str(run), name="validation",
        # COCO JSON export also triggers an optional faster-coco-eval dependency.
        # Our duck baseline uses native metrics and writes its own validation.json.
        exist_ok=False, plots=True, save_json=False, half=False, **selected,
    )
    report = {
        "split": "val",
        "checkpoint": str(checkpoint),
        "checkpoint_sha256": _hash_file(checkpoint),
        "metrics": _metrics(results),
        "metric_backend": "ultralytics-native",
        "coco_json_evaluation": False,
        "metric_interpretation": METRIC_NOTE,
        "validation_arguments": {**selected, "save_json": False},
        "completed_at": _utc_now(),
    }
    _write_json(run / "validation.json", report)
    return report


def train_baseline(
    data: Path, *, reviews: Path | None = None, config: Path | None = None,
    device: str | None = None, epochs: int | None = None, batch: int | None = None,
    imgsz: int | None = None, output: Path = Path("outputs/baseline"),
    checkpoint: str | Path | None = None, model_factory: Callable | None = None,
    dataset_validator: Callable | None = None, torch_module: Any = None,
    tracking: str | None = None, wandb_project: str | None = None,
    wandb_entity: str | None = None, allow_local_tracking_fallback: bool = False,
) -> dict:
    """Audit data, fine-tune a generic pretrained detector, then validate best.pt."""
    audit = _audit_dataset(Path(data), reviews, dataset_validator)
    effective = _load_config(config)
    options = _tracking_options(effective, tracking, wandb_project, wandb_entity, "baseline")
    for key, value in (("epochs", epochs), ("batch_size", batch), ("device", device)):
        if value is not None:
            effective["training"][key] = value
    if imgsz is not None:
        effective["model"]["image_size"] = imgsz
    if checkpoint is not None:
        effective["model"]["starting_checkpoint"] = str(checkpoint)
    torch_module = torch_module or _load_torch()
    selected_device = select_device(effective["training"]["device"], torch_module)
    arguments = _training_arguments(effective, selected_device)
    checkpoint_source = _checkpoint(effective["model"]["starting_checkpoint"], Path(output))
    run = _new_run(Path(output), effective["experiment"]["name"])
    data_yaml = _train_val_yaml(run, audit)
    _write_json(run / "dataset-audit.json", audit)
    effective["resolved_training_arguments"] = arguments
    (run / "effective-config.yaml").write_text(
        yaml.safe_dump(effective, sort_keys=False), encoding="utf-8"
    )
    report = {
        "status": "initialising", "stage": "baseline-real-only", "run_dir": str(run),
        "started_at": _utc_now(), "class_names": {"0": "duck"},
        "dataset_fingerprint": audit["dataset_fingerprint"],
        "dataset_manifest_sha256": audit.get("dataset_manifest_sha256"),
        "review_fingerprint": audit.get("review_fingerprint"),
        "review_manifest_sha256": audit.get("review_manifest_sha256"),
        "source_dataset_yaml": str(Path(data).resolve()),
        "run_dataset_yaml": str(data_yaml), "test_split_used": False,
        "starting_checkpoint_requested": effective["model"]["starting_checkpoint"],
        "starting_checkpoint": checkpoint_source,
        "tracking": {"mode": options["mode"]},
        "training_arguments": arguments, **_capture_environment(run, torch_module, selected_device),
    }
    report_file = run / "run.json"
    _write_json(report_file, report)
    tracker = None
    try:
        factory = model_factory or _model_factory(run)
        model = factory(checkpoint_source)
        if getattr(model, "task", None) != "detect":
            raise ValueError("Starting checkpoint must be an object detection model.")
        loaded_path = Path(getattr(model, "ckpt_path", None) or checkpoint_source).resolve()
        report["starting_checkpoint"] = str(loaded_path)
        report["starting_checkpoint_sha256"] = _hash_file(loaded_path)
        starting_names = getattr(model, "names", {})
        report["starting_checkpoint_class_names"] = (
            {str(key): name for key, name in starting_names.items()}
            if isinstance(starting_names, dict) else starting_names
        )
        model_yaml = getattr(getattr(model, "model", None), "yaml", {})
        report["starting_model_architecture"] = (
            model_yaml.get("yaml_file") if isinstance(model_yaml, dict) else None
        )
        report["status"] = "training"
        _write_json(report_file, report)
        try:
            tracker = _start_tracking(run, effective, audit, report)
        except WandbStartError as error:
            if options["mode"] != "online" or not allow_local_tracking_fallback:
                raise
            report["tracking"] = {"requested_mode": "online", "mode": "disabled",
                                  "project": options["project"], "entity": options.get("entity"),
                                  "error_type": type(error.__cause__ or error).__name__}
            logging.getLogger(__name__).warning(
                "%s Continuing B1 training locally. Metrics and checkpoints will be saved in %s.",
                error, run)
        if tracker:
            tracker.attach(model)
            report["tracking"] = tracker.info()
        _write_json(report_file, report)
        model.train(
            data=str(data_yaml), project=str(run), name="train", exist_ok=False, **arguments
        )
        best = run / "train/weights/best.pt"
        last = run / "train/weights/last.pt"
        if not best.is_file() or not last.is_file():
            raise RuntimeError("Trainer did not produce both train/weights/best.pt and last.pt.")
        report["best_checkpoint"] = str(best)
        report["best_checkpoint_sha256"] = _hash_file(best)
        report["last_checkpoint"] = str(last)
        report["last_checkpoint_sha256"] = _hash_file(last)
        report["validation"] = _validate_model(factory(str(best)), run, data_yaml, arguments, best)
        report["validation_report"] = str(run / "validation.json")
        report["status"] = "complete"
        report["completed_at"] = _utc_now()
        _write_json(report_file, report)
        if tracker:
            tracker.finish(report)
            report["tracking"] = tracker.info()
            _write_json(report_file, report)
        return report
    except BaseException as error:
        report["status"] = "interrupted" if isinstance(error, KeyboardInterrupt) else "failed"
        report["error"] = f"{type(error).__name__}: {error}"
        report["ended_at"] = _utc_now()
        if tracker:
            tracker.finish(report)
            report["tracking"] = tracker.info()
        _write_json(report_file, report)
        raise


def validate_baseline(
    data: Path, *, checkpoint: Path, reviews: Path | None = None,
    config: Path | None = None, device: str | None = None, batch: int | None = None,
    imgsz: int | None = None, output: Path = Path("outputs/baseline-validation"),
    model_factory: Callable | None = None, dataset_validator: Callable | None = None,
    torch_module: Any = None,
    tracking: str | None = None, wandb_project: str | None = None,
    wandb_entity: str | None = None,
) -> dict:
    """Validate a trained duck checkpoint on reviewed real validation data only."""
    audit = _audit_dataset(Path(data), reviews, dataset_validator)
    effective = _load_config(config)
    options = _tracking_options(effective, tracking, wandb_project, wandb_entity, "validation")
    if device is not None:
        effective["training"]["device"] = device
    if batch is not None:
        effective["training"]["batch_size"] = batch
    if imgsz is not None:
        effective["model"]["image_size"] = imgsz
    torch_module = torch_module or _load_torch()
    selected_device = select_device(effective["training"]["device"], torch_module)
    arguments = _training_arguments(effective, selected_device)
    effective["resolved_training_arguments"] = arguments
    checkpoint_path = Path(checkpoint).expanduser().resolve()
    if not checkpoint_path.is_file() or checkpoint_path.suffix.lower() != ".pt":
        raise FileNotFoundError(f"Validation needs an existing local .pt checkpoint: {checkpoint}")
    effective["model"]["starting_checkpoint"] = str(checkpoint_path)
    run = _new_run(Path(output), "validation")
    data_yaml = _train_val_yaml(run, audit)
    _write_json(run / "dataset-audit.json", audit)
    (run / "effective-config.yaml").write_text(
        yaml.safe_dump(effective, sort_keys=False), encoding="utf-8"
    )
    report = {
        "status": "validating", "run_dir": str(run), "started_at": _utc_now(),
        "dataset_fingerprint": audit["dataset_fingerprint"], "test_split_used": False,
        "tracking": {"mode": options["mode"]},
        "starting_checkpoint_sha256": _hash_file(checkpoint_path),
        "training_arguments": arguments,
        **_capture_environment(run, torch_module, selected_device),
    }
    _write_json(run / "run.json", report)
    tracker = None
    try:
        factory = model_factory or _model_factory(run)
        tracker = _start_tracking(run, effective, audit, report)
        if tracker:
            report["tracking"] = tracker.info()
        report["validation"] = _validate_model(
            factory(str(checkpoint_path)), run, data_yaml, arguments, checkpoint_path
        )
        report["status"] = "complete"
        report["completed_at"] = _utc_now()
        _write_json(run / "run.json", report)
        if tracker:
            tracker.finish(report)
            report["tracking"] = tracker.info()
            _write_json(run / "run.json", report)
        return report
    except BaseException as error:
        report["status"] = "interrupted" if isinstance(error, KeyboardInterrupt) else "failed"
        report["error"] = f"{type(error).__name__}: {error}"
        if tracker:
            tracker.finish(report)
            report["tracking"] = tracker.info()
        _write_json(run / "run.json", report)
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("train", "validate"):
        command = commands.add_parser(name)
        command.add_argument("--data", type=Path, required=True)
        command.add_argument("--reviews", type=Path)
        command.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
        command.add_argument("--device", default=None, help="auto, mps, cpu or CUDA device number")
        command.add_argument("--batch", type=int)
        command.add_argument("--imgsz", type=int)
        command.add_argument("--output", type=Path, default=Path(
            "outputs/baseline" if name == "train" else "outputs/baseline-validation"
        ))
        command.add_argument("--checkpoint", required=name == "validate", default=None)
        command.add_argument("--tracking", choices=("disabled", "online", "offline"), default=None,
                             help="Optional W&B logging; defaults to tracking.mode in the config")
        command.add_argument("--wandb-project", default=None)
        command.add_argument("--wandb-entity", default=None)
        if name == "train":
            command.add_argument("--epochs", type=int)
    args = vars(parser.parse_args())
    command = args.pop("command")
    try:
        report = train_baseline(**args) if command == "train" else validate_baseline(**args)
    except (TypeError, ValueError, FileNotFoundError, RuntimeError) as error:
        parser.exit(2, f"Baseline refused or failed: {error}\n")
    print(json.dumps(report, indent=2, default=str))


if __name__ == "__main__":
    main()
