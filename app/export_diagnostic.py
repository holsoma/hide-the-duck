"""Export completed diagnostic evidence to the existing GitHub Pages website."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from hide_duck.detection import baseline
from hide_duck.detection.diagnostic import OVERLAY_STYLE, write_examples
from hide_duck.tracking.diagnostic_report import load_results

ROOT = Path(__file__).resolve().parents[1]
RELEASE_BASE = "https://github.com/holsoma/hide-the-duck/releases/tag/diagnostic-80-"


def export(results: list[Path], report_url: str | None = None, data_root: Path | None = None) -> Path:
    records = load_results(results)
    if not any(record["role"] == "B1" for record in records):
        raise ValueError("The diagnostic gallery requires a completed B1 evaluation.")
    site = ROOT / "app/site"
    directory = site / "assets/diagnostic"
    directory.mkdir(parents=True, exist_ok=True)
    previous = directory / "summary.json"
    previous_models = json.loads(previous.read_text("utf-8"))["models"] if previous.exists() else {}
    models = {}
    for source, result in zip(results, records):
        role = result["role"]
        if role != "B1":
            continue
        models[role] = {k: result[k] for k in ("checkpoint_sha256", "ap", "fixed", "errors",
                                             "prediction_sha256", "completed_at", "provisional")}
        models[role]["overlay_style"] = OVERLAY_STYLE
        target = directory / role.lower()
        target.mkdir(exist_ok=True)
        if result.get("overlay_style") == OVERLAY_STYLE:
            for example in result["examples"]:
                filename = Path(example["path"]).name
                shutil.copyfile(source.parent / example["path"], target / filename)
        else:
            # Old runs have solid labels baked into their JPEGs. Repaint from the
            # original pixels and saved detections without running the model again.
            audit = json.loads((source.parent / "dataset-audit.json").read_text("utf-8"))
            root = data_root or Path(audit["dataset_root"])
            if audit["dataset_fingerprint"] != result["dataset_fingerprint"]:
                raise ValueError("The saved diagnostic audit belongs to a different dataset.")
            for record in audit["records"]:
                photo = root / record["imagePath"]
                if not photo.is_file() or baseline._hash_file(photo) != record["image_sha256"]:
                    raise ValueError("Supply --data-root with the original diagnostic photographs.")
            predictions = json.loads((source.parent / "predictions.json").read_text("utf-8"))
            write_examples(target, {**audit, "dataset_root": str(root)}, predictions["images"],
                           result["errors"], result["settings"]["confidence"])
        current = {r["image_id"] for r in result["fixed"]["per_image"]}
        for row in previous_models.get(role, {}).get("fixed", {}).get("per_image", []):
            if row["image_id"] not in current:
                (target / (row["image_id"][:16] + ".jpg")).unlink(missing_ok=True)
    first = records[0]
    version = first["inventory"].get("release_version", "v1")
    experiment = ROOT / f"experiments/diagnostic-{version}"
    release_url = RELEASE_BASE + "v1" if version == "v1" else None
    release_reference = experiment / "release-reference.json"
    if release_reference.is_file():
        release = json.loads(release_reference.read_text("utf-8"))
        if release["dataset_fingerprint"] == first["dataset_fingerprint"]:
            release_url = release["url"]
    receipt_path = experiment / "report-reference.json"
    receipt = json.loads(receipt_path.read_text("utf-8")) if receipt_path.is_file() else {}
    summary = {"dataset_fingerprint": first["dataset_fingerprint"], "counts": first["counts"],
               "release_version": version,
               "colour_edited_images": first["inventory"].get("colour_edited_images", []),
               "settings": first["settings"], "review_counts": first["review_counts"],
               "annotator_review": first["inventory"].get("annotator_review"), "models": models,
               "report_url": report_url or receipt.get("report_url"), "release_url": release_url,
               "limitations": first["inventory"]["limitations"]}
    (directory / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", "utf-8")
    if report_url and receipt.get("report_url") == report_url and receipt.get("completed_at"):
        register_report(site, report_url, receipt["completed_at"], [r["role"] for r in records], version)
    return site / "diagnostic.html"


def register_report(site: Path, url: str, published: str, roles: list[str], version: str = "v1") -> None:
    path = site / "assets/reports.json"
    reports = json.loads(path.read_text("utf-8")) if path.is_file() else []
    reports = [record for record in reports if record["url"] != url]
    names = ["pilot detector" if role == "B0" else role for role in roles]
    reports.append({"title": f"Diagnostic {version} · " + " and ".join(names),
                    "url": url, "published": published})
    path.write_text(json.dumps(reports, indent=2, ensure_ascii=False) + "\n", "utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", nargs="+", type=Path, required=True)
    parser.add_argument("--report-url")
    parser.add_argument("--data-root", type=Path, help="Photograph directory for a relocated legacy run")
    args = parser.parse_args()
    print(export(args.results, args.report_url, args.data_root))
