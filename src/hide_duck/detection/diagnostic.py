"""Reproducible B0/B1 evaluation on diagnostic data, separate from the final test."""

from __future__ import annotations

import argparse
import csv
import importlib.metadata
import json
import math
import shlex
import shutil
from collections import Counter
from pathlib import Path

import yaml

from hide_duck.data.dataset import DatasetError, _canonical_hash, validate_dataset
from hide_duck.data.diagnostic import DEFAULT_DATA, audit_diagnostic, inventory, package_release
from hide_duck.detection import baseline, compare, finetune
from hide_duck.tracking.wandb import WandbStartError

SETTINGS = {"confidence": 0.25, "match_iou": 0.5, "confidence_floor": 0.001,
            "nms_iou": 0.7, "max_detections": 100, "image_size": 640,
            "batch_size": 1, "rect": False, "augment": False}
OVERLAY_STYLE = "dotted-truth-solid-prediction-v1"
B1_RELEASE = baseline.ROOT / "experiments/b1-labelled-v1/release.json"
B1_RELEASE_DATA = baseline.ROOT / "data/b1-labelled-175-v1/data.yaml"


def localise_errors(records: list[dict], predictions: list[dict], confidence: float) -> list[dict]:
    """Partition unmatched objects by the best remaining box overlap.

    A weak overlap is evidence of poor box placement, not a confirmed cause of failure.
    The same ground-truth box is never counted as two missed objects.
    """
    by_id = {p["image_id"]: p["detections"] for p in predictions}
    rows = []
    for record in records:
        boxes = record["boxes"]
        detections = sorted((p for p in by_id[record["id"]] if p["confidence"] >= confidence),
                            key=lambda p: -p["confidence"])
        remaining = set(range(len(boxes)))
        unmatched = []
        for prediction in detections:
            matches = [(i, compare._iou(boxes[i], prediction["box"])) for i in remaining]
            index, iou = max(matches, key=lambda item: (item[1], -item[0])) if matches else (-1, 0)
            if iou >= 0.5:
                remaining.remove(index)
            else:
                unmatched.append(prediction)
        poor, absent = [], []
        for index in sorted(remaining):
            overlap = max((compare._iou(boxes[index], p["box"]) for p in unmatched), default=0)
            (poor if overlap >= 0.1 else absent).append(index)
        rows.append({"image_id": record["id"], "shot": record["shotNumber"],
                     "primary_category": record["primaryCategory"],
                     "capture_group": record["captureGroup"],
                     "missed_objects": len(remaining), "false_boxes": len(unmatched),
                     "poor_placement_objects": len(poor), "no_overlap_objects": len(absent),
                     "missed_object_indices": sorted(remaining),
                     "poor_placement_object_indices": poor,
                     "no_overlap_object_indices": absent})
    return rows


def _dotted_outline(draw, box, size):
    """Place round dots just outside the label so a coincident prediction stays visible."""
    radius = 2
    left, top, right, bottom = box
    left = max(0, round(left) - radius)
    top = max(0, round(top) - radius)
    right = min(size[0] - 1, round(right) + radius)
    bottom = min(size[1] - 1, round(bottom) + radius)

    def positions(start, end):
        intervals = max(1, round((end - start) / 10))
        return [round(start + (end - start) * i / intervals) for i in range(intervals + 1)]

    def dot(x, y):
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill="#00dcff")

    for x in positions(left, right):
        dot(x, top)
        dot(x, bottom)
    for y in positions(top, bottom)[1:-1]:
        dot(left, y)
        dot(right, y)


def write_examples(directory: Path, audit: dict, predictions: list[dict],
                   rows: list[dict], confidence: float) -> list[dict]:
    from PIL import Image, ImageDraw, ImageOps

    directory.mkdir(parents=True, exist_ok=True)
    by_id = {p["image_id"]: p["detections"] for p in predictions}
    records = {r["id"]: r for r in audit["records"]}
    # Retain all successes and failures, ordered by category, group and shot.
    examples = []
    for row in sorted(rows, key=lambda r: (r["primary_category"], r["capture_group"], r["shot"])):
        record = records[row["image_id"]]
        with Image.open(Path(audit["dataset_root"]) / record["imagePath"]) as source:
            image = ImageOps.exif_transpose(source).convert("RGB")
            image.thumbnail((960, 720))
        scale_x, scale_y = image.width / record["width"], image.height / record["height"]
        draw = ImageDraw.Draw(image)
        for prediction in by_id[row["image_id"]]:
            if prediction["confidence"] < confidence:
                continue
            box = prediction["box"]
            xy = [box[0]*scale_x, box[1]*scale_y, box[2]*scale_x, box[3]*scale_y]
            draw.rectangle(xy, outline="#ff6633", width=3)
            draw.text((xy[0], max(0, xy[1]-12)), f"{prediction['confidence']:.2f}", fill="#ff6633")
        for box in record["boxes"]:
            xy = (box[0]*scale_x, box[1]*scale_y, box[2]*scale_x, box[3]*scale_y)
            _dotted_outline(draw, xy, image.size)
        name = f"{row['image_id'][:16]}.jpg"
        image.save(directory / name, quality=88)
        examples.append({**row, "path": f"examples/{name}"})
    return examples


def check_b1_data(data: Path, diagnostic: dict, *, released: bool = False) -> dict:
    audit = validate_dataset(data)
    reference = compare._read(B1_RELEASE)
    frozen = audit.get("dataset_fingerprint") == reference["dataset_fingerprint"]
    if released and (not frozen or audit["review_fingerprint"] != reference["review_fingerprint"]):
        raise DatasetError("The B1 images, labels or review records differ from b1-labelled-v1.")
    if released and diagnostic["dataset_fingerprint"] != reference["diagnostic_fingerprint"]:
        raise DatasetError("The released B1 workflow requires the frozen diagnostic v2 dataset.")
    if set(audit["split_paths"]) != {"train", "val"}:
        raise DatasetError("B1 data must contain only training and real validation images.")
    train_count = reference["counts"]["train"] if frozen else 125
    if audit["counts"]["train"]["images"] != train_count or audit["counts"]["val"]["images"] != 50:
        raise DatasetError(f"B1 requires {train_count} reviewed real training and 50 real validation images.")
    compare._disjoint(diagnostic, audit, "B1 training and validation")
    if {r.get("sourceImageSha256", r["id"]) for r in diagnostic["records"]} & {
            r.get("sourceImageSha256", r["id"]) for r in audit["records"]}:
        raise DatasetError("B1 training or validation overlaps an original diagnostic image.")
    original = validate_dataset(compare.DEFAULT_BASELINE_DATA)
    current = {r["id"]: r for r in audit["records"]}
    for record in original["records"]:
        retained = current.get(record["id"])
        if retained is None or any(retained[k] != record[k] for k in
                                   ("split", "image_sha256", "label_sha256", "captureGroup")):
            raise DatasetError("B1 must preserve all original 55 images, labels, groups and roles.")
    pilot_ids = {record["id"] for record in original["records"]}
    pilot_groups = {record["captureGroup"] for record in original["records"]}
    for split, expected_groups in (("train", 10), ("val", 5)):
        group_sizes = Counter(record["captureGroup"] for record in audit["records"]
                              if record["split"] == split and record["id"] not in pilot_ids)
        if pilot_groups.intersection(group_sizes):
            raise DatasetError("New B1 photos must use capture groups separate from the pilot.")
        expected_sizes = reference["new_groups"][split] if frozen else None
        sizes_match = group_sizes == expected_sizes if frozen else all(n == 8 for n in group_sizes.values())
        if len(group_sizes) != expected_groups or not sizes_match:
            raise DatasetError(f"B1 needs {expected_groups} new {split} groups matching the collection plan or release.")
    return audit


def evaluate(*, data: Path = DEFAULT_DATA, role: str = "B0", checkpoint: Path | None = None,
             b1_run: Path | None = None, device: str = "auto", allow_pending: bool = False,
             output: Path = Path("outputs/diagnostic")) -> Path:
    audit = audit_diagnostic(data, allow_pending=allow_pending)
    training = None
    if role == "B0":
        checkpoint = checkpoint or finetune.DEFAULT_CHECKPOINT
        if baseline._hash_file(checkpoint) != finetune.BASELINE_SHA256:
            raise ValueError("B0 must use the preserved baseline checkpoint.")
    elif role == "B1" and b1_run is not None:
        training = compare._read(b1_run / "run.json")
        if training.get("status") != "complete" or training.get("test_split_used") is not False:
            raise ValueError("B1 requires a completed real-only training run.")
        b1_data = check_b1_data(Path(training["source_dataset_yaml"]), audit)
        saved = compare._read(b1_run / "dataset-audit.json")
        if any(b1_data[key] != saved[key] for key in compare.AUDIT_HASHES):
            raise ValueError("B1 training data or reviews changed after training.")
        checkpoint = b1_run / "train/weights/best.pt"
        if baseline._hash_file(checkpoint) != training["best_checkpoint_sha256"]:
            raise ValueError("B1 best checkpoint changed after training.")
    else:
        raise ValueError("Use B0, or B1 with --b1-run pointing to its completed training run.")
    if importlib.metadata.version("ultralytics") != finetune.ULTRALYTICS_VERSION:
        raise RuntimeError("Install the pinned baseline dependencies: pip install -e '.[baseline]'.")
    selected_device = baseline.select_device(device)
    run = baseline._new_run(output, f"{role.lower()}-diagnostic-{audit['release_version']}")
    record = {
        "format": "hide-the-duck-diagnostic-evaluation", "version": 1,
        "status": "evaluating", "role": role, "started_at": baseline._utc_now(),
        "dataset_fingerprint": audit["dataset_fingerprint"],
        "review_fingerprint": audit["review_fingerprint"], "review_counts": audit["review_counts"],
        "provisional": audit["review_counts"].get("approved", 0) != 80,
        "checkpoint_sha256": baseline._hash_file(checkpoint), "settings": dict(SETTINGS),
        "counts": audit["counts"]["diagnostic"], "test_split_used": False,
        "threshold_basis": "Existing detector default 0.25; not selected on diagnostic data. "
                           "Provisional until a shared operating threshold is selected on real validation.",
        "inventory": inventory(audit), "metric_note": compare.METRIC_NOTE,
        **baseline._capture_environment(run, baseline._load_torch(), selected_device),
    }
    path = run / "diagnostic.json"
    baseline._write_json(path, record)
    baseline._write_json(run / "dataset-audit.json", audit)
    try:
        model = baseline._model_factory(run)(str(checkpoint))
        if model.task != "detect" or model.names not in ({0: "duck"}, {"0": "duck"}, ["duck"]):
            raise ValueError("The checkpoint must be a one-class duck detector.")
        predictions = compare._predictions(model, audit, SETTINGS, selected_device,
                                           skip_degenerate=True)
        record["discarded_zero_area_boxes"] = sum(p["discarded_zero_area_boxes"] for p in predictions)
        baseline._write_json(run / "predictions.json", {
            "role": role, "checkpoint_sha256": record["checkpoint_sha256"],
            "dataset_fingerprint": audit["dataset_fingerprint"],
            "settings": SETTINGS, "images": predictions,
        })
        record["prediction_sha256"] = baseline._hash_file(run / "predictions.json")
        # Ultralytics has no diagnostic split. A private evaluation-only val list adapts
        # the API without changing the source dataset role or supplying a final test.
        images = run / "diagnostic-images.txt"
        native_root = run / "native-input"
        for r in audit["records"]:
            for key in ("imagePath", "labelPath"):
                target = native_root / r[key]
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(Path(audit["dataset_root"]) / r[key], target)
        images.write_text("\n".join(str(native_root / r["imagePath"])
                                    for r in audit["records"]) + "\n", "utf-8")
        native_yaml = run / "diagnostic-adapter.yaml"
        native_yaml.write_text(yaml.safe_dump({"train": None, "val": str(images),
                                               "names": {0: "duck"}}), "utf-8")
        metrics = model.val(data=str(native_yaml), split="val", project=str(run), name="native",
                            imgsz=640, batch=1, workers=0, device=selected_device,
                            conf=0.001, iou=0.7, max_det=100, half=False, rect=False,
                            augment=False, plots=True, save_json=False, verbose=False)
        record["ap"] = {"map50": float(metrics.box.map50), "map50_95": float(metrics.box.map)}
        for r in audit["records"]:
            for key, digest in (("imagePath", "image_sha256"), ("labelPath", "label_sha256")):
                if any(baseline._hash_file(root / r[key]) != r[digest]
                       for root in (native_root, Path(audit["dataset_root"]))):
                    raise ValueError("Native validation changed an image or label. Results rejected.")
        if any(not math.isfinite(v) or not 0 <= v <= 1 for v in record["ap"].values()):
            raise ValueError("Native AP values must be finite and between zero and one.")
        record["fixed"] = compare.fixed_metrics(audit["records"], predictions, SETTINGS["confidence"])
        record["errors"] = localise_errors(audit["records"], predictions, SETTINGS["confidence"])
        record["fixed"]["by_group"] = {
            group: compare._aggregate([r for r in record["fixed"]["per_image"]
                                       if r["capture_group"] == group])
            for group in sorted({r["captureGroup"] for r in audit["records"]})}
        record["examples"] = write_examples(run / "examples", audit, predictions, record["errors"],
                                            SETTINGS["confidence"])
        record["overlay_style"] = OVERLAY_STYLE
        record["training"] = None if training is None else {
            "run_url": training.get("tracking", {}).get("url"),
            "image_counts": {split: b1_data["counts"][split]["images"] for split in ("train", "val")},
            "edited_training_photographs": sum(r["split"] == "train" and
                                               r.get("imageOrigin") == "edited-photograph"
                                               for r in b1_data["records"]),
            "dataset_fingerprint": training["dataset_fingerprint"],
            "starting_checkpoint_sha256": training["starting_checkpoint_sha256"],
            "arguments": training["training_arguments"], "validation": training["validation"],
            "history": compare._history({"directory": str(b1_run)}),
        }
        record.update(status="complete", completed_at=baseline._utc_now())
        record["evaluation_fingerprint"] = _canonical_hash({
            k: record[k] for k in ("dataset_fingerprint", "review_fingerprint",
                                  "checkpoint_sha256", "settings", "prediction_sha256")})
        baseline._write_json(path, record)
        with (run / "per-image.csv").open("w", newline="", encoding="utf-8") as stream:
            rows = [{**r, **e} for r, e in zip(record["fixed"]["per_image"], record["errors"])]
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        from hide_duck.tracking.diagnostic_report import write_report
        write_report([path], run / "report")
        baseline._write_json(output / f"latest-{role.lower()}.json", {"result": str(path)})
        return path
    except BaseException as error:
        record.update(status="failed", error_type=type(error).__name__)
        baseline._write_json(path, record)
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("audit", "evaluate", "release", "train-b1"):
        sub = commands.add_parser(command)
        sub.add_argument("--data", type=Path, default=DEFAULT_DATA)
        sub.add_argument("--allow-pending-review", action="store_true")
        if command in {"evaluate", "train-b1"}:
            sub.add_argument("--device", default="auto")
            sub.add_argument("--output", type=Path, default=Path("outputs/diagnostic"))
        if command == "evaluate":
            sub.add_argument("--role", choices=("B0", "B1"), default="B0")
            sub.add_argument("--b1-run", type=Path)
        if command == "train-b1":
            source = sub.add_mutually_exclusive_group(required=True)
            source.add_argument("--b1-data", type=Path)
            source.add_argument("--released", action="store_true", help="Use the pinned B1 and diagnostic releases.")
            sub.add_argument("--tracking", choices=("online", "offline", "disabled"), default="online")
        if command == "release":
            sub.add_argument("--output", type=Path)
    sub = commands.add_parser("report")
    sub.add_argument("--results", nargs="+", type=Path,
                     help="Completed diagnostic results. Omit with --publish to use the saved paired report.")
    sub.add_argument("--output", type=Path, default=Path("outputs/diagnostic/report"))
    sub.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    if args.command == "report":
        from hide_duck.tracking.diagnostic_report import publish_report, write_report
        if args.results:
            write_report(args.results, args.output)
        elif (args.publish and (args.output / "summary.json").is_file()
              and (args.output / "report.md").is_file()):
            saved = compare._read(args.output / "summary.json")
            if (saved.get("format") != "hide-the-duck-diagnostic-report"
                    or set(saved.get("models", {})) != {"B0", "B1"}):
                parser.error("The saved report must include both B0 and B1. Supply --results to build it.")
        else:
            parser.error("Supply --results, or use --publish with an existing paired report.")
        print(json.dumps(publish_report(args.output) if args.publish else
                         {"report": str(args.output / "report.html")}, indent=2))
        return
    if args.command == "evaluate":
        print(evaluate(data=args.data, role=args.role, b1_run=args.b1_run, device=args.device,
                       output=args.output, allow_pending=args.allow_pending_review))
        return
    audit = audit_diagnostic(args.data, allow_pending=args.allow_pending_review)
    if args.command == "audit":
        print(json.dumps(inventory(audit), indent=2))
    elif args.command == "release":
        destination = args.output or Path("outputs/releases") / f"diagnostic-80-{audit['release_version']}"
        print(package_release(audit, destination))
    else:
        data = B1_RELEASE_DATA if args.released else args.b1_data
        check_b1_data(data, audit, released=args.released)
        # The diagnostic audit and isolation checks precede weight downloads and training.
        trained = baseline.train_baseline(
            data, config=baseline.ROOT / "configs/b1.yaml", device=args.device,
            output=Path("outputs/b1"), tracking=args.tracking, allow_local_tracking_fallback=True)
        b0 = evaluate(data=args.data, device=args.device, output=args.output,
                      allow_pending=args.allow_pending_review)
        b1 = evaluate(data=args.data, role="B1", b1_run=Path(trained["run_dir"]),
                      device=args.device, output=args.output, allow_pending=args.allow_pending_review)
        from hide_duck.tracking.diagnostic_report import publish_report, write_report
        destination = args.output / "report"
        write_report([b0, b1], destination)
        print(f"Local B0/B1 report: {destination / 'report.html'}", flush=True)
        if args.tracking == "online":
            try:
                receipt = publish_report(destination)
            except WandbStartError as error:
                raise SystemExit(
                    f"{error} Training and both evaluations completed. Retry publication with:\n"
                    f"bash scripts/run_diagnostic_mac.sh report --publish --output "
                    f"{shlex.quote(str(destination))}") from error
            print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
