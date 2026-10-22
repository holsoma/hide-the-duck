"""Check fixed batch planning without a Mac, model dependencies or generated images."""

from __future__ import annotations

import hashlib
import importlib.util
import json
from collections import Counter
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[1] / "scripts" / "generate_occlusion_batch.py"
SPEC = importlib.util.spec_from_file_location("occlusion_batch", SOURCE)
assert SPEC is not None and SPEC.loader is not None
batch = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(batch)


@pytest.fixture
def dataset(tmp_path):
    root = tmp_path / "dataset"
    records = []
    for index in range(16):
        data = f"original training photograph {index}".encode()
        image_id = hashlib.sha256(data).hexdigest()
        image_path = f"images/train/duck_{image_id[:16]}.jpg"
        image = root / image_path
        image.parent.mkdir(parents=True, exist_ok=True)
        image.write_bytes(data)
        records.append(
            {
                "id": image_id,
                "image_sha256": image_id,
                "imagePath": image_path,
                "split": "train",
                "annotationStatus": "labelled",
                "condition": "unobscured",
                "boxes": [[1, 1, 10, 10]],
                "captureGroup": f"group-{index % 3}",
            }
        )
    write_manifest(root, {"source_kind": "real", "records": records})
    return root


def manifest(root):
    return json.loads((root / "dataset-manifest.json").read_text(encoding="utf-8"))


def write_manifest(root, value):
    (root / "dataset-manifest.json").write_text(json.dumps(value), encoding="utf-8")


def test_stages_have_fixed_counts_and_globally_unique_cases_and_seeds(dataset):
    pilot = batch.build_plan(dataset)
    main = batch.build_plan(dataset, "main")
    assert pilot["condition_counts"] == dict.fromkeys(batch.TOTAL_COUNTS, 6)
    assert main["condition_counts"] == {
        "partial": 69,
        "heavy": 69,
        "multiple": 54,
        "no-duck": 39,
        "ordinary": 39,
    }
    assert len(pilot["cases"]) == 30
    assert len(main["cases"]) == 270
    all_cases = pilot["cases"] + main["cases"]
    assert Counter(case["condition"] for case in all_cases) == batch.TOTAL_COUNTS
    assert len({case["id"] for case in all_cases}) == 300
    assert {case["seed"] for case in all_cases} == set(range(640001, 640301))
    assert [reference["image_id"] for reference in pilot["references"]] == [
        reference["image_id"] for reference in main["references"]
    ]
    assert [reference["case_count"] for reference in pilot["references"]] == [3] * 10
    assert [reference["case_count"] for reference in main["references"]] == [27] * 10
    assert batch.build_plan(dataset)["cases"] == pilot["cases"]


def test_reference_choice_is_round_robin_by_sorted_groups_and_stable_under_reordering(dataset):
    references, digest = batch.select_references(dataset)
    assert [reference["capture_group"] for reference in references] == [
        "group-0",
        "group-1",
        "group-2",
    ] * 3 + ["group-0"]
    assert digest == hashlib.sha256((dataset / "dataset-manifest.json").read_bytes()).hexdigest()
    value = manifest(dataset)
    value["records"].reverse()
    write_manifest(dataset, value)
    assert batch.select_references(dataset)[0] == references
    assert batch.build_plan(dataset)["reference_group_count"] == 3


def test_reference_selection_excludes_nontraining_occluded_negative_and_unlabelled_images(dataset):
    value = manifest(dataset)
    changes = [
        {"split": "val"},
        {"split": "test"},
        {"condition": "heavy-occlusion"},
        {"annotationStatus": "negative"},
        {"boxes": []},
        {"annotationStatus": "pending"},
    ]
    excluded = set()
    for record, change in zip(value["records"], changes):
        excluded.add(record["id"])
        record.update(change)
    write_manifest(dataset, value)
    references, _ = batch.select_references(dataset)
    assert len(references) == 10
    assert not excluded.intersection(reference["image_id"] for reference in references)


@pytest.mark.parametrize("fault", ["synthetic", "short", "missing-manifest"])
def test_invalid_dataset_refused(dataset, fault):
    value = manifest(dataset)
    if fault == "synthetic":
        value["source_kind"] = "synthetic"
        write_manifest(dataset, value)
        message = "source_kind must be real"
    elif fault == "short":
        value["records"] = value["records"][:9]
        write_manifest(dataset, value)
        message = "Need 10.*found 9"
    else:
        (dataset / "dataset-manifest.json").unlink()
        message = "dataset-manifest.json"
    with pytest.raises(ValueError, match=message):
        batch.build_plan(dataset)


@pytest.mark.parametrize(
    "path",
    [
        "../outside.jpg",
        "/outside.jpg",
        "C:/outside.jpg",
        "images\\train\\duck.jpg",
        "images/val/duck.jpg",
        "images/train/../outside.jpg",
    ],
)
def test_unsafe_or_wrong_split_reference_paths_refused(dataset, path):
    value = manifest(dataset)
    value["records"][0]["imagePath"] = path
    write_manifest(dataset, value)
    with pytest.raises(ValueError, match="Unsafe reference image path"):
        batch.build_plan(dataset)


@pytest.mark.parametrize("fault", ["missing-image", "changed-image", "stored-hash", "duplicate"])
def test_missing_or_corrupted_reference_refused_even_with_ten_other_candidates(dataset, fault):
    value = manifest(dataset)
    record = value["records"][0]
    if fault == "missing-image":
        (dataset / record["imagePath"]).unlink()
        message = "image is missing"
    elif fault == "changed-image":
        (dataset / record["imagePath"]).write_bytes(b"changed contents")
        message = "SHA-256 does not match"
    elif fault == "stored-hash":
        record["image_sha256"] = "a" * 64
        message = "SHA-256 does not match"
    else:
        value["records"].append(record.copy())
        message = "Duplicate reference"
    write_manifest(dataset, value)
    with pytest.raises(ValueError, match=message):
        batch.build_plan(dataset)


def test_prompts_vary_scenes_and_preserve_intended_counts(dataset):
    record = batch.build_plan(dataset, "main")
    for condition in batch.TOTAL_COUNTS:
        prompts = [case["prompt"] for case in record["cases"] if case["condition"] == condition]
        assert len({prompt.split("Use ")[0] for prompt in prompts}) > 3
    negative = next(case["prompt"] for case in record["cases"] if case["condition"] == "no-duck")
    assert "Remove the reference duck completely" in negative
    assert all(term in negative for term in ("duck sculptures", "duck toys", "duck drawings"))
    multiple = [case["prompt"] for case in record["cases"] if case["condition"] == "multiple"]
    assert any("exactly 2 separate physical rubber ducks" in prompt for prompt in multiple)
    assert any("exactly 3 separate physical rubber ducks" in prompt for prompt in multiple)
    assert all("Partly hide one" in prompt for prompt in multiple)


def test_default_dry_run_prints_plan_without_writes_or_runner_calls(
    dataset, tmp_path, monkeypatch, capsys
):
    def forbidden(*args):
        pytest.fail("Dry runs must not plan runner files, download or generate")

    monkeypatch.setattr(batch.flux, "plan", forbidden)
    monkeypatch.setattr(batch.flux, "generate", forbidden)
    monkeypatch.setattr(batch.flux, "download_model", forbidden)
    before = {str(path): path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}
    output = tmp_path / "not-created"
    assert batch.main(["--dataset", str(dataset), "--output-dir", str(output)]) == 0
    record = json.loads(capsys.readouterr().out)
    assert record["stage"] == "pilot"
    assert record["planned_generation_count"] == 30
    assert record["status"] == "planned"
    assert not output.exists()
    assert before == {
        str(path): path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()
    }


def fake_generate(record):
    output = Path(record["output_dir"])
    output.mkdir()
    record["status"] = "generated_unreviewed"
    record["images"] = [
        {"id": case["id"], "review_status": "unreviewed"} for case in record["cases"]
    ]
    batch.flux.write_manifest(record)


def test_run_saves_plan_prompts_and_calls_existing_runner_for_each_reference(
    dataset, tmp_path, monkeypatch
):
    calls = []

    def generate(record):
        calls.append(record)
        fake_generate(record)

    monkeypatch.setattr(batch.flux, "generate", generate)
    output = tmp_path / "generated"
    record = batch.build_plan(dataset, output_dir=output)
    batch.run_batch(record)
    saved = json.loads((output / "batch-plan.json").read_text())
    assert saved["status"] == "generated_unreviewed"
    assert saved["review_status"] == "unreviewed"
    assert len(calls) == 10
    assert len(list((output / "prompts").glob("*.json"))) == 10
    assert all(len(item["cases"]) == 3 for item in calls)
    for item, reference in zip(calls, saved["references"]):
        assert item["reference"]["source_id"] == reference["image_id"]
        assert item["reference"]["capture_group"] == reference["capture_group"]
        assert item["batch"]["stage"] == "pilot"
        manifest_path = Path(item["output_dir"]) / "manifest.json"
        assert json.loads(manifest_path.read_text())["status"] == "generated_unreviewed"
        assert all(image["review_status"] == "unreviewed" for image in item["images"])


def test_failed_later_reference_returns_nonzero_and_retains_completed_files(
    dataset, tmp_path, monkeypatch, capsys
):
    calls = []

    def generate(record):
        calls.append(record)
        if len(calls) == 2:
            raise RuntimeError("bounded generation failure")
        fake_generate(record)

    monkeypatch.setattr(batch.flux, "generate", generate)
    output = tmp_path / "failed-batch"
    assert batch.main(["--dataset", str(dataset), "--output-dir", str(output), "--run"]) == 1
    assert "bounded generation failure" in capsys.readouterr().err
    saved = json.loads((output / "batch-plan.json").read_text())
    assert saved["status"] == "failed"
    assert saved["reference_runs"][0]["status"] == "generated_unreviewed"
    assert (Path(saved["reference_runs"][0]["output_dir"]) / "manifest.json").is_file()
    assert len(list((output / "prompts").glob("*.json"))) == 10


def test_existing_output_is_never_overwritten(dataset, tmp_path):
    output = tmp_path / "existing"
    output.mkdir()
    keep = output / "keep.txt"
    keep.write_text("keep")
    with pytest.raises(ValueError, match="already exists"):
        batch.build_plan(dataset, output_dir=output)
    assert keep.read_text() == "keep"
