"""Plan or generate 75 separate candidates for a shared 50-image synthetic validation set."""

from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.metadata
import importlib.util
import json
import re
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from hide_duck.generation import flux2_mac as flux
from hide_duck.generation import validation_batch as prompts

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "validation_reference_helpers", ROOT / "scripts/generate_occlusion_batch.py"
)
assert SPEC is not None and SPEC.loader is not None
training = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(training)


def _training_plan(path: Path) -> tuple[dict, Path, str]:
    source = path.expanduser().resolve()
    if source.is_dir():
        source = source / "batch-plan.json"
    if not source.is_file():
        raise ValueError(
            "--training-batch needs the completed v6 full batch or its batch-plan.json."
        )
    raw = source.read_bytes()
    record = json.loads(raw)
    if not isinstance(record, dict) or any(
        record.get(key) != expected
        for key, expected in (
            ("format", "hide-the-duck-occlusion-generation-plan"),
            ("version", 6),
            ("prompt_revision", "occlusion-v6"),
            ("stage", "full"),
            ("status", "generated_unreviewed"),
            ("planned_generation_count", 150),
            ("reference_count", 10),
        )
    ):
        raise ValueError("Training provenance must be a completed occlusion-v6 full 150 batch.")
    references = record.get("references")
    if not isinstance(references, list) or len(references) != 10:
        raise ValueError("Training provenance must record ten original reference images.")
    ids = []
    for reference in references:
        if (
            not isinstance(reference, dict)
            or not isinstance(reference.get("image_id"), str)
            or not re.fullmatch(r"[a-f0-9]{64}", reference["image_id"])
            or reference.get("sha256") != reference["image_id"]
            or not isinstance(reference.get("capture_group"), str)
            or not reference["capture_group"].strip()
        ):
            raise ValueError("Training references require original SHA-256 IDs and capture groups.")
        ids.append(reference["image_id"])
    if len(set(ids)) != 10:
        raise ValueError("Training provenance repeats a reference image ID.")
    if record.get("cases") != training.build_cases():
        raise ValueError("Training provenance cases differ from the registered v6 full plan.")
    return record, source, hashlib.sha256(raw).hexdigest()


def build_plan(dataset: Path, training_batch: Path, output_dir: Path | None = None) -> dict:
    """Validate provenance and derive new reference crops in memory; do not write outputs."""
    old, old_path, old_sha = _training_plan(training_batch)
    excluded = {reference["image_id"] for reference in old["references"]}
    dataset = dataset.expanduser().resolve()
    references, manifest_sha = training.select_references(dataset, exclude_ids=excluded)
    if manifest_sha != old.get("dataset_manifest_sha256"):
        raise ValueError(
            "Use the original reference dataset manifest recorded by the training batch."
        )
    manifest_path = dataset / "dataset-manifest.json"
    source_records = {
        record["id"]: record for record in json.loads(manifest_path.read_text("utf-8"))["records"]
    }
    for reference in old["references"]:
        source = source_records.get(reference["image_id"])
        if (
            source is None
            or source.get("split") != "train"
            or source.get("captureGroup") != reference["capture_group"]
        ):
            raise ValueError(
                "Training reference identity or capture group does not match the dataset."
            )
    if flux.sha256(manifest_path) != manifest_sha:
        raise ValueError("The source dataset manifest changed during validation planning.")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output = (
        (output_dir or ROOT / "outputs/generator" / f"flux2-synthetic-validation-v1-{stamp}")
        .expanduser()
        .resolve()
    )
    if output.exists():
        raise ValueError(f"Output directory already exists; choose a new one: {output}")
    cases = prompts.build_cases(reference_count=10)
    for index, reference in enumerate(references):
        members = [case for case in cases if case["reference_index"] == index]
        reference["case_count"] = len(members)
        reference["condition_counts"] = dict(Counter(case["condition"] for case in members))
        destination = (
            output / "reference-inputs" / f"ref-{index + 1:02d}-{reference['image_id'][:12]}.png"
        )
        reference["derived_from"] = training._derive_reference(
            reference,
            source_records[reference["image_id"]],
            manifest_sha,
            destination,
        )
    shared_groups = sorted(
        {r["capture_group"] for r in references} & {r["capture_group"] for r in old["references"]}
    )
    intentions = training._intentions(cases)
    return {
        "format": "hide-the-duck-synthetic-validation-generation-plan",
        "version": 1,
        "prompt_revision": prompts.PROMPT_REVISION,
        "seed_start": prompts.SEED_START,
        "status": "planned",
        "review_status": "unreviewed",
        "intended_split": "val",
        "dataset": str(dataset),
        "dataset_manifest_sha256": manifest_sha,
        "output_dir": str(output),
        "training_batch_plan": str(old_path),
        "training_batch_plan_sha256": old_sha,
        "excluded_training_reference_ids": sorted(excluded),
        "reference_count": 10,
        "reference_group_count": len({r["capture_group"] for r in references}),
        "shared_source_capture_groups": shared_groups,
        "reference_selection_note": (
            "Ten original TRAIN reference images, excluding every source image in the training batch. "
            "Source capture groups may still be shared; generated scenes, prompts and seeds are separate. "
            "This validation set measures synthetic performance; real generalisation requires the sealed real test."
        ),
        "planned_generation_count": len(cases),
        "condition_counts": prompts.CANDIDATE_COUNTS.copy(),
        "approved_target": {"count": 50, "condition_counts": prompts.APPROVED_COUNTS.copy()},
        "candidate_allowance_factor": 1.5,
        "selection_rule": (
            "Human-review and annotate 50 usable images, assign them to val, and freeze the same set "
            "for B0, SF55 and SF100 validation. Never add these images to either training collection. "
            "Use separate generated-scene capture groups; check visual near-duplicates against all 100 "
            "training images. Generated candidates are not automatically approved."
        ),
        "case_intentions": intentions,
        "intention_coverage": {
            field: dict(sorted(Counter(item[field] for item in intentions.values()).items()))
            for field in prompts.INTENTION_FIELDS
        },
        "intention_note": "Requested properties and suggested scene groups require human verification.",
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
    path = Path(record["output_dir"]) / "validation-plan.json"
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(record, indent=2) + "\n", "utf-8")
    temporary.replace(path)


def run_batch(record: dict) -> None:
    """Generate only the registered validation cases from checked, distinct reference crops."""
    canonical = build_plan(
        Path(record["dataset"]), Path(record["training_batch_plan"]), Path(record["output_dir"])
    )
    if record != canonical:
        raise ValueError("Validation plan or its input provenance changed; create a fresh plan.")
    payloads = [
        training._input_bytes(reference["derived_from"]) for reference in record["references"]
    ]
    for reference, payload in zip(record["references"], payloads):
        if hashlib.sha256(payload).hexdigest() != reference["derived_from"]["model_input_sha256"]:
            raise ValueError("Derived validation reference changed after planning.")
    output = Path(record["output_dir"])
    output.mkdir(parents=True, exist_ok=False)
    active = None
    try:
        (output / "reference-inputs").mkdir()
        (output / "prompts").mkdir()
        for index, (reference, payload) in enumerate(zip(record["references"], payloads)):
            derived = reference["derived_from"]
            Path(derived["model_input_path"]).write_bytes(payload)
            name = f"ref-{index + 1:02d}-{reference['image_id'][:12]}"
            selected = [case for case in record["cases"] if case["reference_index"] == index]
            prompt_file = output / "prompts" / f"{name}.json"
            prompt_file.write_text(json.dumps(selected, indent=2) + "\n", "utf-8")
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
            active = run
            reference = record["references"][run["reference_index"]]
            derived = reference["derived_from"]
            args = flux.parser().parse_args(
                [
                    "--reference",
                    derived["model_input_path"],
                    "--source-id",
                    reference["image_id"],
                    "--prompts",
                    run["prompt_file"],
                    "--output-dir",
                    run["output_dir"],
                ]
            )
            generated = flux.plan(args)
            selected = [
                case
                for case in record["cases"]
                if case["reference_index"] == run["reference_index"]
            ]
            if (
                generated["reference"]["sha256"] != derived["model_input_sha256"]
                or generated["cases"] != selected
            ):
                raise ValueError("Saved validation inputs differ from the registered plan.")
            generated["reference"].update(
                capture_group=reference["capture_group"], derived_from=copy.deepcopy(derived)
            )
            generated["validation_batch"] = {
                "prompt_revision": record["prompt_revision"],
                "intended_split": "val",
                "plan": str(output / "validation-plan.json"),
                "training_batch_plan_sha256": record["training_batch_plan_sha256"],
                "dataset_manifest_sha256": record["dataset_manifest_sha256"],
                "case_intentions": training._intentions(selected),
                "approved_target": copy.deepcopy(record["approved_target"]),
            }
            run["status"] = "generating"
            _write_plan(record)
            flux.generate(generated)
            run["status"] = generated["status"]
            active = None
            _write_plan(record)
        record["status"] = "generated_unreviewed"
        _write_plan(record)
    except (Exception, KeyboardInterrupt) as error:
        record["status"] = "interrupted" if isinstance(error, KeyboardInterrupt) else "failed"
        record["error"] = str(error) or type(error).__name__
        if active is not None:
            active.update(status=record["status"], error=record["error"])
        _write_plan(record)
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--training-batch",
        type=Path,
        required=True,
        help="Completed v6 full training batch directory or batch-plan.json.",
    )
    parser.add_argument("--dataset", type=Path, default=Path("data/real-pilot-55"))
    parser.add_argument("--output-dir", type=Path, help="New output directory; never overwrite.")
    parser.add_argument("--run", action="store_true", help="Generate; default prints a plan only.")
    args = parser.parse_args(argv)
    try:
        record = build_plan(args.dataset, args.training_batch, args.output_dir)
        if args.run:
            run_batch(record)
        print(json.dumps(record, indent=2))
    except KeyboardInterrupt:
        print(
            "Interrupted; completed files and validation-plan.json were retained.", file=sys.stderr
        )
        return 130
    except (
        ValueError,
        TypeError,
        OSError,
        RuntimeError,
        subprocess.CalledProcessError,
        importlib.metadata.PackageNotFoundError,
    ) as error:
        print(f"Validation generation error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
