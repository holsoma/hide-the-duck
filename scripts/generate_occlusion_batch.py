"""Plan or generate 150 varied FLUX.2 candidates for nested 55/100-image selections."""

from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.metadata
import io
import json
import math
import re
import subprocess
import sys
from collections import Counter, defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

from hide_duck.generation import flux2_mac as flux
from hide_duck.generation.occlusion_batch import (
    CANDIDATE_COUNTS,
    INTENTION_FIELDS,
    PROMPT_REVISION,
    SEED_START,
    build_cases,
)

ROOT = Path(__file__).resolve().parents[1]
REFERENCE_COUNT = 10
INITIAL_CANDIDATE_COUNTS = {
    "partial": 24,
    "heavy": 24,
    "multiple": 17,
    "no-duck": 9,
    "ordinary": 9,
}
EXTENDED_CANDIDATE_COUNTS = CANDIDATE_COUNTS
APPROVED_TARGETS = {
    55: {"partial": 16, "heavy": 16, "multiple": 11, "no-duck": 6, "ordinary": 6},
    100: {"partial": 30, "heavy": 30, "multiple": 20, "no-duck": 10, "ordinary": 10},
}
PILOT_PER_CONDITION = 6
STAGES = ("full", "pilot", "main", "extension")
PADDING = 0.15


def select_references(
    dataset: Path, *, exclude_ids: set[str] | None = None
) -> tuple[list[dict], str]:
    """Validate original training candidates, then spread ten images across their groups."""
    excluded = set(exclude_ids or ())
    if any(not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{64}", value)
           for value in excluded):
        raise ValueError("Excluded reference IDs must be complete lowercase SHA-256 values.")
    dataset = dataset.expanduser().resolve()
    manifest_path = dataset / "dataset-manifest.json"
    if not manifest_path.is_file() or not manifest_path.resolve().is_relative_to(dataset):
        raise ValueError("Dataset needs a contained dataset-manifest.json file.")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or manifest.get("source_kind") != "real":
        raise ValueError("Reference dataset source_kind must be real.")
    records = manifest.get("records")
    if not isinstance(records, list) or any(not isinstance(record, dict) for record in records):
        raise ValueError("Dataset manifest records must be a list of objects.")
    groups = defaultdict(list)
    seen = set()
    for record in records:
        if not (
            record.get("split") == "train"
            and record.get("annotationStatus") == "labelled"
            and record.get("condition") == "unobscured"
            and isinstance(record.get("boxes"), list)
            and record["boxes"]
        ):
            continue
        image_id, group = record.get("id"), record.get("captureGroup")
        if not isinstance(image_id, str) or not re.fullmatch(r"[a-f0-9]{64}", image_id):
            raise ValueError("Every reference candidate needs its SHA-256 image id.")
        if image_id in seen:
            raise ValueError(f"Duplicate reference image id: {image_id}")
        seen.add(image_id)
        if not isinstance(group, str) or not group.strip():
            raise ValueError(f"Reference candidate needs a capture group: {image_id}")
        relative = record.get("imagePath")
        if not isinstance(relative, str) or "\\" in relative or ":" in relative:
            raise ValueError(f"Unsafe reference image path: {image_id}")
        parts = PurePosixPath(relative).parts
        if (
            len(parts) < 3
            or parts[:2] != ("images", "train")
            or any(part in {".", ".."} or part.startswith(".") for part in parts)
            or "//" in relative
        ):
            raise ValueError(f"Unsafe reference image path: {image_id}")
        image = (dataset / relative).resolve()
        if not image.is_relative_to(dataset):
            raise ValueError(f"Reference image escapes the dataset: {image_id}")
        if not image.is_file():
            raise ValueError(f"Reference image is missing: {relative}")
        if flux.sha256(image) != image_id or record.get("image_sha256", image_id) != image_id:
            raise ValueError(f"Reference image SHA-256 does not match its id: {relative}")
        if image_id in excluded:
            continue
        groups[group].append(
            {"image_id": image_id, "sha256": image_id, "capture_group": group, "path": str(image)}
        )
    available = sum(len(members) for members in groups.values())
    if available < REFERENCE_COUNT:
        raise ValueError(
            f"Need {REFERENCE_COUNT} valid unobscured, labelled training images; found {available}."
        )
    queues = [
        deque(sorted(groups[group], key=lambda item: item["image_id"])) for group in sorted(groups)
    ]
    selected = []
    while len(selected) < REFERENCE_COUNT:
        for queue in queues:
            if queue:
                selected.append(queue.popleft())
                if len(selected) == REFERENCE_COUNT:
                    break
    return selected, flux.sha256(manifest_path)


def _box(record: dict) -> tuple[int, int, int, int]:
    width, height = record.get("width"), record.get("height")
    boxes = record.get("boxes")
    if (
        type(width) is not int
        or type(height) is not int
        or min(width, height) < 1
        or width * height > 24_000_000
    ):
        raise ValueError("Reference dimensions must be positive integers within 24 million pixels.")
    if (
        not isinstance(boxes, list)
        or len(boxes) != 1
        or not isinstance(boxes[0], list)
        or len(boxes[0]) != 4
        or any(type(value) is not int for value in boxes[0])
    ):
        raise ValueError("Each batch reference needs exactly one integer-coordinate duck box.")
    x1, y1, x2, y2 = boxes[0]
    if not (0 <= x1 < x2 <= width and 0 <= y1 < y2 <= height):
        raise ValueError("The reference duck box must have positive area inside its oriented image.")
    return x1, y1, x2, y2


def _input_bytes(reference: dict) -> bytes:
    from PIL import Image, ImageOps

    raw = Path(reference["original_path"]).read_bytes()
    if hashlib.sha256(raw).hexdigest() != reference["original_sha256"]:
        raise ValueError("The original reference SHA-256 changed after planning.")
    with Image.open(io.BytesIO(raw)) as original:
        expected_format = {"image/jpeg": "JPEG", "image/png": "PNG"}.get(reference["mime"])
        if (
            expected_format is None
            or original.format != expected_format
            or getattr(original, "n_frames", 1) != 1
        ):
            raise ValueError("Reference must be a still JPEG/PNG matching its recorded MIME type.")
        if original.width * original.height > 24_000_000:
            raise ValueError("Decoded reference exceeds 24 million pixels.")
        oriented = ImageOps.exif_transpose(original).convert("RGB")
        if oriented.size != tuple(reference["oriented_size"]):
            raise ValueError("Decoded oriented dimensions do not match the reference metadata.")
        derived = oriented.crop(tuple(reference["crop_xyxy"]))
        if min(derived.size) < 16:
            raise ValueError("Each cropped model reference must be at least 16 pixels on each side.")
        derived.info.clear()
        output = io.BytesIO()
        derived.save(output, format="PNG")
        return output.getvalue()


def _derive_reference(
    reference: dict, source: dict, manifest_sha: str, destination: Path
) -> dict:
    box = _box(source)
    width, height = source["width"], source["height"]
    pad_x = math.ceil((box[2] - box[0]) * PADDING)
    pad_y = math.ceil((box[3] - box[1]) * PADDING)
    crop = [
        max(0, box[0] - pad_x), max(0, box[1] - pad_y),
        min(width, box[2] + pad_x), min(height, box[3] + pad_y),
    ]
    derived = {
        "original_path": reference["path"],
        "original_sha256": reference["sha256"],
        "source_id": reference["image_id"],
        "capture_group": reference["capture_group"],
        "source_split": "train",
        "source_condition": "unobscured",
        "mime": source.get("mime"),
        "dataset_manifest_sha256": manifest_sha,
        "original_box_xyxy": list(box),
        "oriented_size": [width, height],
        "crop_xyxy": crop,
        "padding_fraction_per_side": PADDING,
        "mode": "padded-label-box-crop",
        "model_input_path": str(destination),
        "model_input_size": [crop[2] - crop[0], crop[3] - crop[1]],
    }
    derived["model_input_sha256"] = hashlib.sha256(_input_bytes(derived)).hexdigest()
    return derived


def _cases_for_stage(stage: str) -> tuple[list[dict], dict]:
    if stage not in STAGES:
        raise ValueError("Stage must be full, pilot, main or extension.")
    all_cases = build_cases(reference_count=REFERENCE_COUNT)
    counts = Counter(case["condition"] for case in all_cases)
    if counts != CANDIDATE_COUNTS:
        raise ValueError("The full batch must contain its fixed 150 candidate cases.")
    stages = dict.fromkeys(STAGES, 0)
    stages["full"] = len(all_cases)
    condition_index = Counter()
    cases = []
    for case in all_cases:
        condition = case["condition"]
        index = condition_index[condition]
        if index < PILOT_PER_CONDITION:
            case_stage = "pilot"
        elif index < INITIAL_CANDIDATE_COUNTS[condition]:
            case_stage = "main"
        else:
            case_stage = "extension"
        condition_index[condition] += 1
        stages[case_stage] += 1
        if stage in {"full", case_stage}:
            cases.append(case)
    return cases, stages


def _intentions(cases: list[dict]) -> dict:
    result = {}
    for case in cases:
        intention = {field: case.get(field) for field in INTENTION_FIELDS}
        if any(not isinstance(value, str) or not value.strip() for value in intention.values()):
            raise ValueError("Every batch case needs all its non-empty intention fields.")
        result[case["id"]] = intention
    return result


def build_plan(dataset: Path, stage: str = "full", output_dir: Path | None = None) -> dict:
    """Inspect references and return a plan without writing files or importing model runtimes."""
    cases, stage_counts = _cases_for_stage(stage)
    dataset = dataset.expanduser().resolve()
    references, manifest_sha = select_references(dataset)
    manifest_path = dataset / "dataset-manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if flux.sha256(manifest_path) != manifest_sha:
        raise ValueError("The source dataset manifest changed during reference selection.")
    source_records = {record["id"]: record for record in manifest["records"]}
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output = (
        (output_dir or ROOT / "outputs/generator" / f"flux2-occlusion-{stage}-v6-{stamp}")
        .expanduser().resolve()
    )
    if output.exists():
        raise ValueError(f"Output directory already exists; choose a new one: {output}")
    for index, reference in enumerate(references):
        reference_cases = [case for case in cases if case["reference_index"] == index]
        reference["case_count"] = len(reference_cases)
        reference["condition_counts"] = dict(Counter(case["condition"] for case in reference_cases))
        name = f"ref-{index + 1:02d}-{reference['image_id'][:12]}.png"
        reference["derived_from"] = _derive_reference(
            reference, source_records[reference["image_id"]], manifest_sha,
            output / "reference-inputs" / name,
        )
    intentions = _intentions(cases)
    return {
        "format": "hide-the-duck-occlusion-generation-plan",
        "version": 6,
        "prompt_revision": PROMPT_REVISION,
        "full_batch_seed_start": SEED_START,
        "status": "planned",
        "review_status": "unreviewed",
        "stage": stage,
        "dataset": str(dataset),
        "dataset_manifest_sha256": manifest_sha,
        "output_dir": str(output),
        "reference_count": REFERENCE_COUNT,
        "reference_group_count": len({reference["capture_group"] for reference in references}),
        "reference_selection_note": (
            "Ten training images, round-robin by capture group; not ten independent scenes. "
            "Each model input is a single-duck label-box crop with 15% padding per side."
        ),
        "planned_generation_count": len(cases),
        "condition_counts": dict(Counter(case["condition"] for case in cases)),
        "stage_generation_counts": stage_counts,
        "candidate_allowance_factor": 1.5,
        "candidate_targets": {
            "full": {"count": sum(CANDIDATE_COUNTS.values()), "condition_counts": CANDIDATE_COUNTS.copy()}
        },
        "approved_targets": {
            str(count): {"count": count, "condition_counts": targets.copy()}
            for count, targets in APPROVED_TARGETS.items()
        },
        "approved_subset_rule": (
            "Review one 150-candidate pool. Freeze the approved 55-image collection, then add "
            "45 different approved images from that pool to create the 100-image collection. "
            "The approved 55 must be a fixed subset of the approved 100 with identical image "
            "bytes, annotations and capture groups. Candidate counts do not establish approval."
        ),
        "approved_additions_for_100": {
            condition: APPROVED_TARGETS[100][condition] - APPROVED_TARGETS[55][condition]
            for condition in CANDIDATE_COUNTS
        },
        "case_intentions": intentions,
        "intention_coverage": {
            field: dict(sorted(Counter(intention[field] for intention in intentions.values()).items()))
            for field in INTENTION_FIELDS
        },
        "intention_note": "Prompt intentions describe requested content, not verified image labels.",
        "runtime": {
            "mflux": flux.MFLUX_VERSION,
            "model_repo": flux.MODEL_REPO,
            "model_revision": flux.MODEL_REVISION,
            "steps": 4,
            "guidance": 1.0,
            "width": 768,
            "height": 768,
        },
        "references": references,
        "cases": cases,
        "reference_runs": [],
    }


def _write_plan(record: dict) -> None:
    target = Path(record["output_dir"]) / "batch-plan.json"
    temporary = target.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    temporary.replace(target)


def run_batch(record: dict) -> None:
    """Generate from derived training references, retaining completed files after failures."""
    expected_cases, _ = _cases_for_stage(record["stage"])
    if (
        record["version"] != 6
        or record["prompt_revision"] != PROMPT_REVISION
        or record["cases"] != expected_cases
        or record["planned_generation_count"] != len(expected_cases)
        or record["condition_counts"] != dict(Counter(case["condition"] for case in expected_cases))
        or record["case_intentions"] != _intentions(expected_cases)
        or len(record["references"]) != REFERENCE_COUNT
    ):
        raise ValueError("Batch revision, cases, intentions and counts must match the registered plan.")
    manifest_path = Path(record["dataset"]) / "dataset-manifest.json"
    if flux.sha256(manifest_path) != record["dataset_manifest_sha256"]:
        raise ValueError("The source dataset manifest changed after batch planning.")
    payloads = []
    for reference in record["references"]:
        derived = reference["derived_from"]
        payload = _input_bytes(derived)
        if hashlib.sha256(payload).hexdigest() != derived["model_input_sha256"]:
            raise ValueError("Derived reference bytes changed after planning.")
        payloads.append(payload)
    output = Path(record["output_dir"])
    output.mkdir(parents=True, exist_ok=False)
    _write_plan(record)
    active_run = None
    try:
        prompt_dir = output / "prompts"
        prompt_dir.mkdir()
        (output / "reference-inputs").mkdir()
        for index, (reference, payload) in enumerate(zip(record["references"], payloads)):
            derived = reference["derived_from"]
            Path(derived["model_input_path"]).write_bytes(payload)
            selected = [case for case in record["cases"] if case["reference_index"] == index]
            if not selected:
                continue
            name = f"ref-{index + 1:02d}-{reference['image_id'][:12]}"
            prompt_file = prompt_dir / f"{name}.json"
            prompt_file.write_text(json.dumps(selected, indent=2) + "\n", encoding="utf-8")
            record["reference_runs"].append(
                {
                    "reference_index": index,
                    "image_id": reference["image_id"],
                    "prompt_file": str(prompt_file),
                    "output_dir": str(output / name),
                    "status": "planned",
                }
            )
        record["status"] = "generating"
        _write_plan(record)
        for run in record["reference_runs"]:
            active_run = run
            reference = record["references"][run["reference_index"]]
            derived = reference["derived_from"]
            args = flux.parser().parse_args(
                [
                    "--reference", derived["model_input_path"],
                    "--source-id", reference["image_id"],
                    "--prompts", run["prompt_file"],
                    "--output-dir", run["output_dir"],
                ]
            )
            planned = flux.plan(args)
            if planned["reference"]["sha256"] != derived["model_input_sha256"]:
                raise ValueError("Saved model-input reference hash differs from the batch plan.")
            selected = [
                case for case in record["cases"] if case["reference_index"] == run["reference_index"]
            ]
            if planned["cases"] != selected:
                raise ValueError("Runner cases differ from the batch plan.")
            planned["reference"]["capture_group"] = reference["capture_group"]
            planned["reference"]["derived_from"] = copy.deepcopy(derived)
            planned["batch"] = {
                "version": record["version"],
                "stage": record["stage"],
                "prompt_revision": record["prompt_revision"],
                "batch_plan": str(output / "batch-plan.json"),
                "dataset_manifest_sha256": record["dataset_manifest_sha256"],
                "planned_generation_count": record["planned_generation_count"],
                "condition_counts": copy.deepcopy(record["condition_counts"]),
                "case_intentions": _intentions(selected),
            }
            run["status"] = "generating"
            _write_plan(record)
            flux.generate(planned)
            run["status"] = planned["status"]
            _write_plan(record)
            active_run = None
        record["status"] = "generated_unreviewed"
        _write_plan(record)
    except (Exception, KeyboardInterrupt) as error:
        record["status"] = "interrupted" if isinstance(error, KeyboardInterrupt) else "failed"
        record["error"] = str(error) or type(error).__name__
        if active_run is not None:
            active_run["status"] = record["status"]
            active_run["error"] = record["error"]
        _write_plan(record)
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=STAGES, default="full", help="Full 150 (default), or a disjoint subset of that same batch.")
    parser.add_argument("--dataset", type=Path, default=Path("data/real-pilot-55"))
    parser.add_argument("--output-dir", type=Path, help="New directory; never overwrite a batch.")
    parser.add_argument("--run", action="store_true", help="Generate; default only prints a plan.")
    args = parser.parse_args(argv)
    try:
        record = build_plan(args.dataset, args.stage, args.output_dir)
        if args.run:
            run_batch(record)
        print(json.dumps(record, indent=2))
    except KeyboardInterrupt:
        print("Interrupted; completed files and batch-plan.json were preserved.", file=sys.stderr)
        return 130
    except (
        ValueError,
        OSError,
        RuntimeError,
        subprocess.CalledProcessError,
        importlib.metadata.PackageNotFoundError,
    ) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
