"""Plan or run framing, mixed, varied or controlled edits with the pinned FLUX.2 Mac runner."""

from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.metadata
import importlib.util
import io
import json
import math
import re
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from hide_duck.generation import flux2_mac as flux

ROOT = Path(__file__).resolve().parents[1]
PROFILES = {
    "framing": {
        "version": 5,
        "seed_start": 690001,
        "condition_counts": {"ordinary": 3, "partial": 3, "heavy": 3, "multiple": 3},
    },
    "mixed": {
        "version": 4,
        "seed_start": 680001,
        "condition_counts": {"ordinary": 3, "partial": 3, "heavy": 3, "multiple": 2, "no-duck": 1},
    },
    "varied": {
        "version": 3,
        "seed_start": 670001,
        "condition_counts": {"partial": 3, "heavy": 3},
    },
    "control": {
        "version": 2,
        "seed_start": 660001,
        "condition_counts": {"partial": 3, "heavy": 3},
    },
}
INTENTION_FIELDS = ("occlusion_pattern", "pose", "visible_parts", "hidden_parts")
MIXED_INTENTION_FIELDS = (*INTENTION_FIELDS, "distance", "background", "clutter", "distractors")
FRAMING_INTENTION_FIELDS = (*MIXED_INTENTION_FIELDS, "placement", "framing", "truncation")
PLACEMENTS = {
    "left",
    "right",
    "top",
    "bottom",
    "top-left",
    "top-right",
    "bottom-left",
    "bottom-right",
}
PADDING = 0.15
SPEC = importlib.util.spec_from_file_location(
    "occlusion_batch_reference_selection", ROOT / "scripts/generate_occlusion_batch.py"
)
assert SPEC is not None and SPEC.loader is not None
batch = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(batch)


def _profile_settings(profile: str) -> tuple[int, int, Path]:
    if profile not in PROFILES:
        raise ValueError(f"--profile must be one of: {', '.join(PROFILES)}.")
    version = PROFILES[profile]["version"]
    prompt_file = ROOT / f"experiments/flux2-occlusion-probe-v{version}/prompts.json"
    return version, PROFILES[profile]["seed_start"], prompt_file


def _validate_cases(cases: list[dict], profile: str) -> None:
    settings = PROFILES[profile]
    expected = {}
    seed = settings["seed_start"]
    for condition, count in settings["condition_counts"].items():
        for index in range(1, count + 1):
            expected[f"occlusion-v{settings['version']}-{condition}-{index:03d}"] = (
                condition,
                seed,
            )
            seed += 1
    if len(cases) != len(expected) or {case["id"] for case in cases} != set(expected):
        raise ValueError(
            f"The v{settings['version']} probe must contain its {len(expected)} fixed cases."
        )
    for case in cases:
        if (case.get("condition"), case["seed"]) != expected[case["id"]]:
            raise ValueError(
                f"The v{settings['version']} probe conditions and seeds must match their fixed ids."
            )


def _case_intentions(cases: list[dict], profile: str) -> dict:
    fields = {
        "framing": FRAMING_INTENTION_FIELDS,
        "mixed": MIXED_INTENTION_FIELDS,
    }.get(profile, INTENTION_FIELDS)
    intentions = {}
    for case in cases:
        intention = {field: case[field] for field in fields if field in case}
        if any(not isinstance(value, str) or not value.strip() for value in intention.values()):
            raise ValueError("Probe case intentions must be non-empty strings.")
        if profile != "control" and set(intention) != set(fields):
            raise ValueError(f"Every {profile} probe case needs all its intention fields.")
        if profile in {"mixed", "framing"}:
            if intention["distance"] not in {"close", "medium", "wide"}:
                raise ValueError("Probe distance must be close, medium or wide.")
            if intention["clutter"] not in {"low", "moderate", "high"}:
                raise ValueError("Probe clutter must be low, moderate or high.")
        if profile == "framing":
            if intention["placement"] not in PLACEMENTS:
                raise ValueError("Framing probe placement must name a border or corner.")
            if intention["truncation"] != "none":
                raise ValueError(
                    "Framing probe truncation must be none; keep ducks inside the image."
                )
        if intention:
            intentions[case["id"]] = intention
    if profile in {"mixed", "framing"}:
        required_distances = {
            "ordinary": Counter({"close": 1, "medium": 1, "wide": 1}),
            "partial": Counter({"close": 1, "medium": 1, "wide": 1}),
            "heavy": Counter({"close": 1, "medium": 1, "wide": 1}),
            "multiple": Counter({"close": 1, "medium": 1, "wide": 1}),
        }
        if profile == "mixed":
            required_distances["multiple"] = Counter({"close": 1, "wide": 1})
            required_distances["no-duck"] = Counter({"medium": 1})
        for condition, required in required_distances.items():
            actual = Counter(case["distance"] for case in cases if case["condition"] == condition)
            if actual != required:
                raise ValueError(
                    f"{profile.capitalize()} probe distance coverage is incomplete for {condition}."
                )
    if profile == "framing" and {case["placement"] for case in cases} != PLACEMENTS:
        raise ValueError("Framing probe placement coverage must include all borders and corners.")
    return intentions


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
        raise ValueError("The probe needs exactly one integer-coordinate duck box.")
    x1, y1, x2, y2 = boxes[0]
    if not (0 <= x1 < x2 <= width and 0 <= y1 < y2 <= height):
        raise ValueError(
            "The reference duck box must have positive area inside its oriented image."
        )
    return x1, y1, x2, y2


def _input_bytes(reference: dict) -> bytes:
    from PIL import Image, ImageOps

    raw = Path(reference["original_path"]).read_bytes()
    if hashlib.sha256(raw).hexdigest() != reference["original_sha256"]:
        raise ValueError("The original reference SHA-256 changed after planning.")
    with Image.open(io.BytesIO(raw)) as original:
        expected_format = {"image/jpeg": "JPEG", "image/png": "PNG"}.get(reference["mime"])
        if original.format != expected_format or getattr(original, "n_frames", 1) != 1:
            raise ValueError("Reference must be a still JPEG/PNG matching its recorded MIME type.")
        oriented = ImageOps.exif_transpose(original).convert("RGB")
        if oriented.size != tuple(reference["oriented_size"]):
            raise ValueError("Decoded oriented dimensions do not match the reference metadata.")
        derived = oriented.crop(tuple(reference["crop_xyxy"]))
        derived.info.clear()
        output = io.BytesIO()
        derived.save(output, format="PNG")
        return output.getvalue()


def build_plan(
    dataset: Path,
    *,
    profile: str = "framing",
    reference_id: str | None = None,
    full_reference: bool = False,
    output_dir: Path | None = None,
) -> dict:
    """Inspect reference pixels and return a plan, without writing or importing model runtimes."""
    version, _, prompt_file = _profile_settings(profile)
    if reference_id is not None and not re.fullmatch(r"[a-f0-9]{64}", reference_id):
        raise ValueError("--reference-id must be the complete lowercase SHA-256 image id.")
    dataset = dataset.expanduser().resolve()
    references, manifest_sha = batch.select_references(dataset)
    manifest_path = dataset / "dataset-manifest.json"
    manifest = json.loads(manifest_path.read_text("utf-8"))
    if flux.sha256(manifest_path) != manifest_sha:
        raise ValueError("The source dataset manifest changed during reference selection.")
    source_records = {record["id"]: record for record in manifest["records"]}
    eligible = []
    for reference in references:
        record = source_records[reference["image_id"]]
        if len(record["boxes"]) != 1:
            continue
        x1, y1, x2, y2 = _box(record)
        eligible.append((reference, record, (x2 - x1) * (y2 - y1)))
    if not eligible:
        raise ValueError(
            "No single-duck reference is available among the ten selected training images."
        )
    if reference_id is None:
        reference, record, _ = min(eligible, key=lambda item: (-item[2], item[0]["image_id"]))
    else:
        matches = [item for item in eligible if item[0]["image_id"] == reference_id]
        if not matches:
            raise ValueError(
                "Choose --reference-id from the ten selected single-duck training images."
            )
        reference, record, _ = matches[0]
    box = _box(record)
    width, height = record["width"], record["height"]
    pad_x = math.ceil((box[2] - box[0]) * PADDING)
    pad_y = math.ceil((box[3] - box[1]) * PADDING)
    crop = (
        [0, 0, width, height]
        if full_reference
        else [
            max(0, box[0] - pad_x),
            max(0, box[1] - pad_y),
            min(width, box[2] + pad_x),
            min(height, box[3] + pad_y),
        ]
    )
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output = (
        (output_dir or ROOT / "outputs/generator" / f"flux2-occlusion-probe-v{version}-{stamp}")
        .expanduser()
        .resolve()
    )
    if output.exists():
        raise ValueError(f"Output directory already exists; choose a new one: {output}")
    derived = {
        "original_path": reference["path"],
        "original_sha256": reference["sha256"],
        "source_id": reference["image_id"],
        "capture_group": reference["capture_group"],
        "source_split": "train",
        "source_condition": "unobscured",
        "mime": record["mime"],
        "dataset_manifest_sha256": manifest_sha,
        "original_box_xyxy": list(box),
        "oriented_size": [width, height],
        "crop_xyxy": crop,
        "padding_fraction_per_side": 0.0 if full_reference else PADDING,
        "mode": "full-reference" if full_reference else "padded-label-box-crop",
        "model_input_path": str(output / "reference-input.png"),
        "model_input_size": [crop[2] - crop[0], crop[3] - crop[1]],
    }
    derived["model_input_sha256"] = hashlib.sha256(_input_bytes(derived)).hexdigest()
    prompt_sha = flux.sha256(prompt_file)
    raw_cases = json.loads(prompt_file.read_text("utf-8"))
    cases = flux.load_cases(prompt_file)
    if flux.sha256(prompt_file) != prompt_sha:
        raise ValueError("Probe prompts changed during planning; create a fresh plan.")
    _validate_cases(cases, profile)
    intentions = _case_intentions(raw_cases, profile)
    return {
        "format": "hide-the-duck-occlusion-probe",
        "version": version,
        "profile": profile,
        "status": "planned",
        "review_status": "unreviewed",
        "revision": f"occlusion-probe-v{version}",
        "dataset": str(dataset),
        "output_dir": str(output),
        "reference": derived,
        "reference_selection": "Largest duck box pixel area among single-duck members of ten validated training references; ties use image id.",
        "reference_override_scope": "--reference-id is limited to those ten selected single-duck images.",
        "prompt_file": str(prompt_file),
        "prompt_file_sha256": prompt_sha,
        "case_intentions": intentions,
        "planned_generation_count": len(cases),
        "condition_counts": dict(Counter(case["condition"] for case in cases)),
        "runtime": {
            "mflux": flux.MFLUX_VERSION,
            "model_repo": flux.MODEL_REPO,
            "model_revision": flux.MODEL_REVISION,
            "steps": 4,
            "guidance": 1.0,
            "width": 768,
            "height": 768,
        },
        "cases": cases,
        "generation_manifest": str(output / "images/manifest.json"),
    }


def _write_plan(record: dict) -> None:
    target = Path(record["output_dir"]) / "probe-plan.json"
    temporary = target.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(record, indent=2) + "\n", "utf-8")
    temporary.replace(target)


def run_probe(record: dict) -> None:
    version, _, registered_prompt_file = _profile_settings(record["profile"])
    prompt_file = Path(record["prompt_file"]).expanduser().resolve()
    if (
        record["version"] != version
        or record["revision"] != f"occlusion-probe-v{version}"
        or prompt_file != registered_prompt_file.resolve()
    ):
        raise ValueError(
            "Probe profile, revision and prompt file must match the registered profile."
        )
    _validate_cases(record["cases"], record["profile"])
    if (
        record["planned_generation_count"] != len(record["cases"])
        or record["condition_counts"] != PROFILES[record["profile"]]["condition_counts"]
        or record["case_intentions"] != _case_intentions(record["cases"], record["profile"])
    ):
        raise ValueError("Probe counts and intentions must match the registered profile cases.")
    reference = record["reference"]
    payload = _input_bytes(reference)
    if hashlib.sha256(payload).hexdigest() != reference["model_input_sha256"]:
        raise ValueError("Derived reference bytes changed after planning.")
    output = Path(record["output_dir"])
    output.mkdir(parents=True, exist_ok=False)
    try:
        Path(reference["model_input_path"]).write_bytes(payload)
        _write_plan(record)
        if flux.sha256(prompt_file) != record["prompt_file_sha256"]:
            raise ValueError("Probe prompts changed after planning; create a fresh plan.")
        args = flux.parser().parse_args(
            [
                "--reference",
                reference["model_input_path"],
                "--source-id",
                reference["source_id"],
                "--prompts",
                str(prompt_file),
                "--output-dir",
                str(output / "images"),
            ]
        )
        generated = flux.plan(args)
        if generated["reference"]["sha256"] != reference["model_input_sha256"]:
            raise ValueError("Saved model-input reference hash differs from the probe plan.")
        if generated["cases"] != record["cases"]:
            raise ValueError("Runner cases differ from the reviewed probe plan.")
        generated["reference"]["capture_group"] = reference["capture_group"]
        generated["reference"]["derived_from"] = copy.deepcopy(reference)
        generated["probe"] = {
            "version": record["version"],
            "profile": record["profile"],
            "revision": record["revision"],
            "plan": str(output / "probe-plan.json"),
            "planned_generation_count": record["planned_generation_count"],
            "condition_counts": copy.deepcopy(record["condition_counts"]),
            "case_intentions": copy.deepcopy(record["case_intentions"]),
        }
        record["status"] = "generating"
        _write_plan(record)
        flux.generate(generated)
        record["status"] = generated["status"]
        _write_plan(record)
    except (Exception, KeyboardInterrupt) as error:
        record["status"] = "interrupted" if isinstance(error, KeyboardInterrupt) else "failed"
        record["error"] = str(error) or type(error).__name__
        _write_plan(record)
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=Path("data/real-pilot-55"))
    parser.add_argument(
        "--profile",
        choices=tuple(PROFILES),
        default="framing",
        help="Framing: 12 border and scale cases (default); mixed: 12 scenes; varied: six poses and occlusions; control: six repeated card cases.",
    )
    parser.add_argument(
        "--reference-id", help="Full image SHA-256 from the ten selected references."
    )
    parser.add_argument(
        "--full-reference", action="store_true", help="Use the oriented full image."
    )
    parser.add_argument(
        "--output-dir", type=Path, help="New directory; existing probes are not overwritten."
    )
    parser.add_argument(
        "--run",
        action="store_true",
        help="Generate the selected profile; default only prints a plan.",
    )
    args = parser.parse_args(argv)
    try:
        record = build_plan(
            args.dataset,
            profile=args.profile,
            reference_id=args.reference_id,
            full_reference=args.full_reference,
            output_dir=args.output_dir,
        )
        if args.run:
            run_probe(record)
        print(json.dumps(record, indent=2))
    except KeyboardInterrupt:
        print("Interrupted; completed probe files were preserved.", file=sys.stderr)
        return 130
    except (
        ValueError,
        OSError,
        RuntimeError,
        subprocess.CalledProcessError,
        importlib.metadata.PackageNotFoundError,
    ) as error:
        print(f"Probe error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
