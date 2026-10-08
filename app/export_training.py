"""Export a completed baseline's public validation metrics and plots for the site."""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import shutil
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "app" / "site" / "assets" / "training"
DEFAULT_REPORT_EMBED_URL = (
    "https://forge.coreweave.com/wandb/monkeyyey-singapore-institute-of-technology/"
    "hide-the-duck/reports/Hide-the-Duck-real-image-pilot-baseline--VmlldzoxODA3MTIzMg"
    "?accessToken=woy04t801hadqvbo9dwmvgb82flv18uhchzsb3gzc7q3ivine8fzfmg7sb8jbbpq"
)
COREWEAVE_REPORT_PATH = re.compile(
    r"/wandb/monkeyyey-singapore-institute-of-technology/hide-the-duck/reports/[A-Za-z0-9_-]+/?"
)
METRICS = ("precision", "recall", "map50", "map50_95")
PLOTS = (
    ("train/results.png", "results.png", "Training losses and validation metrics by epoch"),
    ("validation/confusion_matrix.png", "confusion_matrix.png", "Validation confusion matrix"),
    ("validation/BoxPR_curve.png", "BoxPR_curve.png", "Validation precision–recall curve"),
)


def wandb_url(value: str, *, report: bool = False) -> str:
    if not value:
        return ""
    url = urlsplit(value)
    allowed_host = url.netloc == "wandb.ai" and (not report or "/reports/" in url.path)
    coreweave_report = (
        report
        and url.netloc == "forge.coreweave.com"
        and COREWEAVE_REPORT_PATH.fullmatch(url.path) is not None
    )
    if (
        url.scheme != "https" or not (allowed_host or coreweave_report)
        or any(character.isspace() for character in value)
    ):
        raise ValueError(
            "Use an HTTPS wandb.ai URL or a CoreWeave report URL for this Hide the Duck project. "
            "Report embeds require a /reports/ URL."
        )
    return value


def run_file(run: Path, relative: str) -> Path:
    path = (run / relative).resolve()
    if not path.is_relative_to(run):
        raise ValueError(f"Run file resolves outside the run directory: {relative}")
    return path


def read_json(path: Path) -> dict:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise TypeError(f"Expected a JSON object: {path.name}")
    return value


def export_training(
    run: Path, output: Path = DEFAULT_OUTPUT, *, run_url: str | None = None,
    report_embed_url: str = DEFAULT_REPORT_EMBED_URL,
) -> Path:
    """Replace the public summary using an allowlist, never raw run metadata or images."""
    run = run.resolve()
    record = read_json(run_file(run, "run.json"))
    validation = read_json(run_file(run, "validation.json"))
    audit = read_json(run_file(run, "dataset-audit.json"))
    if record.get("status") != "complete" or record.get("stage") != "baseline-real-only":
        raise ValueError("Select a completed real-image baseline training run.")
    if record.get("test_split_used") is not False or validation.get("split") != "val":
        raise ValueError("Only train/validation baseline evidence can be exported here.")
    if audit.get("source_kind") != "real" or record.get("class_names") != {"0": "duck"}:
        raise ValueError("This run must use the reviewed real dataset and a single duck class.")
    metrics = {}
    for key in METRICS:
        value = validation.get("metrics", {}).get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError(f"Missing numeric validation metric: {key}")
        if not math.isfinite(value) or not 0 <= value <= 1:
            raise ValueError(f"Invalid validation metric: {key}")
        metrics[key] = value
    counts = {}
    for split in ("train", "val"):
        counts[split] = {}
        for key in ("images", "objects", "groups", "negatives"):
            value = audit.get("counts", {}).get(split, {}).get(key)
            if type(value) is not int or value < 0:
                raise ValueError(f"Invalid dataset count: {split}/{key}")
            counts[split][key] = value
    with run_file(run, "train/results.csv").open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        reader.fieldnames = [name.strip() for name in reader.fieldnames or []]
        epochs = [int(row["epoch"].strip()) for row in reader]
    if not epochs or min(epochs) < 1:
        raise ValueError("Training history must contain completed epochs.")
    link = wandb_url(run_url if run_url is not None else record.get("tracking", {}).get("url") or "")
    embed = wandb_url(report_embed_url, report=True)
    summary = {
        "schema_version": 1, "status": "complete", "title": "Real-image baseline",
        "split": "val", "epochs_completed": max(epochs), "counts": counts,
        "metrics": metrics, "run_url": link, "report_embed_url": embed, "plots": [],
    }
    for key, value in (
        ("dataset_fingerprint", record.get("dataset_fingerprint")),
        ("checkpoint_sha256", validation.get("checkpoint_sha256")),
    ):
        if isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value):
            summary[key] = value
    copies = []
    for relative, filename, caption in PLOTS:
        source = run_file(run, relative)
        if source.is_file():
            copies.append((source, filename))
            summary["plots"].append({"filename": filename, "caption": caption})
    # Validate every input before replacing the current public summary.
    output.mkdir(parents=True, exist_ok=True)
    for source, filename in copies:
        shutil.copyfile(source, output / filename)
    destination = output / "summary.json"
    destination.write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return destination


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True, help="Completed baseline run directory")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--run-url", help="Override the W&B run link, for example after offline sync")
    parser.add_argument(
        "--report-embed-url", default=DEFAULT_REPORT_EMBED_URL,
        help="Override the configured CoreWeave report with a permitted report iframe src URL",
    )
    args = parser.parse_args()
    try:
        result = export_training(
            args.run, args.output, run_url=args.run_url, report_embed_url=args.report_embed_url,
        )
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.exit(2, f"Cannot export training results: {error}\n")
    print(f"Public training results: {result}")
    print("Reload the local detector page. Commit the public assets to main to publish through Pages.")


if __name__ == "__main__":
    main()
