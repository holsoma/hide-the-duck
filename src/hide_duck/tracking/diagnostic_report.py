"""Local and CoreWeave W&B reports for diagnostic development evidence."""

from __future__ import annotations

import html
import json
import os
import shutil
import uuid
from pathlib import Path

from hide_duck.config import load_environment
from hide_duck.data.dataset import _canonical_hash
from hide_duck.data.diagnostic import LIBRARY_GROUP
from hide_duck.detection import baseline, compare
from hide_duck.tracking.wandb import WandbStartError


def load_results(paths: list[Path]) -> list[dict]:
    records = []
    for path in paths:
        record = compare._read(path)
        if (record.get("format") != "hide-the-duck-diagnostic-evaluation"
                or record.get("status") != "complete"
                or record.get("role") not in {"B0", "B1"}
                or record.get("test_split_used") is not False):
            raise ValueError("Reports require completed B0/B1 diagnostic results.")
        if baseline._hash_file(path.parent / "predictions.json") != record["prediction_sha256"]:
            raise ValueError("Saved diagnostic predictions have changed.")
        records.append(record)
    if not records or len({r["role"] for r in records}) != len(records):
        raise ValueError("Supply one result for each model role.")
    first = records[0]
    for record in records[1:]:
        if any(record[k] != first[k] for k in
               ("dataset_fingerprint", "review_fingerprint", "settings")):
            raise ValueError("Compare models on identical diagnostic data, reviews and settings.")
    return records


def _number(value) -> str:
    return "n/a" if value is None else f"{value:.3f}"


def markdown(summary: dict) -> str:
    lines = ["# B0 and B1: diagnostic failures", "",
             "**Provisional annotation evidence.**" if summary["provisional"] else
             "Independent annotation review recorded.", "",
             ("80 images, 75 labelled instances, ten negative images and ten recorded groups. "
             "The sealed final test has not been used. B1 results appear only after training "
             "and evaluation have completed."), "", summary["threshold_basis"], "",
             ("AP uses confidence 0.001 and a confidence sweep. Fixed counts use confidence "
             "0.25, one-to-one matching at IoU 0.50, NMS IoU 0.70 and image size 640."), "",
             "| Model | AP50 | AP50-95 | Precision | Recall | Missed ducks | False boxes | Negative images with false boxes |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for role, result in summary["models"].items():
        m = {**result["ap"], **result["fixed"]["overall"]}
        lines.append(f"| {role} | {_number(m['map50'])} | {_number(m['map50_95'])} | "
                     f"{_number(m['precision'])} | {_number(m['recall'])} | {m['fn']} | "
                     f"{m['fp']} | {m['false_positive_negative_images']}/{m['negative_images']} |")
    if summary.get("release_version") == "v2":
        lines += ["", "## Library 1 blue ducks", "",
                  "Seven Library 1 photographs contain digitally recoloured ducks. Shot 8 is "
                  "the original empty shelf. The other nine groups contain 72 original images. "
                  "All 80 labels come from v1. Independent annotation review is pending.", ""]
        for role, result in summary["models"].items():
            group = result["fixed"]["by_group"][LIBRARY_GROUP]
            boxes = "box" if group["fp"] == 1 else "boxes"
            lines.append(f"{role} detected {group['tp']} of the {group['objects']} labelled blue ducks "
                         f"at confidence 0.25. It missed {group['fn']} and produced {group['fp']} "
                         f"false {boxes} across the eight Library 1 images.")
        lines += ["", "In production, teams update the diagnostic set frequently as requirements change "
                  "or new cases appear in use. Library 1 illustrates a requirement to detect rubber ducks "
                  "across colours. The blue duck belongs to the existing duck class and introduces a colour "
                  "variation that B0 was not explicitly trained to recognise. Keeping each diagnostic version "
                  "allows the team to compare successive detectors on the same images."]
    lines += ["", "## Failure points by primary category", "",
              ("Each image has one primary category. Additional conditions can overlap. "
              "These differences do not isolate lighting, scale or occlusion as causes."), "",
              "| Model | Category | Images | Objects | Recorded groups | Recall | Missed | False boxes |",
              "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for role, result in summary["models"].items():
        for category, m in result["fixed"]["by_category"].items():
            if m["images"]:
                lines.append(f"| {role} | {category} | {m['images']} | {m['objects']} | "
                             f"{m['groups']} | {_number(m['recall'])} | {m['fn']} | {m['fp']} |")
    lines += ["", "## Box placement and misses", "",
              ("A missed annotation is classed as poor placement when an unmatched prediction "
              "overlaps it at IoU 0.10 to below 0.50. Other misses have no such overlap. "
              "These are observations against the current labels, not established causes."), ""]
    for role, result in summary["models"].items():
        poor = sum(r["poor_placement_objects"] for r in result["errors"])
        absent = sum(r["no_overlap_objects"] for r in result["errors"])
        lines.append(f"- {role}: {poor} missed instances with a poorly placed box; "
                     f"{absent} missed instances without an overlapping prediction at this threshold.")
    if summary.get("paired_changes"):
        p = summary["paired_changes"]
        lines += ["", "## Paired B1 changes", "",
                  (f"Images with fewer missed ducks: {p['fewer_misses']}. "
                  f"Images with more missed ducks: {p['more_misses']}. "
                  f"Images with fewer false boxes: {p['fewer_false_boxes']}. "
                  f"Images with more false boxes: {p['more_false_boxes']}."), "",
                  ("No independent-group confidence interval is claimed because the annotation "
                  "notes identify shared setups across recorded groups.")]
    lines += ["", "## Annotation and grouping limits", ""]
    if summary.get("annotator_review"):
        lines += [("Amos confirmed checking all 80 annotations on 16 November 2026. "
                   "The draft notes are historical; independent review is still pending."), ""]
    lines += [f"- {text}" for text in summary["limitations"]]
    lines += ["", "## Model and data identity", "",
              f"Diagnostic fingerprint: `{summary['dataset_fingerprint']}`", "",
              f"Review counts: `{json.dumps(summary['review_counts'], sort_keys=True)}`", ""]
    for role, model in summary["models"].items():
        lines.append(f"- {role} checkpoint: `{model['checkpoint_sha256']}`; "
                     f"predictions: `{model['prediction_sha256']}`.")
        if model.get("training"):
            training = model["training"]
            lines += ["", f"### {role} training", ""]
            if counts := training.get("image_counts"):
                lines.append(f"The run used {counts['train']} reviewed real training images "
                             f"and {counts['val']} reviewed real validation images.")
            if edited := training.get("edited_training_photographs"):
                lines.append(f"The training set includes {edited} lightly edited photographs.")
            if metrics := training.get("validation_metrics"):
                lines += ["", "Best checkpoint on real validation", "",
                          "| Precision | Recall | mAP50 | mAP50-95 |",
                          "| ---: | ---: | ---: | ---: |",
                          "| " + " | ".join(f"{metrics[key]:.3f}" for key in
                                            ("precision", "recall", "map50", "map50_95")) + " |", ""]
            lines += ["The real validation set determines the best checkpoint.", "",
                      f"Training data fingerprint: `{training['dataset_fingerprint']}`", "",
                      "```json", json.dumps(training["arguments"], indent=2), "```"]
            if training.get("run_url"):
                lines += ["", f"[Training run]({training['run_url']})"]
    return "\n".join(lines) + "\n"


def write_report(paths: list[Path], output: Path) -> dict:
    records = load_results(paths)
    output.mkdir(parents=True, exist_ok=True)
    first = records[0]
    summary = {key: first[key] for key in (
        "dataset_fingerprint", "review_fingerprint", "review_counts", "settings", "counts",
        "threshold_basis", "test_split_used")}
    summary.update(format="hide-the-duck-diagnostic-report", version=1,
                   release_version=first["inventory"].get("release_version", "v1"),
                   provisional=any(r["provisional"] for r in records),
                   annotator_review=first["inventory"].get("annotator_review"),
                   limitations=first["inventory"]["limitations"], models={})
    galleries = []
    for path, record in zip(paths, records):
        role = record["role"]
        public = {key: record[key] for key in (
            "checkpoint_sha256", "prediction_sha256", "evaluation_fingerprint", "ap", "fixed",
            "errors", "completed_at", "versions")}
        public["device"] = record["hardware"]["selected_device"]
        public["training"] = None
        if record.get("training"):
            source = record["training"]
            public["training"] = {k: source[k] for k in (
                "run_url", "dataset_fingerprint", "starting_checkpoint_sha256", "arguments", "history")}
            if "image_counts" in source:
                public["training"]["image_counts"] = source["image_counts"]
            if "edited_training_photographs" in source:
                public["training"]["edited_training_photographs"] = source["edited_training_photographs"]
            if metrics := source.get("validation", {}).get("metrics"):
                public["training"]["validation_metrics"] = {
                    k: metrics[k] for k in ("precision", "recall", "map50", "map50_95")}
        summary["models"][role] = public
        target = output / role.lower()
        target.mkdir(exist_ok=True)
        shutil.copyfile(path.parent / "predictions.json", target / "predictions.json")
        shutil.copyfile(path.parent / "per-image.csv", target / "per-image.csv")
        cards = []
        for example in record["examples"]:
            source = path.parent / example["path"]
            name = Path(example["path"]).name
            shutil.copyfile(source, target / name)
            caption = (f"{example['primary_category']}, shot {example['shot']}: "
                       f"{example['missed_objects']} missed, {example['false_boxes']} false boxes")
            cards.append(f'<figure><img loading="lazy" src="{role.lower()}/{name}" '
                         f'alt="{html.escape(caption)}"><figcaption>{html.escape(caption)}<br>'
                         f'<small>{example["image_id"][:16]} / '
                         f'{html.escape(example["capture_group"])}</small></figcaption></figure>')
        galleries.append(f"<h2>{role}: all 80 images</h2><div class='gallery'>" + "".join(cards) + "</div>")
    if set(summary["models"]) == {"B0", "B1"}:
        left, right = (summary["models"][r]["fixed"]["per_image"] for r in ("B0", "B1"))
        right = {r["image_id"]: r for r in right}
        if set(right) != {r["image_id"] for r in left}:
            raise ValueError("Paired report image identities differ.")
        summary["paired_changes"] = {
            "fewer_misses": sum(right[r["image_id"]]["fn"] < r["fn"] for r in left),
            "more_misses": sum(right[r["image_id"]]["fn"] > r["fn"] for r in left),
            "fewer_false_boxes": sum(right[r["image_id"]]["fp"] < r["fp"] for r in left),
            "more_false_boxes": sum(right[r["image_id"]]["fp"] > r["fp"] for r in left),
        }
    baseline._write_json(output / "summary.json", summary)
    text = markdown(summary)
    (output / "report.md").write_text(text, "utf-8")
    (output / "report.html").write_text(
        '<!doctype html><html lang="en-GB"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>B0/B1 diagnostic evidence</title><style>'
        'body{font:16px system-ui;max-width:1400px;margin:32px auto;padding:0 20px;background:#f5f4ee;color:#16231d}'
        'pre{white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.5}.gallery{display:grid;'
        'grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:20px}figure{margin:0}'
        'img{width:100%;height:320px;object-fit:contain;background:#17231e}small{overflow-wrap:anywhere}'
        '</style><main><pre>' + html.escape(text) + '</pre><h2>Image evidence</h2>'
        '<p>Cyan: current annotation. Orange: prediction at confidence 0.25 or above. '
        'All successes and failures are retained. Pending annotations need review.</p>'
        + "".join(galleries) + '</main></html>', "utf-8")
    return summary


def publish_report(output: Path, *, sdk=None, reports_sdk=None) -> dict:
    """Update this report after B1; retain a receipt to prevent duplicate publication."""
    summary = compare._read(output / "summary.json")
    digest = _canonical_hash(summary)
    receipt_path = output / "publication.json"
    version = summary.get("release_version", "v1")
    reference_path = baseline.ROOT / f"experiments/diagnostic-{version}/report-reference.json"
    if not reference_path.exists():
        reference_path = baseline.ROOT / "experiments/diagnostic-v1/report-reference.json"
    previous = (compare._read(receipt_path) if receipt_path.exists() else
                compare._read(reference_path) if reference_path.exists() else {})
    if previous.get("status") == "published" and previous.get("summary_sha256") == digest:
        return previous
    if previous and previous.get("status") not in {"published", "init_failed"}:
        raise ValueError("Inspect the incomplete publication.json and remote run before retrying.")
    load_environment()
    if sdk is None:
        import wandb as sdk
    if reports_sdk is None:
        import wandb_workspaces.reports.v2 as reports_sdk
    entity = os.getenv("WANDB_ENTITY") or "monkeyyey-singapore-institute-of-technology"
    project = os.getenv("WANDB_PROJECT") or "hide-the-duck"
    if previous and (previous["entity"] != entity or previous["project"] != project):
        raise ValueError("The saved report belongs to a different W&B destination.")
    retry_init = previous.get("status") == "init_failed" and previous["summary_sha256"] == digest
    target_url = previous.get("report_url") or previous.get("previous_report_url")
    publication_id = previous["publication_id"] if retry_init else uuid.uuid4().hex
    receipt = {"status": "publishing", "summary_sha256": digest, "entity": entity,
               "project": project, "publication_id": publication_id,
               "previous_report_url": target_url}
    baseline._write_json(receipt_path, receipt)
    run = None
    try:
        run = sdk.init(project=project, entity=entity, mode="online", dir=str(output.resolve()),
                       id=receipt["publication_id"], resume="allow",
                       name=f"diagnostic-{'-'.join(summary['models'])}-{digest[:8]}",
                       job_type="diagnostic-evaluation", config={
                           "diagnostic_publication_id": receipt["publication_id"],
                           "dataset_fingerprint": summary["dataset_fingerprint"],
                           "settings": summary["settings"], "provisional": summary["provisional"],
                           "test_split_used": False},
                       settings=sdk.Settings(init_timeout=30, console="off", disable_code=True))
        receipt.update(entity=run.entity, run_id=run.id, run_url=run.url)
        baseline._write_json(receipt_path, receipt)
        rows = []
        for role, model in summary["models"].items():
            for key, value in {**model["ap"], **model["fixed"]["overall"]}.items():
                if type(value) in (int, float):
                    run.summary[f"{role}/{key}"] = value
            for category, values in model["fixed"]["by_category"].items():
                if values["images"]:
                    rows.append([role, category, *(values[k] for k in
                                ("images", "objects", "groups", "recall", "fn", "fp"))])
            if model.get("training"):
                for row in model["training"]["history"]:
                    run.log({f"{role}/{key}": value for key, value in row.items()})
        run.log({"diagnostic_categories": sdk.Table(
            columns=["model", "category", "images", "objects", "groups", "recall", "missed", "false_boxes"],
            data=rows)})
        artefact = sdk.Artifact(f"diagnostic-{digest[:12]}", type="evaluation",
                               metadata={"provisional": summary["provisional"], "test_split_used": False})
        # External tracking receives aggregate results only. Photographs, per-image
        # predictions and review notes stay in local evidence and the separate release.
        aggregate = {k: summary[k] for k in ("dataset_fingerprint", "review_counts", "settings",
                                             "counts", "provisional", "test_split_used")}
        aggregate["release_version"] = version
        aggregate["models"] = {
            role: {"checkpoint_sha256": model["checkpoint_sha256"], "ap": model["ap"],
                   "fixed": {key: model["fixed"][key] for key in
                             ("overall", "by_category", "by_scene", "by_tag")},
                   "training": model.get("training")}
            for role, model in summary["models"].items()}
        if version == "v2":
            for role, model in summary["models"].items():
                aggregate["models"][role]["library_1"] = model["fixed"]["by_group"][LIBRARY_GROUP]
        baseline._write_json(output / "aggregate-summary.json", aggregate)
        for name in ("aggregate-summary.json", "report.md"):
            artefact.add_file(str(output / name), name=name)
        run.log_artifact(artefact).wait(timeout=45)
        runset = reports_sdk.Runset(entity=run.entity, project=project,
                                   filters=f"Config('diagnostic_publication_id') == '{receipt['publication_id']}'")
        panels = []
        if summary["models"].get("B1", {}).get("training"):
            panels.append(reports_sdk.LinePlot(title="B1 real validation during training", x="B1/epoch",
                          y=["B1/metrics/mAP50(B)", "B1/metrics/mAP50-95(B)"]))
        blocks = [reports_sdk.MarkdownBlock(text=(output / "report.md").read_text("utf-8")),
                  reports_sdk.PanelGrid(runsets=[runset], panels=panels)]
        if target_url:
            report = reports_sdk.Report.from_url(target_url)
            report.blocks = blocks
        else:
            report = reports_sdk.Report(entity=run.entity, project=project,
                title="Hide the Duck: B0 and B1 diagnostic failures",
                description="Versioned diagnostic data, category errors and paired B0/B1 evidence. "
                            "Final-test data is not used.", blocks=blocks)
        report.save()
        receipt.update(status="published", report_url=report.url.replace("\\", "/"),
                       completed_at=baseline._utc_now())
        baseline._write_json(receipt_path, receipt)
    except Exception as error:
        receipt.update(status="init_failed" if run is None else "failed", error_type=type(error).__name__)
        baseline._write_json(receipt_path, receipt)
        if run is None:
            raise WandbStartError(
                f"W&B could not open a report run in {entity}/{project} ({type(error).__name__}). "
                "Verify your W&B login and project write access.") from error
        raise
    finally:
        if run is not None:
            run.finish(exit_code=0 if receipt["status"] == "published" else 1)
    return receipt
