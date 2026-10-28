"""Independently fine-tune the saved baseline on 55 or 100 reviewed synthetic images."""

from __future__ import annotations

import argparse
import copy
import importlib.metadata
import json
import math
import os
import shutil
import sys
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

import yaml

from hide_duck.data.dataset import DatasetError, _canonical_hash, validate_dataset
from hide_duck.detection import baseline

ROOT = baseline.ROOT
DEFAULT_CONFIG = ROOT / "configs/synthetic-finetune.yaml"
DEFAULT_CHECKPOINT = ROOT / "checkpoints/baseline-20261006.pt"
BASELINE_SHA256 = "bf7ded987be2ebb2c67d2276d4c103ce059d9d1944d4d63452e05bae998cbe3d"
ULTRALYTICS_VERSION = "8.4.157"
DEFAULT_VALIDATION_COUNT = 50
SUBSET_FIELDS = (
    "id", "image_sha256", "label_sha256", "captureGroup", "boxes", "width", "height",
    "mime", "annotationStatus", "condition", "tags",
)


def _configuration(path: Path | None) -> dict:
    source = (path or DEFAULT_CONFIG).expanduser().resolve()
    effective = yaml.safe_load(source.read_text("utf-8"))
    if not isinstance(effective, dict):
        raise TypeError("Fine-tuning configuration must be a YAML mapping.")
    for section in ("experiment", "data", "model", "training", "validation", "tracking"):
        if not isinstance(effective.get(section), dict):
            raise TypeError(f"Fine-tuning configuration needs the {section} section.")
    if effective["data"] != {"synthetic_sampling_ratio": 1.0}:
        raise ValueError("Fine-tuning training data must be synthetic only (ratio 1.0).")
    if effective["model"].get("architecture") != "yolo11n":
        raise ValueError("Both runs must retain the baseline's YOLO11n architecture.")
    training = effective["training"]
    for field in ("epochs", "batches_per_epoch", "batch_size"):
        baseline._positive_int(training.get(field), field)
    if training["batch_size"] < 2:
        raise ValueError("batch_size must be at least 2 for detector BatchNorm training.")
    for field, expected in (
        ("workers", 0), ("patience", 0), ("amp", False), ("warmup_epochs", 0.0),
        ("warmup_bias_learning_rate", 0.0), ("deterministic", True),
    ):
        if training.get(field) != expected:
            raise ValueError(f"The fixed-update comparison requires {field}={expected}.")
    augmentation = training.get("ordinary_augmentation", {})
    if not isinstance(augmentation, dict):
        raise TypeError("ordinary_augmentation must be a mapping.")
    if any(not math.isfinite(float(value)) for value in augmentation.values()):
        raise ValueError("Augmentation settings must be finite numbers.")
    for field in ("mosaic", "mixup", "copy_paste", "close_mosaic"):
        if augmentation.get(field, 0) != 0:
            raise ValueError(f"The fixed-update comparison requires {field}=0.")
    for field in ("learning_rate", "final_learning_rate_fraction", "weight_decay"):
        value = float(training[field])
        if not math.isfinite(value) or not 0 <= value <= 1:
            raise ValueError(f"{field} must be finite and between 0 and 1.")
    size = baseline._positive_int(effective["model"].get("image_size"), "image_size")
    if size < 64 or size % 32:
        raise ValueError("image_size must be a multiple of 32 and at least 64.")
    seed = effective["experiment"].get("seed")
    if type(seed) is not int or not 0 <= seed < 2**32 - 1:
        raise ValueError("seed must be an integer between 0 and 4294967294.")
    validation = effective["validation"]
    validation.setdefault("source_kind", "synthetic")
    validation.setdefault("image_count", DEFAULT_VALIDATION_COUNT)
    if validation["source_kind"] not in {"synthetic", "real"}:
        raise ValueError("validation.source_kind must be synthetic or real.")
    if validation["image_count"] is not None:
        baseline._positive_int(validation["image_count"], "validation.image_count")
    elif validation["source_kind"] == "synthetic":
        raise ValueError("Synthetic validation needs a fixed validation.image_count.")
    for field in ("confidence_floor", "nms_iou"):
        if not math.isfinite(float(validation[field])) or not 0 < float(validation[field]) < 1:
            raise ValueError(f"{field} must be finite and between 0 and 1.")
    if effective["tracking"].get("mode", "disabled") not in {"disabled", "online", "offline"}:
        raise ValueError("tracking.mode must be disabled, online or offline.")
    effective["source_config"] = str(source)
    # Validate the remaining baseline-compatible settings without enabling early stopping.
    _arguments(effective, "cpu")
    return effective


def _arguments(effective: dict, device: str) -> dict:
    compatible = copy.deepcopy(effective)
    compatible["training"]["patience"] = 1
    arguments = baseline._training_arguments(compatible, device)
    arguments.update(
        patience=0, warmup_epochs=0.0, warmup_bias_lr=0.0,
        nbs=arguments["batch"], resume=False, pretrained=True, amp=False,
        workers=0, time=None, compile=False, fraction=1.0, multi_scale=0.0,
        rect=False, freeze=None, save_period=-1, close_mosaic=0,
    )
    return arguments


def _audited_collection(path: Path, kind: str, split: str, count: int | None = None) -> dict:
    audit = validate_dataset(
        Path(path), require_review=True, require_real=kind == "real", required_splits=(split,)
    )
    if audit["source_kind"] != kind:
        raise DatasetError(f"Expected a {kind} {split} collection: {path}")
    records = audit["records"]
    if any(record["split"] != split for record in records):
        raise DatasetError(f"The {kind} collection must contain {split} images only: {path}")
    if count is not None and len(records) != count:
        raise DatasetError(f"Expected exactly {count} approved {kind} images; found {len(records)}.")
    return audit


def _check_subset(smaller: dict, larger: dict) -> None:
    members = {record["id"]: record for record in larger["records"]}
    for record in smaller["records"]:
        other = members.get(record["id"])
        if other is None:
            raise DatasetError("The 100-image collection must contain every frozen 55-image member.")
        if any(record.get(field) != other.get(field) for field in SUBSET_FIELDS):
            raise DatasetError("A frozen 55-image annotation or group changed in the 100-image set.")


def _check_isolation(training: dict, validation: dict) -> None:
    for field in ("id", "image_sha256", "captureGroup"):
        train_values = {record[field].strip() for record in training["records"]}
        val_values = {record[field].strip() for record in validation["records"]}
        if train_values & val_values:
            raise DatasetError(
                f"Synthetic training and {validation['source_kind']} validation overlap in {field}."
            )


def _checkpoint(path: Path) -> Path:
    resolved = Path(path).expanduser().resolve()
    if resolved.suffix.lower() != ".pt" or not resolved.is_file():
        raise FileNotFoundError(f"An existing baseline-20261006.pt checkpoint is required: {path}")
    if baseline._hash_file(resolved) != BASELINE_SHA256:
        raise ValueError("Starting checkpoint must match the saved baseline-20261006 SHA-256.")
    return resolved


def _comparison_fingerprint(plan: dict, arguments: dict) -> str:
    return _canonical_hash({
        "baseline_sha256": BASELINE_SHA256,
        "synthetic_55_fingerprint": plan["source_audits"]["synthetic_55"]["dataset_fingerprint"],
        "validation_fingerprint": plan["source_audits"]["validation"]["dataset_fingerprint"],
        "training_arguments": arguments, "sampling": plan["sampling"],
        "seed": plan["config"]["experiment"]["seed"],
    })


def plan_finetuning(
    *, collection_size: int, synthetic_55: Path, validation: Path,
    synthetic_100: Path | None = None, checkpoint: Path = DEFAULT_CHECKPOINT,
    config: Path | None = None, validation_kind: str | None = None,
) -> dict:
    """Audit every input without loading a model, importing Torch or writing output."""
    if type(collection_size) is not int or collection_size not in {55, 100}:
        raise ValueError("collection_size must be 55 or 100.")
    effective = _configuration(config)
    if validation_kind is not None:
        if validation_kind not in {"synthetic", "real"}:
            raise ValueError("validation_kind must be synthetic or real.")
        effective["validation"]["source_kind"] = validation_kind
        # The explicit real option preserves the earlier arbitrary-size validation workflow.
        if validation_kind == "real":
            effective["validation"]["image_count"] = None
        elif effective["validation"]["image_count"] is None:
            effective["validation"]["image_count"] = DEFAULT_VALIDATION_COUNT
    validation_kind = effective["validation"]["source_kind"]
    starting = _checkpoint(checkpoint)
    if collection_size == 100 and synthetic_100 is None:
        raise ValueError("SF100 also requires --synthetic-100 and the frozen --synthetic-55 set.")
    smaller = _audited_collection(synthetic_55, "synthetic", "train", 55)
    larger = (
        _audited_collection(synthetic_100, "synthetic", "train", 100)
        if synthetic_100 is not None else None
    )
    if larger is not None:
        _check_subset(smaller, larger)
    val = _audited_collection(
        validation, validation_kind, "val", effective["validation"]["image_count"]
    )
    _check_isolation(larger or smaller, val)
    selected = larger if collection_size == 100 else smaller
    assert selected is not None
    arguments = _arguments(effective, effective["training"]["device"])
    training = effective["training"]
    updates = training["epochs"] * training["batches_per_epoch"]
    draws = updates * training["batch_size"]
    sampling = {
        "policy": "uniform-with-replacement", "epochs": training["epochs"],
        "batches_per_epoch": training["batches_per_epoch"], "batch_size": training["batch_size"],
        "planned_optimizer_updates": updates, "planned_draws": draws,
        "epoch_definition": "A fixed number of full sampled batches, not a collection pass.",
    }
    comparison = _canonical_hash({
        "baseline_sha256": BASELINE_SHA256,
        "synthetic_55_fingerprint": smaller["dataset_fingerprint"],
        "validation_fingerprint": val["dataset_fingerprint"],
        "training_arguments": arguments, "sampling": sampling,
        "seed": effective["experiment"]["seed"],
    })
    return {
        "status": "planned", "run_name": f"sf{collection_size}",
        "collection_size": collection_size, "starting_checkpoint": str(starting),
        "validation_source_kind": validation_kind, "validation_image_count": len(val["records"]),
        "starting_checkpoint_sha256": BASELINE_SHA256,
        "test_split_used": False, "resume": False, "fresh_optimiser": True,
        "config": effective, "training_arguments": arguments, "sampling": sampling,
        "exposure": {"expected_draws_per_image": draws / collection_size},
        "provenance": {
            "baseline_sha256": BASELINE_SHA256,
            "synthetic_fingerprint": selected["dataset_fingerprint"],
            "synthetic_55_fingerprint": smaller["dataset_fingerprint"],
            "validation_fingerprint": val["dataset_fingerprint"],
            "comparison_fingerprint": comparison,
            "synthetic_image_count": collection_size,
            "validation_source_kind": validation_kind,
            "validation_image_count": len(val["records"]),
            "nested_subset_verified": larger is not None,
        },
        "source_audits": {"synthetic_55": smaller, "synthetic_100": larger,
                          "validation": val},
    }


def _combined_audit(plan: dict) -> dict:
    sources = plan["source_audits"]
    train = sources["synthetic_100"] if plan["collection_size"] == 100 else sources["synthetic_55"]
    val = sources["validation"]
    hashes = {}
    for name in ("dataset_fingerprint", "dataset_manifest_sha256", "review_fingerprint",
                 "review_manifest_sha256"):
        hashes[name] = _canonical_hash({"train": train[name], "val": val[name]})
    return {
        **hashes, "source_kind": f"synthetic-train-{val['source_kind']}-validation",
        "validation_source_kind": val["source_kind"],
        "validation_image_count": len(val["records"]),
        "counts": {"train": train["counts"]["train"], "val": val["counts"]["val"]},
        "conditions": {"train": train["conditions"]["train"],
                       "val": val["conditions"]["val"]},
        "source_audits": sources,
    }


def _verify_frozen_inputs(plan: dict) -> None:
    for name, source in plan["source_audits"].items():
        if source is None:
            continue
        validation = name == "validation"
        current = _audited_collection(
            Path(source["data_yaml"]), source["source_kind"],
            "val" if validation else "train",
            len(source["records"]) if validation else (55 if name == "synthetic_55" else 100),
        )
        if any(current[key] != source[key] for key in (
            "dataset_fingerprint", "review_fingerprint", "dataset_manifest_sha256",
            "review_manifest_sha256",
        )):
            raise DatasetError("Frozen input files or review records changed during training.")


def _write_data(run: Path, plan: dict) -> Path:
    sources = plan["source_audits"]
    train = sources["synthetic_100"] if plan["collection_size"] == 100 else sources["synthetic_55"]
    config = {"names": {0: "duck"}}
    for split, source, name in (("train", train, "train-images.txt"),
                                ("val", sources["validation"], "validation-images.txt")):
        paths = [str((Path(source["dataset_root"]) / record["imagePath"]).resolve())
                 for record in source["records"]]
        target = run / name
        target.write_text("\n".join(paths) + "\n", "utf-8")
        config[split] = str(target)
    target = run / "data.train-val.yaml"
    target.write_text(yaml.safe_dump(config, sort_keys=False), "utf-8")
    return target


def _fixed_budget_trainer(plan: dict, state: dict) -> type:
    """Build the adapter only after input audits and local model loading succeed."""
    import torch
    from torch.utils.data import RandomSampler
    from ultralytics.data.build import InfiniteDataLoader
    from ultralytics.models.yolo.detect import DetectionTrainer

    sampling = plan["sampling"]
    expected_batch = sampling["batch_size"]
    source = plan["source_audits"]["synthetic_100" if plan["collection_size"] == 100
                                  else "synthetic_55"]
    paths = {str((Path(source["dataset_root"]) / record["imagePath"]).resolve()): record["id"]
             for record in source["records"]}

    class FixedBudgetTrainer(DetectionTrainer):
        def get_dataloader(self, dataset_path, batch_size=16, rank=0, mode="train"):
            if mode != "train":
                return super().get_dataloader(dataset_path, batch_size, rank, mode)
            if rank != -1 or batch_size != expected_batch:
                raise RuntimeError("Fixed-update training refuses distributed or reduced batches.")
            dataset = self.build_dataset(dataset_path, mode, batch_size)
            if {str(Path(path).resolve()) for path in dataset.im_files} != set(paths):
                raise RuntimeError("The trainer's images differ from the audited synthetic collection.")
            generator = torch.Generator().manual_seed(plan["config"]["experiment"]["seed"])
            sampler = RandomSampler(
                dataset, replacement=True,
                num_samples=expected_batch * sampling["batches_per_epoch"], generator=generator,
            )
            return InfiniteDataLoader(
                dataset=dataset, batch_size=expected_batch, sampler=sampler,
                num_workers=0, collate_fn=dataset.collate_fn, drop_last=True,
                pin_memory=False, generator=torch.Generator().manual_seed(
                    plan["config"]["experiment"]["seed"] + 1
                ),
            )

        def preprocess_batch(self, batch):
            self._audited_batch = [str(Path(path).resolve()) for path in batch["im_file"]]
            if len(self._audited_batch) != expected_batch or any(
                path not in paths for path in self._audited_batch
            ):
                raise RuntimeError("A training batch is incomplete or contains unaudited images.")
            return super().preprocess_batch(batch)

        def optimizer_step(self):
            if self.accumulate != 1 or self.batch_size != expected_batch:
                raise RuntimeError("The trainer changed the fixed batch or accumulation settings.")
            if state["observed_optimizer_updates"] >= sampling["planned_optimizer_updates"]:
                raise RuntimeError("The trainer attempted to exceed the planned update budget.")
            if not bool(torch.isfinite(self.loss).all()):
                raise RuntimeError("Non-finite training loss; recovery would change the update budget.")
            super().optimizer_step()
            state["observed_optimizer_updates"] += 1
            state["observed_draws"] += expected_batch
            state["image_draws"].update(paths[path] for path in self._audited_batch)

        def _handle_nan_recovery(self, epoch):
            for value in (self.loss, self.fitness, *self.metrics.values()):
                if value is not None and not bool(torch.isfinite(torch.as_tensor(value)).all()):
                    raise RuntimeError("Non-finite loss or fitness; checkpoint recovery is disabled.")
            return False

        def save_model(self):
            saved = super().save_model()
            if self.best_fitness == self.fitness:
                state["best_checkpoint_sampling_epoch"] = self.epoch + 1
                state["best_checkpoint_optimizer_updates"] = state["observed_optimizer_updates"]
            return saved

    return FixedBudgetTrainer


def _sampling_report(report: dict, state: dict, image_ids: list[str], run: Path) -> None:
    for key in ("observed_optimizer_updates", "observed_draws"):
        report["sampling"][key] = state[key]
    for key in ("best_checkpoint_sampling_epoch", "best_checkpoint_optimizer_updates"):
        if key in state:
            report[key] = state[key]
    counts = {image_id: state["image_draws"][image_id] for image_id in image_ids}
    report["exposure"].update(
        minimum_observed_draws=min(counts.values()), maximum_observed_draws=max(counts.values()),
        unique_images_sampled=sum(value > 0 for value in counts.values()),
    )
    baseline._write_json(run / "sampling-exposure.json", {
        "sampling": report["sampling"], "exposure": report["exposure"],
        "successful_update_image_draws": counts,
    })


def train_finetuning(
    *, collection_size: int, synthetic_55: Path, validation: Path,
    synthetic_100: Path | None = None, checkpoint: Path = DEFAULT_CHECKPOINT,
    config: Path | None = None, device: str | None = None,
    validation_kind: str | None = None,
    output: Path = Path("outputs/synthetic-finetuning"),
    tracking: str | None = None, wandb_project: str | None = None,
    wandb_entity: str | None = None, model_factory: Callable | None = None,
    trainer_factory: Callable | None = None, torch_module: Any = None,
) -> dict:
    """Start a new run from exact B0 bytes, never from another fine-tuning run."""
    plan = plan_finetuning(
        collection_size=collection_size, synthetic_55=synthetic_55,
        synthetic_100=synthetic_100, validation=validation, checkpoint=checkpoint, config=config,
        validation_kind=validation_kind,
    )
    if int(os.getenv("WORLD_SIZE", "1")) != 1 or int(os.getenv("LOCAL_RANK", "-1")) != -1:
        raise ValueError("This matched-update command supports one device and process only.")
    if model_factory is None and importlib.metadata.version("ultralytics") != ULTRALYTICS_VERSION:
        raise RuntimeError(f"Install the pinned backend: pip install -e '.[baseline,tracking]' "
                           f"(Ultralytics {ULTRALYTICS_VERSION}).")
    effective = copy.deepcopy(plan["config"])
    effective["experiment"]["name"] = plan["run_name"]
    effective["model"]["starting_checkpoint"] = plan["starting_checkpoint"]
    effective["model"]["starting_checkpoint_sha256"] = BASELINE_SHA256
    if device is not None:
        effective["training"]["device"] = device
    options = baseline._tracking_options(
        effective, tracking, wandb_project, wandb_entity, "synthetic-finetuning"
    )
    torch_module = torch_module or baseline._load_torch()
    selected_device = baseline.select_device(effective["training"]["device"], torch_module)
    arguments = _arguments(effective, selected_device)
    run = baseline._new_run(output, plan["run_name"])
    report_file = run / "run.json"
    state = {"observed_optimizer_updates": 0, "observed_draws": 0, "image_draws": Counter()}
    report = {
        "status": "initialising", "stage": "synthetic-finetuning", "run_dir": str(run),
        "run_name": plan["run_name"], "collection_size": collection_size,
        "validation_source_kind": plan["validation_source_kind"],
        "validation_image_count": plan["validation_image_count"],
        "started_at": baseline._utc_now(), "test_split_used": False,
        "starting_checkpoint": plan["starting_checkpoint"],
        "starting_checkpoint_sha256": BASELINE_SHA256,
        "class_names": {"0": "duck"}, "resume": False, "fresh_optimiser": True,
        "sampling": copy.deepcopy(plan["sampling"]), "exposure": plan["exposure"].copy(),
        "provenance": plan["provenance"].copy(), "training_arguments": arguments,
        "tracking": {"mode": options["mode"]},
    }
    report["provenance"]["comparison_fingerprint"] = _comparison_fingerprint(plan, arguments)
    sources = plan["source_audits"]
    selected = sources["synthetic_100"] if collection_size == 100 else sources["synthetic_55"]
    image_ids = [record["id"] for record in selected["records"]]
    audit = _combined_audit(plan)
    for key in ("dataset_fingerprint", "dataset_manifest_sha256", "review_fingerprint",
                "review_manifest_sha256"):
        report[key] = audit[key]
    baseline._write_json(report_file, report)
    tracker = None
    try:
        snapshot = run / "input-baseline.pt"
        shutil.copyfile(_checkpoint(checkpoint), snapshot)
        _checkpoint(snapshot)
        report["run_starting_checkpoint"] = str(snapshot)
        data_yaml = _write_data(run, plan)
        report["run_dataset_yaml"] = str(data_yaml)
        baseline._write_json(run / "dataset-audit.json", audit)
        effective["resolved_training_arguments"] = arguments
        (run / "effective-config.yaml").write_text(
            yaml.safe_dump(effective, sort_keys=False), "utf-8"
        )
        report.update(baseline._capture_environment(run, torch_module, selected_device))
        factory = model_factory or baseline._model_factory(run)
        model = factory(str(snapshot))
        if getattr(model, "task", None) != "detect" or getattr(model, "names", None) not in (
            {0: "duck"}, {"0": "duck"}, ["duck"],
        ):
            raise ValueError("The starting checkpoint must be a single-class duck detector.")
        _checkpoint(Path(getattr(model, "ckpt_path", None) or snapshot))
        trainer = (trainer_factory or _fixed_budget_trainer)(plan, state)
        report["status"] = "training"
        baseline._write_json(report_file, report)
        tracker = baseline._start_tracking(run, effective, audit, report)
        if tracker:
            tracker.attach(model)
            report["tracking"] = tracker.info()
        model.train(
            trainer=trainer, data=str(data_yaml), project=str(run), name="train",
            exist_ok=False, **arguments,
        )
        _sampling_report(report, state, image_ids, run)
        if state["observed_optimizer_updates"] != report["sampling"]["planned_optimizer_updates"]:
            raise RuntimeError("Training ended without completing exactly the planned update budget.")
        if state["observed_draws"] != report["sampling"]["planned_draws"]:
            raise RuntimeError("Training did not process exactly the planned full-batch image count.")
        if (set(state["image_draws"]) - set(image_ids)
                or sum(state["image_draws"].values()) != state["observed_draws"]):
            raise RuntimeError("Per-image exposure does not match the audited training draws.")
        for name in ("best", "last"):
            path = run / f"train/weights/{name}.pt"
            if not path.is_file():
                raise RuntimeError(f"Trainer did not produce train/weights/{name}.pt.")
            report[f"{name}_checkpoint"] = str(path)
            report[f"{name}_checkpoint_sha256"] = baseline._hash_file(path)
        best = Path(report["best_checkpoint"])
        report["validation"] = baseline._validate_model(
            factory(str(best)), run, data_yaml, arguments, best
        )
        report["validation"].update(
            source_kind=plan["validation_source_kind"],
            image_count=plan["validation_image_count"],
            dataset_fingerprint=plan["provenance"]["validation_fingerprint"],
        )
        baseline._write_json(run / "validation.json", report["validation"])
        _verify_frozen_inputs(plan)
        report["validation_report"] = str(run / "validation.json")
        report["status"] = "complete"
        report["completed_at"] = baseline._utc_now()
        if tracker:
            tracker.finish(report)
            report["tracking"] = tracker.info()
        baseline._write_json(report_file, report)
        return report
    except BaseException as error:
        report["status"] = "interrupted" if isinstance(error, KeyboardInterrupt) else "failed"
        report["error"] = f"{type(error).__name__}: {error}"
        report["ended_at"] = baseline._utc_now()
        _sampling_report(report, state, image_ids, run)
        if tracker:
            tracker.finish(report)
            report["tracking"] = tracker.info()
        baseline._write_json(report_file, report)
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("plan", "train"):
        command = commands.add_parser(name, help="Audit inputs" if name == "plan" else "Fine-tune B0")
        command.add_argument("--collection-size", type=int, choices=(55, 100), required=True)
        command.add_argument("--synthetic-55", type=Path, required=True)
        command.add_argument("--synthetic-100", type=Path)
        command.add_argument("--validation", type=Path, required=True)
        command.add_argument(
            "--validation-kind", choices=("synthetic", "real"),
            help="Validation source kind; defaults to synthetic in the shared configuration.",
        )
        command.add_argument("--checkpoint", type=Path, default=DEFAULT_CHECKPOINT)
        command.add_argument("--config", type=Path)
        if name == "train":
            command.add_argument("--device", choices=("auto", "cpu", "mps", "0", "cuda:0"))
            command.add_argument("--output", type=Path, default=Path("outputs/synthetic-finetuning"))
            command.add_argument("--tracking", choices=("disabled", "online", "offline"))
            command.add_argument("--wandb-project")
            command.add_argument("--wandb-entity")
    args = vars(parser.parse_args(argv))
    command = args.pop("command")
    try:
        report = train_finetuning(**args) if command == "train" else plan_finetuning(**args)
        print(json.dumps(report, indent=2, allow_nan=False))
    except KeyboardInterrupt:
        print("Interrupted. Completed files and run.json were retained.", file=sys.stderr)
        return 130
    except (ValueError, TypeError, KeyError, OSError, RuntimeError,
            importlib.metadata.PackageNotFoundError) as error:
        print(f"Fine-tuning error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
