"""Audit and compare B0, SF55 and SF100 on one reviewed real test collection."""

from __future__ import annotations

import argparse
import copy
import csv
import importlib.metadata
import json
import math
import random
import sys
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path
from typing import Any

import yaml

from hide_duck.data.dataset import CATEGORIES, TAGS, DatasetError, _canonical_hash, validate_dataset
from hide_duck.detection import baseline, finetune

ROLES = ("B0", "SF55", "SF100")
AUDIT_HASHES = (
    "dataset_fingerprint",
    "dataset_manifest_sha256",
    "review_fingerprint",
    "review_manifest_sha256",
)
DEFAULT_BASELINE_DATA = baseline.ROOT / "data/real-pilot-55/data.yaml"
DEFAULT_BASELINE_RUN = baseline.ROOT / "outputs/baseline/baseline-real-20261006T193453Z-5bf46642"
BASELINE_DATA_FINGERPRINT = "ae96eb944f904139f3cd45aeab5d1582d7904e726f0747514f8e365e79959528"
METRIC_NOTE = (
    "AP50 and AP50-95 use Ultralytics native evaluation at the recorded confidence floor. "
    "Precision, recall and F1 use the shared fixed confidence and one-to-one matching at IoU 0.50. "
    "Scene-condition recall includes all annotated ducks in images carrying that condition; "
    "the annotation format does not contain per-object occlusion labels."
)


def _read(path: Path) -> dict:
    value = json.loads(path.read_text("utf-8"))
    if not isinstance(value, dict):
        raise TypeError(f"Expected a JSON object: {path.name}")
    return value


def _run_directory(path: Path) -> Path:
    path = Path(path).expanduser().resolve()
    return path.parent if path.name == "run.json" else path


def _hashes(audit: dict) -> dict:
    return {key: audit[key] for key in AUDIT_HASHES}


def _audit_saved(source: dict) -> dict:
    split = "val" if source["required_splits"] == ["val"] else "train"
    audit = validate_dataset(
        Path(source["data_yaml"]), require_review=True, require_real=False, required_splits=(split,)
    )
    if audit["source_kind"] != "synthetic" or any(
        record["split"] != split for record in audit["records"]
    ):
        raise DatasetError("Comparison requires synthetic-only training and validation inputs.")
    if _hashes(audit) != _hashes(source):
        raise DatasetError("A fine-tuning source or review changed since training.")
    return audit


def _completed_run(path: Path, size: int, policy: str) -> dict:
    directory = _run_directory(path)
    report = _read(directory / "run.json")
    if (
        report.get("status") != "complete"
        or report.get("collection_size") != size
        or report.get("run_name") != f"sf{size}"
        or report.get("starting_checkpoint_sha256") != finetune.BASELINE_SHA256
        or report.get("resume") is not False
        or report.get("fresh_optimiser") is not True
        or report.get("test_split_used") is not False
    ):
        raise ValueError(f"SF{size} needs a completed independent run from the saved baseline.")
    sampling = report["sampling"]
    if any(
        sampling.get(f"observed_{key}") != sampling.get(f"planned_{key}")
        or type(sampling.get(f"planned_{key}")) is not int
        or sampling[f"planned_{key}"] < 1
        for key in ("optimizer_updates", "draws")
    ):
        raise ValueError("Both fine-tuning runs must complete their planned training budgets.")
    checkpoint = directory / f"train/weights/{policy}.pt"
    if not checkpoint.is_file() or baseline._hash_file(checkpoint) != report.get(
        f"{policy}_checkpoint_sha256"
    ):
        raise ValueError(f"SF{size} {policy} checkpoint is missing or changed.")
    if baseline._hash_file(directory / "input-baseline.pt") != finetune.BASELINE_SHA256:
        raise ValueError("A fine-tuning input checkpoint differs from the saved baseline.")
    saved = _read(directory / "dataset-audit.json")["source_audits"]
    sources = {name: _audit_saved(source) for name, source in saved.items() if source is not None}
    small, val = sources["synthetic_55"], sources["validation"]
    if len(small["records"]) != 55 or len(val["records"]) != 50:
        raise DatasetError("The comparison requires 55 frozen training and 50 validation images.")
    if size == 100:
        large = sources["synthetic_100"]
        if len(large["records"]) != 100:
            raise DatasetError("SF100 must use exactly 100 reviewed synthetic training images.")
        finetune._check_subset(small, large)
    selected = sources["synthetic_100"] if size == 100 else small
    finetune._check_isolation(sources.get("synthetic_100", small), val)
    provenance = report["provenance"]
    if (
        provenance.get("synthetic_fingerprint") != selected["dataset_fingerprint"]
        or provenance.get("synthetic_55_fingerprint") != small["dataset_fingerprint"]
        or provenance.get("validation_fingerprint") != val["dataset_fingerprint"]
    ):
        raise DatasetError("Recorded run fingerprints differ from the audited inputs.")
    return {
        "directory": str(directory),
        "report": report,
        "sources": sources,
        "checkpoint": str(checkpoint),
        "checkpoint_sha256": baseline._hash_file(checkpoint),
    }


def _disjoint(test: dict, source: dict, label: str) -> None:
    for field in ("id", "image_sha256", "captureGroup"):
        if {str(record[field]).strip() for record in test["records"]} & {
            str(record[field]).strip() for record in source["records"]
        }:
            raise DatasetError(f"Real test overlaps {label} in {field}.")


def plan_comparison(
    *,
    sf55_run: Path,
    sf100_run: Path,
    test: Path,
    baseline_data: Path = DEFAULT_BASELINE_DATA,
    baseline_run: Path | None = None,
    checkpoint: Path = finetune.DEFAULT_CHECKPOINT,
    confidence: float = 0.25,
    checkpoint_policy: str = "best",
) -> dict:
    """Audit frozen inputs without model inference, downloads or output writes."""
    if checkpoint_policy not in {"best", "last"}:
        raise ValueError("checkpoint_policy must be best or last.")
    if isinstance(confidence, bool) or not math.isfinite(confidence) or not 0.001 < confidence < 1:
        raise ValueError("confidence must be finite and greater than 0.001 and less than 1.")
    starting = finetune._checkpoint(checkpoint)
    runs = {
        "SF55": _completed_run(sf55_run, 55, checkpoint_policy),
        "SF100": _completed_run(sf100_run, 100, checkpoint_policy),
    }
    first, second = (runs[role]["report"] for role in ("SF55", "SF100"))
    for key in ("comparison_fingerprint", "validation_fingerprint", "synthetic_55_fingerprint"):
        if not first["provenance"].get(key) or (
            first["provenance"][key] != second["provenance"].get(key)
        ):
            raise ValueError(f"Fine-tuning runs differ in {key}.")
    if first["training_arguments"] != second["training_arguments"]:
        raise ValueError("Fine-tuning runs must use identical training settings and devices.")
    for key in (
        "policy",
        "epochs",
        "batches_per_epoch",
        "batch_size",
        "planned_optimizer_updates",
        "planned_draws",
    ):
        if first["sampling"][key] != second["sampling"][key]:
            raise ValueError(f"Fine-tuning sampling differs in {key}.")
    finetune._check_subset(
        runs["SF55"]["sources"]["synthetic_55"], runs["SF100"]["sources"]["synthetic_100"]
    )
    test_audit = validate_dataset(
        Path(test), require_review=True, require_real=True, required_splits=("test",)
    )
    if any(record["split"] != "test" for record in test_audit["records"]):
        raise DatasetError("Final evaluation requires a real test-only collection.")
    original = validate_dataset(Path(baseline_data), require_review=True, require_real=True)
    if original["dataset_fingerprint"] != BASELINE_DATA_FINGERPRINT:
        raise DatasetError(
            "The baseline dataset must match the saved checkpoint's original dataset."
        )
    historical = None
    historical_path = (
        _run_directory(baseline_run) if baseline_run is not None else DEFAULT_BASELINE_RUN
    )
    if baseline_run is not None or (historical_path / "run.json").is_file():
        source = _read(historical_path / "run.json")
        if (
            source.get("status") != "complete"
            or source.get("best_checkpoint_sha256") != finetune.BASELINE_SHA256
            or source.get("dataset_fingerprint") != original["dataset_fingerprint"]
        ):
            raise ValueError(
                "The historical baseline run must match the saved checkpoint and dataset."
            )
        historical = {
            "directory": str(historical_path),
            "report": source,
            "run_json_sha256": baseline._hash_file(historical_path / "run.json"),
        }
        history_path = historical_path / "train/results.csv"
        historical["history_sha256"] = (
            baseline._hash_file(history_path) if history_path.is_file() else None
        )
    _disjoint(test_audit, original, "the original baseline dataset")
    for role, run in runs.items():
        for name, source in run["sources"].items():
            _disjoint(test_audit, source, f"{role} {name}")
    settings = {
        "confidence": confidence,
        "match_iou": 0.5,
        "confidence_floor": 0.001,
        "nms_iou": 0.7,
        "max_detections": 100,
        "image_size": 640,
        "batch_size": 1,
        "checkpoint_policy": checkpoint_policy,
        "rect": False,
        "augment": False,
    }
    if first["training_arguments"].get("imgsz") != settings["image_size"]:
        raise ValueError("The comparison requires the shared 640-pixel fine-tuning setting.")
    models = {"B0": {"checkpoint": str(starting), "checkpoint_sha256": finetune.BASELINE_SHA256}}
    models.update(
        {
            role: {key: run[key] for key in ("checkpoint", "checkpoint_sha256")}
            for role, run in runs.items()
        }
    )
    identity = {
        "settings": settings,
        "test": _hashes(test_audit),
        "baseline_data": _hashes(original),
        "models": {role: model["checkpoint_sha256"] for role, model in models.items()},
        "comparison_fingerprint": first["provenance"]["comparison_fingerprint"],
        "baseline_history_sha256": historical["history_sha256"] if historical else None,
    }
    return {
        "format": "hide-the-duck-three-model-comparison",
        "version": 1,
        "status": "planned",
        "test_split_used": False,
        "settings": settings,
        "evaluation_fingerprint": _canonical_hash(identity),
        "identity": identity,
        "models": models,
        "test_audit": test_audit,
        "baseline_audit": original,
        "training_runs": runs,
        "baseline_run": historical,
        "metric_note": METRIC_NOTE,
    }


def _iou(a: list[float], b: list[float]) -> float:
    intersection = max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(
        0.0, min(a[3], b[3]) - max(a[1], b[1])
    )
    area = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1])
    return intersection / (area - intersection) if area > intersection else 0.0


def _match(boxes: list[list[float]], predictions: list[dict], confidence: float) -> dict:
    remaining = set(range(len(boxes)))
    selected = sorted(
        (p for p in predictions if p["confidence"] >= confidence), key=lambda p: -p["confidence"]
    )
    true_positives = 0
    for prediction in selected:
        candidates = [(index, _iou(boxes[index], prediction["box"])) for index in remaining]
        if candidates:
            index, overlap = max(candidates, key=lambda item: (item[1], -item[0]))
            if overlap >= 0.5:
                remaining.remove(index)
                true_positives += 1
    return {
        "tp": true_positives,
        "fp": len(selected) - true_positives,
        "fn": len(remaining),
        "objects": len(boxes),
        "predictions": len(selected),
        "negative_images": int(not boxes),
        "false_positive_negative_images": int(not boxes and bool(selected)),
    }


def _aggregate(rows: list[dict]) -> dict:
    result = {
        key: sum(row[key] for row in rows)
        for key in (
            "tp",
            "fp",
            "fn",
            "objects",
            "predictions",
            "negative_images",
            "false_positive_negative_images",
        )
    }
    result["images"] = len(rows)
    result["groups"] = len({row["capture_group"] for row in rows})
    for key, numerator, denominator in (
        ("precision", result["tp"], result["tp"] + result["fp"]),
        ("recall", result["tp"], result["objects"]),
        ("f1", 2 * result["tp"], 2 * result["tp"] + result["fp"] + result["fn"]),
        (
            "negative_image_false_positive_rate",
            result["false_positive_negative_images"],
            result["negative_images"],
        ),
    ):
        result[key] = numerator / denominator if denominator else None
    return result


def fixed_metrics(records: list[dict], predictions: list[dict], confidence: float) -> dict:
    by_id = {item["image_id"]: item["detections"] for item in predictions}
    if len(by_id) != len(predictions) or set(by_id) != {record["id"] for record in records}:
        raise ValueError("Predictions must cover every test image exactly once.")
    rows = [
        {
            "image_id": r["id"],
            "capture_group": r["captureGroup"],
            "condition": r["condition"],
            "primary_category": r.get("primaryCategory", "unassigned"),
            "tags": list(r.get("tags", [])),
            "multiple": len(r["boxes"]) > 1,
            **_match(r["boxes"], by_id[r["id"]], confidence),
        }
        for r in records
    ]
    scenes = {
        condition: _aggregate([row for row in rows if row["condition"] == condition])
        for condition in ("unobscured", "partial-occlusion", "heavy-occlusion", "no-duck")
    }
    scenes["multiple-duck"] = _aggregate([row for row in rows if row["multiple"]])
    categories = {
        category: _aggregate([row for row in rows if row["primary_category"] == category])
        for category in CATEGORIES
    }
    tags = {tag: _aggregate([row for row in rows if tag in row["tags"]]) for tag in sorted(TAGS)}
    return {"overall": _aggregate(rows), "by_scene": scenes, "by_category": categories,
            "by_tag": tags, "per_image": rows}


def _predictions(model: Any, audit: dict, settings: dict, device: str, *,
                 skip_degenerate: bool = False) -> list[dict]:
    output = []
    for record in audit["records"]:
        path = Path(audit["dataset_root"]) / record["imagePath"]
        results = model.predict(
            source=str(path),
            conf=settings["confidence_floor"],
            iou=settings["nms_iou"],
            imgsz=settings["image_size"],
            max_det=settings["max_detections"],
            device=device,
            half=False,
            rect=False,
            augment=False,
            save=False,
            verbose=False,
        )
        if len(results) != 1:
            raise RuntimeError("Each prediction call must return one image result.")
        result = results[0]
        if tuple(result.orig_shape) != (record["height"], record["width"]):
            raise RuntimeError("Prediction image dimensions differ from the audited image.")
        detections = []
        discarded = 0
        for box, score, class_id in zip(
            result.boxes.xyxy.cpu().tolist(),
            result.boxes.conf.cpu().tolist(),
            result.boxes.cls.cpu().tolist(),
        ):
            if (
                class_id != 0
                or len(box) != 4
                or not all(math.isfinite(x) for x in box)
                or not math.isfinite(score)
                or not 0 <= score <= 1
                or not 0 <= box[0] <= box[2] <= record["width"]
                or not 0 <= box[1] <= box[3] <= record["height"]
            ):
                raise RuntimeError("Detector returned an invalid duck box, score or class.")
            if box[0] == box[2] or box[1] == box[3]:
                if not skip_degenerate:
                    raise RuntimeError("Detector returned a zero-area box.")
                discarded += 1
                continue
            detections.append({"box": box, "confidence": score, "class_id": 0})
        output.append({"image_id": record["id"], "detections": detections})
        if skip_degenerate:
            output[-1]["discarded_zero_area_boxes"] = discarded
    return output


def _history(run: dict) -> list[dict]:
    path = Path(run["directory"]) / "train/results.csv"
    if not path.is_file():
        return []
    rows = []
    with path.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream, skipinitialspace=True):
            values = {}
            for key, value in row.items():
                if key is None or not (
                    key == "epoch" or key.startswith(("train/", "val/", "metrics/", "lr/"))
                ):
                    continue
                try:
                    number = float(value)
                except (ValueError, TypeError):
                    continue
                if math.isfinite(number):
                    values[key] = number
            if values:
                rows.append(values)
    return rows


def _differences(models: dict) -> dict:
    differences = {}
    for first, second in (("B0", "SF55"), ("B0", "SF100"), ("SF55", "SF100")):
        left, right = models[first], models[second]
        values = {key: right["ap"][key] - left["ap"][key] for key in ("map50", "map50_95")}
        for key in ("precision", "recall", "f1", "negative_image_false_positive_rate"):
            a, b = left["fixed"]["overall"][key], right["fixed"]["overall"][key]
            values[key] = b - a if a is not None and b is not None else None
        groups = defaultdict(lambda: ([], []))
        for a, b in zip(left["fixed"]["per_image"], right["fixed"]["per_image"]):
            if a["image_id"] != b["image_id"]:
                raise ValueError("Paired comparisons must use the same ordered images.")
            groups[a["capture_group"]][0].append(a)
            groups[a["capture_group"]][1].append(b)
        intervals = {}
        if len(groups) >= 2:
            generator = random.Random(42)
            samples = defaultdict(list)
            keys = sorted(groups)
            for _ in range(1000):
                chosen = generator.choices(keys, k=len(keys))
                a = _aggregate([row for key in chosen for row in groups[key][0]])
                b = _aggregate([row for key in chosen for row in groups[key][1]])
                for metric in ("recall", "negative_image_false_positive_rate"):
                    if a[metric] is not None and b[metric] is not None:
                        samples[metric].append(b[metric] - a[metric])
            for key, sample in samples.items():
                sample.sort()
                intervals[key] = {
                    "lower": sample[int((len(sample) - 1) * 0.025)],
                    "upper": sample[int((len(sample) - 1) * 0.975)],
                    "valid_resamples": len(sample),
                }
        differences[f"{second}-minus-{first}"] = {
            "point_difference": values,
            "paired_group_bootstrap_95_percent": intervals,
            "groups": len(groups),
        }
    return differences


def evaluate_comparison(
    *,
    device: str = "auto",
    output: Path = Path("outputs/comparison"),
    model_factory: Callable | None = None,
    torch_module: Any = None,
    **inputs: Any,
) -> dict:
    plan = plan_comparison(**inputs)
    if (
        model_factory is None
        and importlib.metadata.version("ultralytics") != finetune.ULTRALYTICS_VERSION
    ):
        raise RuntimeError("Install the pinned baseline dependencies before final evaluation.")
    torch_module = torch_module or baseline._load_torch()
    selected_device = baseline.select_device(device, torch_module)
    run = baseline._new_run(Path(output), "real-test-comparison")
    baseline._write_json(run / "evaluation-plan.json", plan)
    report = {
        "format": plan["format"],
        "version": 1,
        "status": "evaluating",
        "started_at": baseline._utc_now(),
        "test_split_used": True,
        "evaluation_fingerprint": plan["evaluation_fingerprint"],
        "identity": plan["identity"],
        "settings": plan["settings"],
        "metric_note": METRIC_NOTE,
        "models": {},
        "test_counts": plan["test_audit"]["counts"]["test"],
        "test_conditions": plan["test_audit"]["conditions"]["test"],
        "training_history": {},
        "run_dir": str(run),
        "limitations": [
            "Synthetic validation selects checkpoints; it does not establish real-image performance.",
            "B0 has no extra updates, so comparisons with B0 do not isolate data content from more training.",
            "One training seed; group bootstrap covers test sampling, not training-seed uncertainty.",
            "Scene tags are image-level; per-object occlusion recall is not available.",
            "Visual near-duplicates and incorrect capture groups require human review.",
        ],
        **baseline._capture_environment(run, torch_module, selected_device),
    }
    path = run / "comparison.json"
    baseline._write_json(path, report)
    try:
        audit, settings = plan["test_audit"], plan["settings"]
        image_list = run / "test-images.txt"
        image_list.write_text(
            "\n".join(str(Path(audit["dataset_root"]) / r["imagePath"]) for r in audit["records"])
            + "\n",
            "utf-8",
        )
        # The pinned native validator requires train/val keys, but only test has images.
        data_yaml = run / "data.test-only.yaml"
        data_yaml.write_text(
            yaml.safe_dump(
                {"train": None, "val": None, "test": str(image_list), "names": {0: "duck"}}
            ),
            "utf-8",
        )
        factory = model_factory or baseline._model_factory(run)
        for role in ROLES:
            checkpoint = Path(plan["models"][role]["checkpoint"])
            if baseline._hash_file(checkpoint) != plan["models"][role]["checkpoint_sha256"]:
                raise ValueError("A checkpoint changed after planning.")
            model = factory(str(checkpoint))
            if getattr(model, "task", None) != "detect" or getattr(model, "names", None) not in (
                {0: "duck"},
                {"0": "duck"},
                ["duck"],
            ):
                raise ValueError("Every checkpoint must be a single-class duck detector.")
            predictions = _predictions(model, audit, settings, selected_device)
            prediction_file = run / f"{role.lower()}-predictions.json"
            baseline._write_json(
                prediction_file,
                {
                    "role": role,
                    "settings": settings,
                    "checkpoint_sha256": plan["models"][role]["checkpoint_sha256"],
                    "test_fingerprint": audit["dataset_fingerprint"],
                    "images": predictions,
                },
            )
            report["models"][role] = {
                "checkpoint_sha256": plan["models"][role]["checkpoint_sha256"],
                "prediction_file": prediction_file.name,
                "prediction_sha256": baseline._hash_file(prediction_file),
            }
            baseline._write_json(path, report)
            # Predictions are on disk before either native AP or fixed-threshold aggregation.
            metrics = model.val(
                data=str(data_yaml),
                split="test",
                project=str(run),
                name=f"{role.lower()}-native-test",
                exist_ok=False,
                plots=True,
                save_json=False,
                imgsz=settings["image_size"],
                batch=1,
                workers=0,
                device=selected_device,
                conf=settings["confidence_floor"],
                iou=settings["nms_iou"],
                max_det=settings["max_detections"],
                half=False,
                rect=False,
                augment=False,
            )
            ap = {"map50": float(metrics.box.map50), "map50_95": float(metrics.box.map)}
            if any(not math.isfinite(value) or not 0 <= value <= 1 for value in ap.values()):
                raise RuntimeError("The native evaluator returned invalid AP values.")
            report["models"][role].update(
                ap=ap, fixed=fixed_metrics(audit["records"], predictions, settings["confidence"])
            )
            if role in plan["training_runs"]:
                training = plan["training_runs"][role]
                source = training["report"]
                report["models"][role]["training"] = {
                    "images": source["collection_size"],
                    "source_kind": "synthetic",
                    "starting_checkpoint_sha256": source["starting_checkpoint_sha256"],
                    "sampling": copy.deepcopy(source["sampling"]),
                    "exposure": copy.deepcopy(source.get("exposure", {})),
                    "provenance": copy.deepcopy(source["provenance"]),
                    "selected_sampling_epoch": source.get(
                        f"{settings['checkpoint_policy']}_checkpoint_sampling_epoch"
                    ),
                    "selected_optimizer_updates": (
                        source.get("best_checkpoint_optimizer_updates")
                        if settings["checkpoint_policy"] == "best"
                        else source["sampling"]["observed_optimizer_updates"]
                    ),
                    "tracking_url": source.get("tracking", {}).get("url"),
                }
                report["training_history"][role] = _history(training)
            else:
                historical = plan["baseline_run"]
                baseline_history = _history(historical) if historical else []
                report["training_history"]["B0"] = baseline_history
                tracking_url = (
                    historical["report"].get("tracking", {}).get("url") if historical else None
                )
                if tracking_url is None:
                    saved_summary = _read(baseline.ROOT / "app/site/assets/training/summary.json")
                    if (
                        saved_summary.get("checkpoint_sha256") == finetune.BASELINE_SHA256
                        and saved_summary.get("dataset_fingerprint") == BASELINE_DATA_FINGERPRINT
                    ):
                        tracking_url = saved_summary.get("run_url")
                report["models"][role]["training"] = {
                    "images": plan["baseline_audit"]["counts"]["train"]["images"],
                    "source_kind": "real",
                    "additional_optimizer_updates": 0,
                    "historical_validation_images": plan["baseline_audit"]["counts"]["val"][
                        "images"
                    ],
                    "historical_epochs_recorded": len(baseline_history),
                    "tracking_url": tracking_url,
                    "baseline_history_note": (
                        "B0 curves use historical real validation; SF55/SF100 "
                        "curves use the new shared synthetic validation."
                    ),
                }
            baseline._write_json(path, report)
        current = plan_comparison(**inputs)
        if current["evaluation_fingerprint"] != plan["evaluation_fingerprint"]:
            raise ValueError("Frozen evaluation inputs changed during inference.")
        report["differences"] = _differences(report["models"])
        report["status"] = "complete"
        report["completed_at"] = baseline._utc_now()
        baseline._write_json(path, report)
        from hide_duck.tracking.comparison_report import write_local_report

        write_local_report(path)
        return report
    except BaseException as error:
        report["status"] = "interrupted" if isinstance(error, KeyboardInterrupt) else "failed"
        report["error"] = f"{type(error).__name__}: {error}"
        report["ended_at"] = baseline._utc_now()
        baseline._write_json(path, report)
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("plan", "evaluate"):
        sub = commands.add_parser(command)
        sub.add_argument("--sf55-run", type=Path, required=True)
        sub.add_argument("--sf100-run", type=Path, required=True)
        sub.add_argument("--test", type=Path, required=True)
        sub.add_argument("--baseline-data", type=Path, default=DEFAULT_BASELINE_DATA)
        sub.add_argument(
            "--baseline-run",
            type=Path,
            help="Optional original B0 run directory for its historical curves.",
        )
        sub.add_argument("--checkpoint", type=Path, default=finetune.DEFAULT_CHECKPOINT)
        sub.add_argument("--confidence", type=float, default=0.25)
        sub.add_argument("--checkpoint-policy", choices=("best", "last"), default="best")
        if command == "evaluate":
            sub.add_argument(
                "--device", default="auto", choices=("auto", "cpu", "mps", "0", "cuda:0")
            )
            sub.add_argument("--output", type=Path, default=Path("outputs/comparison"))
    publish = commands.add_parser("publish", help="Publish completed local results to a W&B Report")
    publish.add_argument("--comparison", type=Path, required=True)
    publish.add_argument("--wandb-project", default="hide-the-duck")
    publish.add_argument("--wandb-entity")
    args = vars(parser.parse_args(argv))
    command = args.pop("command")
    try:
        if command == "publish":
            from hide_duck.tracking.comparison_report import publish_comparison

            result = publish_comparison(**args)
        else:
            result = (plan_comparison if command == "plan" else evaluate_comparison)(**args)
        print(json.dumps(result, indent=2, allow_nan=False))
    except KeyboardInterrupt:
        print("Interrupted. Completed comparison outputs were retained.", file=sys.stderr)
        return 130
    except (
        ValueError,
        TypeError,
        KeyError,
        OSError,
        RuntimeError,
        importlib.metadata.PackageNotFoundError,
    ) as error:
        print(f"Comparison error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
