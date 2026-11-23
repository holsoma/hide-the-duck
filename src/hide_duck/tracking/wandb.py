"""Explicit W&B logging with local outputs retained and other integrations disabled."""

from __future__ import annotations

import csv
import json
import logging
import math
import re
from pathlib import Path, PureWindowsPath
from typing import Any

LOGGER = logging.getLogger(__name__)


class WandbStartError(RuntimeError):
    """W&B could not initialise a run."""


def _public_run_details(report: dict) -> dict:
    """Copy only declared counters and hashes, never raw source audits or paths."""
    def integer(value):
        return type(value) is int and value >= 0

    def number(value):
        return integer(value) or (type(value) is float and math.isfinite(value) and value >= 0)

    def fingerprint(value):
        return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value)

    schemas = {
        "sampling": {
            "policy": lambda value: value == "uniform-with-replacement",
            **{key: integer for key in (
                "batch_size", "batches_per_epoch", "epochs", "planned_optimizer_updates",
                "observed_optimizer_updates", "planned_draws", "observed_draws",
            )},
        },
        "exposure": {
            "expected_draws_per_image": number,
            **{key: integer for key in (
                "minimum_observed_draws", "maximum_observed_draws", "unique_images_sampled",
            )},
        },
        "provenance": {
            **{key: fingerprint for key in (
                "synthetic_fingerprint", "synthetic_55_fingerprint", "validation_fingerprint",
                "comparison_fingerprint", "baseline_sha256",
            )},
            "synthetic_image_count": integer,
            "validation_image_count": integer,
            "validation_source_kind": lambda value: value in ("synthetic", "real"),
            "nested_subset_verified": lambda value: type(value) is bool,
        },
    }
    result = {}
    for section, schema in schemas.items():
        source = report.get(section)
        if not isinstance(source, dict):
            continue
        selected = {key: source[key] for key, valid in schema.items()
                    if key in source and valid(source[key])}
        if selected:
            result[section] = selected
    return result


def public_config(effective: dict, audit: dict, report: dict) -> dict:
    """Select experiment metadata without uploading local directories or review records."""
    model = effective["model"]
    return {
        "experiment": effective["experiment"],
        "model": {
            "architecture": model["architecture"],
            "image_size": model["image_size"],
            "class_names": {"0": "duck"},
            "starting_checkpoint": PureWindowsPath(str(model["starting_checkpoint"])).name,
            "starting_checkpoint_sha256": report.get("starting_checkpoint_sha256"),
        },
        "training": report.get(
            "training_arguments", effective.get("resolved_training_arguments", {})
        ),
        "data": {
            "synthetic_sampling_ratio": effective.get("data", {}).get("synthetic_sampling_ratio", 0),
            "dataset_fingerprint": audit["dataset_fingerprint"],
            "dataset_manifest_sha256": audit.get("dataset_manifest_sha256"),
            "review_fingerprint": audit.get("review_fingerprint"),
            "review_manifest_sha256": audit.get("review_manifest_sha256"),
            "counts": {s: audit["counts"][s] for s in ("train", "val")},
            "conditions": {s: audit.get("conditions", {}).get(s, {}) for s in ("train", "val")},
            "test_split_used": False,
        },
        "versions": report.get("versions", {}),
        "hardware": report.get("hardware", {}),
        "git": {
            "commit": report.get("git", {}).get("commit"),
            "branch": report.get("git", {}).get("branch"),
            "dirty": bool(report.get("git", {}).get("working_tree")),
        },
        **_public_run_details(report),
    }


def _scalars(values: dict) -> dict[str, float]:
    result = {}
    for key, value in values.items():
        if isinstance(value, bool):
            continue
        try:
            number = float(value)
        except (ValueError, TypeError):
            continue
        if math.isfinite(number):
            result[str(key).strip()] = number
    return result


class WandbTracker:
    """Log one training or validation execution to an explicitly requested W&B run."""

    def __init__(
        self,
        directory: Path,
        options: dict,
        effective: dict,
        audit: dict,
        report: dict,
        *,
        sdk: Any = None,
    ) -> None:
        if sdk is None:
            try:
                import wandb as sdk
            except ImportError as error:
                raise RuntimeError(
                    "Install W&B with: python -m pip install -e '.[baseline,tracking]'"
                ) from error
        self.sdk = sdk
        self.directory = directory
        self.options = options
        self.config = public_config(effective, audit, report)
        self.errors: list[str] = []
        self.artifacts: list[dict] = []
        self.last_epoch = 0
        try:
            self.run = sdk.init(
                project=options["project"],
                entity=options.get("entity"),
                name=directory.name,
                mode=options["mode"],
                dir=str(directory),
                job_type=options["job_type"],
                tags=options["tags"],
                config=self.config,
                settings=sdk.Settings(init_timeout=30, console="off", disable_code=True),
            )
        except Exception as error:
            raise WandbStartError(
                f"W&B {options['mode']} logging could not start for "
                f"{options.get('entity') or '(default entity)'}/{options['project']} "
                f"({type(error).__name__}). "
                "Check the W&B SDK's local logs. Online mode requires wandb login "
                "and a valid project/entity. Local run files were retained."
            ) from error
        if self.run is None or self.run.disabled:
            raise WandbStartError("W&B did not start an active run. Check W&B settings.")
        self.run.define_metric("epoch")
        self.run.define_metric("*", step_metric="epoch")

    def info(self) -> dict:
        return {
            "provider": "wandb",
            "mode": self.options["mode"],
            "project": self.options["project"],
            "entity": self.run.entity,
            "run_id": self.run.id,
            "url": self.run.url if self.options["mode"] == "online" else None,
            "sync_directory": str(Path(self.run.dir).parent),
            "artifacts": self.artifacts.copy(),
            "errors": self.errors.copy(),
        }

    def _error(self, operation: str, error: Exception) -> None:
        self.errors.append(f"{operation}: {type(error).__name__}")
        LOGGER.warning(
            "W&B %s failed (%s). Local outputs are retained.", operation, type(error).__name__
        )

    def attach(self, model: Any) -> None:
        model.add_callback("on_fit_epoch_end", self.log_epoch)

    def log_epoch(self, trainer: Any) -> None:
        """Use the written results row; skip the repeated final best-model callback."""
        try:
            path = Path(trainer.csv)
            with path.open(encoding="utf-8", newline="") as stream:
                rows = list(csv.DictReader(stream, skipinitialspace=True))
            if not rows:
                return
            values = _scalars(rows[-1])
            epoch = int(values.get("epoch", 0))
            if epoch <= self.last_epoch:
                return
            self.run.log(values)
            self.last_epoch = epoch
        except Exception as error:  # noqa: BLE001 - SDK errors must preserve training outputs.
            self._error("epoch logging", error)

    def _log_artifact(
        self, name: str, kind: str, files: list[tuple[Path, str]], metadata: dict
    ) -> None:
        if not files:
            return
        artifact = self.sdk.Artifact(name=name, type=kind, metadata=metadata)
        for path, relative_name in files:
            artifact.add_file(str(path), name=relative_name)
        logged = self.run.log_artifact(artifact, aliases=[f"run-{self.run.id}"])
        reference = {"name": name, "type": kind, "version": None, "qualified_name": None}
        self.artifacts.append(reference)
        if self.options["mode"] == "online":
            try:
                committed = logged.wait(timeout=30)
                reference.update(version=committed.version, qualified_name=committed.qualified_name)
            except Exception as error:  # noqa: BLE001 - Version lookup must not stop training.
                self._error("artefact version lookup", error)

    def _outputs(self, report: dict) -> None:
        export = self.directory / "tracking-export"
        export.mkdir(exist_ok=True)
        validation = report.get("validation", {})
        public = {
            "config": self.config,
            "status": report["status"],
            "started_at": report.get("started_at"),
            "completed_at": report.get("completed_at"),
            "best_checkpoint_sha256": report.get("best_checkpoint_sha256"),
            "last_checkpoint_sha256": report.get("last_checkpoint_sha256"),
            "validation": {
                "split": validation.get("split"),
                "source_kind": self.config.get("provenance", {}).get("validation_source_kind"),
                "image_count": self.config.get("provenance", {}).get("validation_image_count"),
                "metrics": validation.get("metrics", {}),
                "checkpoint_sha256": validation.get("checkpoint_sha256"),
                "metric_interpretation": validation.get("metric_interpretation"),
            },
        }
        public_file = export / "report.json"
        public_file.write_text(json.dumps(public, indent=2, allow_nan=False) + "\n", "utf-8")
        files = [(public_file, "report.json")]
        results = self.directory / "train/results.csv"
        if results.is_file():
            files.append((results, "train/results.csv"))
        for phase in ("train", "validation"):
            for path in sorted((self.directory / phase).glob("*.png")):
                if path.name in {
                    "results.png",
                    "confusion_matrix.png",
                    "confusion_matrix_normalized.png",
                } or path.name.endswith("_curve.png"):
                    files.append((path, f"{phase}/{path.name}"))
                    self.run.log({f"plots/{phase}/{path.stem}": self.sdk.Image(str(path))})
        metadata = {
            "dataset_fingerprint": self.config["data"]["dataset_fingerprint"],
            "review_fingerprint": self.config["data"]["review_fingerprint"],
            "git_commit": self.config["git"]["commit"],
            "status": report["status"],
            **_public_run_details(report),
        }
        weights = [
            (self.directory / f"train/weights/{name}.pt", f"{name}.pt") for name in ("best", "last")
        ]
        weights = [(path, name) for path, name in weights if path.is_file()]
        if weights:
            model = self.config["model"]["architecture"]
            dataset = self.config["data"]["dataset_fingerprint"][:12]
            seed = self.config["experiment"]["seed"]
            stage = str(self.config["experiment"].get("stage", "baseline"))
            stage = re.sub(r"[^A-Za-z0-9_.-]+", "-", stage).strip("-")[:100] or "baseline"
            self._log_artifact(f"{model}-{stage}-{dataset}-s{seed}", "model", weights, metadata)
        self._log_artifact(f"{self.directory.name}-results", "evaluation", files, metadata)

    def finish(self, report: dict) -> None:
        """Retain successful training if logging fails; record the tracking failure locally."""
        try:
            details = _public_run_details(report)
            self.config.update(details)
            if details and getattr(self.run, "config", None) is not None:
                try:
                    self.run.config.update(details, allow_val_change=True)
                except Exception as error:  # noqa: BLE001 - Retain outputs if config sync fails.
                    self._error("final configuration logging", error)
            self.run.summary.update({"status": report["status"], "test_split_used": False})
            self.run.summary.update({f"{section}/{key}": value
                                     for section, values in details.items()
                                     for key, value in values.items()})
            self.run.summary.update(
                {
                    f"best_validation/{k}": v
                    for k, v in _scalars(report.get("validation", {}).get("metrics", {})).items()
                }
            )
            self._outputs(report)
        except Exception as error:  # noqa: BLE001 - Optional uploads must preserve local results.
            self._error("output logging", error)
        finally:
            try:
                self.run.finish(exit_code=0 if report["status"] == "complete" else 1)
            except Exception as error:  # noqa: BLE001 - Report SDK shutdown failures locally.
                self._error("finish", error)
