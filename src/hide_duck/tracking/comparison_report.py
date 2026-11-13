"""Create local comparison records and explicitly publish a completed W&B Report."""

from __future__ import annotations

import csv
import html
import json
import math
import os
import re
import uuid
from pathlib import Path
from typing import Any

from hide_duck.config import load_environment
from hide_duck.detection import baseline
from hide_duck.tracking.wandb import _public_run_details

ROLES = ("B0", "SF55", "SF100")
METRICS = ("map50_95", "map50", "precision", "recall", "f1", "negative_image_false_positive_rate")


def _load(path: Path) -> dict:
    record = json.loads(path.read_text("utf-8"))
    if (
        record.get("format") != "hide-the-duck-three-model-comparison"
        or record.get("status") != "complete"
        or set(record.get("models", {})) != set(ROLES)
        or record.get("test_split_used") is not True
    ):
        raise ValueError("Only a completed three-model real-test comparison can be reported.")
    for role, model in record["models"].items():
        name = model.get("prediction_file")
        if (
            not isinstance(name, str)
            or Path(name).name != name
            or name != f"{role.lower()}-predictions.json"
        ):
            raise ValueError("A prediction file must be the recorded local file for its model.")
        if baseline._hash_file(path.parent / name) != model.get("prediction_sha256"):
            raise ValueError("Saved predictions changed after evaluation.")
        for value in (
            *model["ap"].values(),
            *(model["fixed"]["overall"].get(key) for key in METRICS[2:]),
        ):
            if value is not None and (type(value) not in (int, float) or not math.isfinite(value)):
                raise ValueError("Comparison metrics must be finite or explicitly unavailable.")
    return record


def _number(value: Any) -> str:
    return "unavailable" if value is None else f"{value:.4f}"


def _safe_run_url(value: Any) -> str | None:
    return (
        value
        if isinstance(value, str)
        and re.fullmatch(
            r"https://wandb\.ai/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/runs/[A-Za-z0-9_-]+", value
        )
        else None
    )


def public_summary(record: dict) -> dict:
    """Exclude image identities, capture-group names, local paths and reviewer details."""
    models = {}
    for role in ROLES:
        model = record["models"][role]
        training = model["training"]
        details = _public_run_details(training)
        models[role] = {
            "checkpoint_sha256": model["checkpoint_sha256"],
            "prediction_sha256": model["prediction_sha256"],
            "ap": model["ap"],
            "fixed": {key: model["fixed"][key]
                      for key in ("overall", "by_scene", "by_category", "by_tag")
                      if key in model["fixed"]},
            "training": {
                "images": training["images"],
                "source_kind": training["source_kind"],
                "selected_sampling_epoch": training.get("selected_sampling_epoch"),
                "selected_optimizer_updates": training.get("selected_optimizer_updates"),
                "historical_validation_images": training.get("historical_validation_images"),
                "historical_epochs_recorded": training.get("historical_epochs_recorded"),
                "tracking_url": _safe_run_url(training.get("tracking_url")),
                **details,
            },
        }
    return {
        "format": record["format"],
        "version": record["version"],
        "status": "complete",
        "evaluation_fingerprint": record["evaluation_fingerprint"],
        "settings": record["settings"],
        "test_counts": record["test_counts"],
        "test_fingerprint": record["identity"]["test"]["dataset_fingerprint"],
        "test_split_used": True,
        "metric_note": record["metric_note"],
        "models": models,
        "differences": record["differences"],
        "training_history": record["training_history"],
        "versions": record.get("versions", {}),
        "git_commit": record.get("git", {}).get("commit"),
        "device": record.get("hardware", {}).get("selected_device"),
        "limitations": record["limitations"],
    }


def _markdown(summary: dict) -> str:
    settings = summary["settings"]
    lines = [
        "# Duck detector: baseline and synthetic fine-tuning",
        "",
        (
            "B0 is the saved real-image baseline. SF55 and SF100 independently start from B0, "
            "using 55 and 100 synthetic training images. The 55 images are fixed within the 100."
        ),
        "",
        (
            "Both fine-tuned models use the same 50 synthetic validation images. "
            f"The primary checkpoint policy is `{settings['checkpoint_policy']}`. "
            f"All three models are evaluated on {summary['test_counts']['images']} real test images "
            f"from {summary['test_counts']['groups']} capture groups."
        ),
        "",
        (
            f"Shared confidence: {settings['confidence']}; matching IoU: {settings['match_iou']}; "
            f"AP confidence floor: {settings['confidence_floor']}; NMS IoU: {settings['nms_iou']}; "
            f"image size: {settings['image_size']}; maximum detections: {settings['max_detections']}."
        ),
        "",
        "| Model | AP50-95 | AP50 | Precision | Recall | F1 | Negative-image false-positive rate |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for role in ROLES:
        model = summary["models"][role]
        metrics = {**model["ap"], **model["fixed"]["overall"]}
        lines.append(f"| {role} | " + " | ".join(_number(metrics[key]) for key in METRICS) + " |")
    lines.extend(
        [
            "",
            summary["metric_note"],
            "",
            "## Scene breakdowns",
            "",
            "The scene subsets overlap: a multiple-duck image may also carry an occlusion condition.",
            "",
            "| Model | Scene | Images | Objects | Groups | Recall |",
            "| --- | --- | ---: | ---: | ---: | ---: |",
        ]
    )
    for role in ROLES:
        for scene, metrics in summary["models"][role]["fixed"]["by_scene"].items():
            lines.append(
                f"| {role} | {scene} | {metrics['images']} | {metrics['objects']} | "
                f"{metrics['groups']} | {_number(metrics['recall'])} |"
            )
    for key, title, note in (
        ("by_category", "Primary photo categories",
         "Each photo appears once. Unassigned includes older records without a primary category."),
        ("by_tag", "Additional condition tags",
         "Tag subsets overlap. These are image conditions, not per-duck visibility measurements."),
    ):
        if not any(key in summary["models"][role]["fixed"] for role in ROLES):
            continue
        lines.extend(["", f"## {title}", "", note, "",
                      "| Model | Category | Images | Objects | Groups | Recall | Missed ducks | False boxes | Negative-image false-positive rate |",
                      "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"])
        for role in ROLES:
            for category, metrics in summary["models"][role]["fixed"].get(key, {}).items():
                lines.append(
                    f"| {role} | {category} | {metrics['images']} | {metrics['objects']} | "
                    f"{metrics['groups']} | {_number(metrics['recall'])} | {metrics['fn']} | "
                    f"{metrics['fp']} | {_number(metrics['negative_image_false_positive_rate'])} |"
                )
    lines.extend(
        [
            "",
            "## Paired differences",
            "",
            (
                "Differences are later model minus earlier model. "
                "Recall intervals resample the same real capture groups for both models. "
                "They describe test sampling and do not cover training-seed uncertainty."
            ),
            "",
            "| Comparison | AP50-95 change | Recall change | Recall 95% interval |",
            "| --- | ---: | ---: | --- |",
        ]
    )
    for name, difference in summary["differences"].items():
        interval = difference["paired_group_bootstrap_95_percent"].get("recall")
        bounds = (
            f"{interval['lower']:.4f} to {interval['upper']:.4f}" if interval else "unavailable"
        )
        lines.append(
            f"| {name} | {_number(difference['point_difference']['map50_95'])} | "
            f"{_number(difference['point_difference']['recall'])} | {bounds} |"
        )
    lines.extend(
        [
            "",
            "## Training and provenance",
            "",
            "| Model | Training images | Additional updates | Selected checkpoint update |",
            "| --- | ---: | ---: | ---: |",
        ]
    )
    for role in ROLES:
        training = summary["models"][role]["training"]
        updates = training.get("sampling", {}).get("observed_optimizer_updates", 0)
        lines.append(
            f"| {role} | {training['images']} | {updates} | "
            f"{training.get('selected_optimizer_updates') or 'not recorded'} |"
        )
    lines.extend(
        [
            "",
            (
                "B0 training curves use its historical real validation images. "
                "SF55 and SF100 curves use the shared synthetic validation images. "
                "These validation curves do not measure performance on the same population."
            ),
            "",
        ]
    )
    for role in ROLES:
        training = summary["models"][role]["training"]
        if training.get("tracking_url"):
            lines.append(f"[{role} training run]({training['tracking_url']})\n")
    lines.extend(
        [
            "",
            f"Evaluation fingerprint: `{summary['evaluation_fingerprint']}`.",
            "",
            f"Real test fingerprint: `{summary['test_fingerprint']}`.",
            "",
        ]
    )
    for role in ROLES:
        lines.append(
            f"{role} checkpoint SHA-256: `{summary['models'][role]['checkpoint_sha256']}`.\n"
        )
    lines.extend(["## Limits of the comparison", ""])
    lines.extend(f"- {note}" for note in summary["limitations"])
    return "\n".join(lines) + "\n"


def write_local_report(comparison: Path) -> dict:
    path = Path(comparison).expanduser().resolve()
    record = _load(path)
    summary = public_summary(record)
    baseline._write_json(path.parent / "comparison-public.json", summary)
    baseline._write_json(path.parent / "training-history.json", summary["training_history"])
    markdown = _markdown(summary)
    (path.parent / "report.md").write_text(markdown, "utf-8")
    with (path.parent / "metrics.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(
            stream, fieldnames=("model", *METRICS, "images", "objects", "groups")
        )
        writer.writeheader()
        for role in ROLES:
            metrics = {
                **summary["models"][role]["ap"],
                **summary["models"][role]["fixed"]["overall"],
            }
            writer.writerow({"model": role, **{key: metrics[key] for key in writer.fieldnames[1:]}})
    # A self-contained HTML copy remains usable without the optional reporting packages.
    (path.parent / "report.html").write_text(
        '<!doctype html><html lang="en"><meta charset="utf-8"><title>Duck detector comparison</title>'
        "<style>body{max-width:1100px;margin:3rem auto;padding:1rem;font:16px/1.5 system-ui}"
        "pre{white-space:pre-wrap;overflow-wrap:anywhere}</style><body><pre>"
        + html.escape(markdown)
        + "</pre></body></html>",
        "utf-8",
    )
    return summary


def publish_comparison(
    *,
    comparison: Path,
    wandb_project: str = "hide-the-duck",
    wandb_entity: str | None = None,
    sdk: Any = None,
    reports_sdk: Any = None,
) -> dict:
    """Upload aggregate evidence and create one Report; preserve local evidence on failure."""
    path = Path(comparison).expanduser().resolve()
    summary = public_summary(_load(path))
    comparison_sha256 = baseline._hash_file(path)
    load_environment()
    project = wandb_project or os.getenv("WANDB_PROJECT") or "hide-the-duck"
    entity = wandb_entity or os.getenv("WANDB_ENTITY") or None
    if entity and entity.startswith("replace-with-"):
        raise ValueError("Replace WANDB_ENTITY or remove its placeholder before publishing.")
    receipt_path = path.parent / "publication.json"
    if receipt_path.exists():
        previous = json.loads(receipt_path.read_text("utf-8"))
        if (
            previous.get("evaluation_fingerprint") != summary["evaluation_fingerprint"]
            or previous.get("comparison_sha256") != comparison_sha256
            or previous.get("project") != project
            or (entity is not None and previous.get("entity") != entity)
        ):
            raise ValueError(
                "The previous publication belongs to different results or a different "
                "destination. Inspect publication.json before publishing again."
            )
        if previous.get("status") == "published":
            return previous
        raise ValueError(
            "An earlier publication attempt exists. Inspect publication.json before retrying "
            "to avoid duplicate remote reports."
        )
    write_local_report(path)
    if sdk is None or reports_sdk is None:
        try:
            import wandb_workspaces.reports.v2 as wr

            import wandb
        except ImportError as error:
            raise RuntimeError(
                "Install reporting support: python -m pip install -e '.[reports]'"
            ) from error
        sdk, reports_sdk = sdk or wandb, reports_sdk or wr
    receipt = {
        "status": "publishing",
        "project": project,
        "entity": entity,
        "publication_id": uuid.uuid4().hex,
        "evaluation_fingerprint": summary["evaluation_fingerprint"],
        "comparison_sha256": comparison_sha256,
        "started_at": baseline._utc_now(),
    }
    baseline._write_json(receipt_path, receipt)
    run = None
    try:
        run = sdk.init(
            project=project,
            entity=entity,
            mode="online",
            dir=str(path.parent),
            name=f"comparison-{summary['evaluation_fingerprint'][:12]}",
            job_type="real-test-comparison",
            config={
                "evaluation_fingerprint": summary["evaluation_fingerprint"],
                "comparison_publication_id": receipt["publication_id"],
                "settings": summary["settings"],
                "test_fingerprint": summary["test_fingerprint"],
                "test_counts": summary["test_counts"],
                "test_split_used": True,
            },
            settings=sdk.Settings(init_timeout=30, console="off", disable_code=True),
        )
        if run is None or getattr(run, "disabled", False):
            raise RuntimeError("W&B did not start an active publication run.")
        receipt.update(entity=run.entity, run_id=run.id, run_url=run.url)
        baseline._write_json(receipt_path, receipt)
        rows = []
        for role in ROLES:
            model = summary["models"][role]
            metrics = {**model["ap"], **model["fixed"]["overall"]}
            rows.append([role, *(metrics[key] for key in METRICS)])
            run.summary.update(
                {
                    f"{role}/{key}": value
                    for key, value in metrics.items()
                    if type(value) in (int, float) and math.isfinite(value)
                }
            )
            run.summary[f"{role}/checkpoint_sha256"] = model["checkpoint_sha256"]
        run.log({"test_comparison": sdk.Table(columns=["model", *METRICS], data=rows)})
        for role, history in summary["training_history"].items():
            for row in history:
                run.log({f"{role}/{key}": value for key, value in row.items()})
        artifact = sdk.Artifact(
            name=f"duck-comparison-{summary['evaluation_fingerprint'][:12]}",
            type="evaluation",
            metadata={
                "test_split_used": True,
                "evaluation_fingerprint": summary["evaluation_fingerprint"],
            },
        )
        for name in (
            "comparison-public.json",
            "metrics.csv",
            "report.md",
            "report.html",
            "training-history.json",
        ):
            artifact.add_file(str(path.parent / name), name=name)
        logged = run.log_artifact(artifact)
        if hasattr(logged, "wait"):
            committed = logged.wait(timeout=30)
            receipt["artifact"] = getattr(committed, "qualified_name", None)
        baseline._write_json(receipt_path, receipt)
        runset = reports_sdk.Runset(
            entity=run.entity,
            project=project,
            filters=f"Config('comparison_publication_id') == '{receipt['publication_id']}'",
        )
        panels = []
        for role in ROLES:
            if summary["training_history"].get(role):
                source = "historical real" if role == "B0" else "synthetic"
                panels.append(
                    reports_sdk.LinePlot(
                        title=f"{role} {source} validation AP",
                        x=f"{role}/epoch",
                        y=[f"{role}/metrics/mAP50(B)", f"{role}/metrics/mAP50-95(B)"],
                    )
                )
        report = reports_sdk.Report(
            entity=run.entity,
            project=project,
            title="Duck detector: B0, SF55 and SF100 on real test images",
            description="Synthetic validation during fine-tuning, followed by one frozen real test comparison.",
            blocks=[
                reports_sdk.MarkdownBlock(text=(path.parent / "report.md").read_text("utf-8")),
                reports_sdk.PanelGrid(runsets=[runset], panels=panels),
            ],
        )
        report.save()
        receipt.update(status="published", report_url=report.url, completed_at=baseline._utc_now())
        baseline._write_json(receipt_path, receipt)
        try:
            run.finish()
        except Exception as shutdown_error:  # noqa: BLE001 - The report already exists.
            receipt["shutdown_error_type"] = type(shutdown_error).__name__
            baseline._write_json(receipt_path, receipt)
        return receipt
    except Exception as error:
        receipt.update(
            status="failed", error_type=type(error).__name__, ended_at=baseline._utc_now()
        )
        baseline._write_json(receipt_path, receipt)
        if run is not None:
            try:
                run.finish(exit_code=1)
            except Exception as shutdown_error:  # noqa: BLE001 - Keep the original failure.
                receipt["shutdown_error_type"] = type(shutdown_error).__name__
                baseline._write_json(receipt_path, receipt)
        raise RuntimeError(
            "Report publication failed; local results and publication.json were retained. "
            "Inspect the recorded remote run before retrying."
        ) from error
