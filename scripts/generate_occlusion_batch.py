"""Plan or generate 83 FLUX.2 candidates, with an optional extension to 150."""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

from hide_duck.generation import flux2_mac as flux

ROOT = Path(__file__).resolve().parents[1]
REFERENCE_COUNT = 10
INITIAL_CANDIDATE_COUNTS = {
    "partial": 24,
    "heavy": 24,
    "multiple": 17,
    "no-duck": 9,
    "ordinary": 9,
}
EXTENDED_CANDIDATE_COUNTS = {
    "partial": 45,
    "heavy": 45,
    "multiple": 30,
    "no-duck": 15,
    "ordinary": 15,
}
APPROVED_TARGETS = {
    55: {"partial": 16, "heavy": 16, "multiple": 11, "no-duck": 6, "ordinary": 6},
    100: {"partial": 30, "heavy": 30, "multiple": 20, "no-duck": 10, "ordinary": 10},
}
PILOT_PER_CONDITION = 6
STAGES = ("pilot", "main", "extension")
PROMPT_REVISION = "occlusion-v2"
SEED_START = 650001
SCENES = (
    "a kitchen worktop with a kettle, tiles and a dish towel",
    "a student desk with notebooks, cables and a laptop",
    "a living-room side table beside a sofa and books",
    "a bathroom counter with soap, folded towels and a mirror",
    "a wooden patio bench beside garden pots",
    "a library table with books and a reading lamp",
    "a hallway shelf with keys, a bag and shoes below",
    "a laundry-room shelf with baskets and folded clothes",
    "an outdoor picnic table with a lunch box and leaves",
    "a workshop bench with small tools and storage boxes",
)
VIEWPOINTS = (
    "a low front three-quarter viewpoint",
    "a low rear three-quarter viewpoint with the bill visible in profile",
    "an overhead viewpoint",
    "a left-side viewpoint",
    "a right-side viewpoint",
    "a high diagonal viewpoint",
)
OCCLUSION_VIEWPOINTS = (
    "a straight-on view with the camera at the duck's head height",
    "a horizontal front three-quarter view with the camera at the duck's head height",
)
OCCLUDERS = ("a plain blue ceramic mug", "a closed cardboard carton", "an upright hardback book")
LIGHTING = (
    "soft window daylight",
    "warm evening lamplight",
    "overcast daylight",
    "side lighting with visible shadows",
    "cool indoor ceiling light",
)
DISTANCES = (
    "Show a wide view; each duck should occupy about one tenth of the image width.",
    "Show substantial surroundings; each duck should occupy about one fifth of the image width.",
    "Show a medium-distance view; each duck should occupy about one quarter of the image width.",
)


def _variation(seed: int, field: str, choices: tuple[str, ...]) -> str:
    import hashlib

    digest = hashlib.sha256(f"{seed}:{field}".encode()).digest()
    return choices[int.from_bytes(digest[:8], "big") % len(choices)]


def _prompt(condition: str, seed: int) -> str:
    scene = _variation(seed, "scene", SCENES)
    occluded = condition in {"partial", "heavy", "multiple"}
    view = _variation(seed, "view", OCCLUSION_VIEWPOINTS if occluded else VIEWPOINTS)
    light = _variation(seed, "light", LIGHTING)
    occluder = _variation(seed, "occluder", OCCLUDERS)
    distance = _variation(seed, "distance", DISTANCES)
    setting = f"Replace the entire reference background with a realistic photograph of {scene}. "
    if condition == "no-duck":
        instruction = (
            "Remove the reference duck completely. Show no ducks: no rubber duck toys, "
            "duck sculptures, other duck toys, live ducks, duck drawings, printed ducks "
            "or duck reflections. Include a yellow cup or lemon as a distinct non-duck object. "
            "Show a wide view of the scene."
        )
    else:
        identity = (
            "Use the reference's physical yellow rubber duck design, with an orange bill "
            "and black eyes. "
        )
        if condition == "partial":
            instruction = (
                f"Put {occluder} in the foreground BETWEEN the camera and exactly one duck. "
                "The duck rests on the horizontal surface directly behind this opaque object. "
                "The object's front face must visibly block part of the duck's body. "
                "Its edge must cross the duck's silhouette, leaving the head, orange bill "
                "and at least half of the duck visible. Do not put the duck on top of "
                "the object or beside it with an unobstructed outline. "
            )
        elif condition == "heavy":
            instruction = (
                f"Put {occluder} in the foreground BETWEEN the camera and exactly one duck. "
                "The duck rests on the horizontal surface directly behind this opaque object. "
                "Hide the duck's body, wings and tail behind its front face. Show only the "
                "recognisable yellow head and orange bill above or around the object's edge. "
                "The edge must interrupt the duck's silhouette; do not put the duck on top "
                "of the object or beside it with an exposed body. "
            )
        elif condition == "multiple":
            instruction = (
                "Place exactly 2 separate physical rubber ducks on the horizontal surface. "
                f"Put {occluder} in the foreground BETWEEN the camera and one duck, with "
                "its opaque front face visibly blocking that duck's lower body. Its edge "
                "must interrupt that duck's silhouette. Keep the other duck unobscured "
                "and separate from both objects. Do not put either duck on top of the "
                "occluder. Keep both heads and orange bills identifiable; do not fuse "
                "bodies or count a reflection as another duck. "
            )
        else:
            instruction = "Place exactly one unobscured duck, fully inside the image. "
        if occluded:
            # Establish the overlap before scene details, and avoid views that expose the body.
            instruction = instruction + identity
            distance = "Use a medium view; each duck occupies about one quarter of the image width."
        else:
            instruction = identity + instruction
        instruction += distance
    return (
        instruction + f" Use {view} and {light}. " + setting
        + "Use plausible geometry and shadows, with no added text or watermarks."
    )


def select_references(dataset: Path) -> tuple[list[dict], str]:
    """Validate original training candidates, then spread ten images across their groups."""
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
        groups[group].append(
            {"image_id": image_id, "sha256": image_id, "capture_group": group, "path": str(image)}
        )
    if len(seen) < REFERENCE_COUNT:
        raise ValueError(
            f"Need {REFERENCE_COUNT} valid unobscured, labelled training images; found {len(seen)}."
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


def build_plan(dataset: Path, stage: str = "pilot", output_dir: Path | None = None) -> dict:
    if stage not in STAGES:
        raise ValueError("Stage must be pilot, main or extension.")
    references, manifest_sha = select_references(dataset)
    cases = []
    stage_indices = dict.fromkeys(STAGES, 0)
    # Extension sizes cannot change the pilot/main seeds, prompts or reference assignment.
    stage_seed_offsets = {
        "pilot": 0,
        "main": PILOT_PER_CONDITION * len(INITIAL_CANDIDATE_COUNTS),
        "extension": sum(INITIAL_CANDIDATE_COUNTS.values()),
    }
    for condition, count in EXTENDED_CANDIDATE_COUNTS.items():
        for index in range(count):
            if index < PILOT_PER_CONDITION:
                case_stage = "pilot"
            elif index < INITIAL_CANDIDATE_COUNTS[condition]:
                case_stage = "main"
            else:
                case_stage = "extension"
            seed = SEED_START + stage_seed_offsets[case_stage] + stage_indices[case_stage]
            if case_stage == stage:
                cases.append(
                    {
                        "id": f"v2-{condition}-{index + 1:03d}",
                        "seed": seed,
                        "condition": condition,
                        "reference_index": stage_indices[case_stage] % REFERENCE_COUNT,
                        "prompt": _prompt(condition, seed),
                    }
                )
            stage_indices[case_stage] += 1
    for index, reference in enumerate(references):
        reference_cases = [case for case in cases if case["reference_index"] == index]
        reference["case_count"] = len(reference_cases)
        reference["condition_counts"] = dict(Counter(case["condition"] for case in reference_cases))
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output = (
        (output_dir or ROOT / "outputs" / "generator" / f"flux2-occlusion-{stage}-{stamp}")
        .expanduser()
        .resolve()
    )
    if output.exists():
        raise ValueError(f"Output directory already exists; choose a new one: {output}")
    return {
        "format": "hide-the-duck-occlusion-generation-plan",
        "version": 2,
        "prompt_revision": PROMPT_REVISION,
        "status": "planned",
        "review_status": "unreviewed",
        "stage": stage,
        "dataset": str(dataset.expanduser().resolve()),
        "dataset_manifest_sha256": manifest_sha,
        "output_dir": str(output),
        "reference_count": REFERENCE_COUNT,
        "reference_group_count": len({reference["capture_group"] for reference in references}),
        "reference_selection_note": "Ten images, round-robin by group; not ten independent scenes.",
        "planned_generation_count": len(cases),
        "condition_counts": dict(Counter(case["condition"] for case in cases)),
        "stage_generation_counts": stage_indices,
        "candidate_allowance_factor": 1.5,
        "candidate_targets": {
            "initial": {
                "count": sum(INITIAL_CANDIDATE_COUNTS.values()),
                "condition_counts": INITIAL_CANDIDATE_COUNTS.copy(),
            },
            "extended": {
                "count": sum(EXTENDED_CANDIDATE_COUNTS.values()),
                "condition_counts": EXTENDED_CANDIDATE_COUNTS.copy(),
            },
        },
        "approved_targets": {
            str(count): {"count": count, "condition_counts": targets.copy()}
            for count, targets in APPROVED_TARGETS.items()
        },
        "approved_subset_rule": (
            "The approved 55-image collection must be a fixed subset of the approved "
            "100-image collection. Candidate counts do not establish approval."
        ),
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
    """Save the plan and use the existing runner, retaining completed reference runs."""
    output = Path(record["output_dir"])
    output.mkdir(parents=True, exist_ok=False)
    _write_plan(record)
    try:
        prompt_dir = output / "prompts"
        prompt_dir.mkdir()
        for index, reference in enumerate(record["references"]):
            name = f"ref-{index + 1:02d}-{reference['image_id'][:12]}"
            prompt_file = prompt_dir / f"{name}.json"
            selected = [case for case in record["cases"] if case["reference_index"] == index]
            prompt_file.write_text(json.dumps(selected, indent=2) + "\n", encoding="utf-8")
            record["reference_runs"].append(
                {
                    "image_id": reference["image_id"],
                    "prompt_file": str(prompt_file),
                    "output_dir": str(output / name),
                    "status": "planned",
                }
            )
        record["status"] = "generating"
        _write_plan(record)
        for reference, run in zip(record["references"], record["reference_runs"]):
            args = flux.parser().parse_args(
                [
                    "--reference",
                    reference["path"],
                    "--source-id",
                    reference["image_id"],
                    "--prompts",
                    run["prompt_file"],
                    "--output-dir",
                    run["output_dir"],
                ]
            )
            planned = flux.plan(args)
            if planned["reference"]["sha256"] != reference["sha256"]:
                raise ValueError("A reference image changed after batch planning.")
            planned["reference"]["capture_group"] = reference["capture_group"]
            planned["batch"] = {
                "stage": record["stage"],
                "prompt_revision": record["prompt_revision"],
                "batch_plan": str(output / "batch-plan.json"),
                "dataset_manifest_sha256": record["dataset_manifest_sha256"],
            }
            run["status"] = "generating"
            _write_plan(record)
            flux.generate(planned)
            run["status"] = planned["status"]
            _write_plan(record)
        record["status"] = "generated_unreviewed"
        _write_plan(record)
    except (Exception, KeyboardInterrupt) as error:
        record["status"] = "interrupted" if isinstance(error, KeyboardInterrupt) else "failed"
        record["error"] = str(error) or type(error).__name__
        _write_plan(record)
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=STAGES, default="pilot")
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
