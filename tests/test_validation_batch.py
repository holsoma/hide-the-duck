"""Separate synthetic validation generation, checked without a Mac or model runtime."""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import io
import json
from collections import Counter
from pathlib import Path

import pytest
from PIL import Image

from hide_duck.generation import occlusion_batch as train_prompts
from hide_duck.generation import validation_batch as prompts

SOURCE = Path(__file__).resolve().parents[1] / "scripts/generate_validation_batch.py"
SPEC = importlib.util.spec_from_file_location("validation_batch_cli", SOURCE)
assert SPEC is not None and SPEC.loader is not None
batch = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(batch)


def _save(path, value):
    path.write_text(json.dumps(value), "utf-8")


@pytest.fixture
def inputs(tmp_path):
    dataset = tmp_path / "source-dataset"
    records = []
    for index in range(26):
        buffer = io.BytesIO()
        Image.new("RGB", (80, 60), (index * 9, 150, 80)).save(buffer, format="PNG")
        payload = buffer.getvalue()
        image_id = hashlib.sha256(payload).hexdigest()
        relative = f"images/train/{image_id}.png"
        path = dataset / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
        records.append(
            {
                "id": image_id,
                "image_sha256": image_id,
                "imagePath": relative,
                "split": "train",
                "annotationStatus": "labelled",
                "condition": "unobscured",
                "boxes": [[20, 10, 60, 50]],
                "width": 80,
                "height": 60,
                "mime": "image/png",
                "captureGroup": f"original-group-{index % 2}",
            }
        )
    _save(dataset / "dataset-manifest.json", {"source_kind": "real", "records": records})
    training_dir = tmp_path / "training-batch"
    training_plan = batch.training.build_plan(dataset, output_dir=training_dir)
    training_plan["status"] = "generated_unreviewed"
    training_dir.mkdir()
    _save(training_dir / "batch-plan.json", training_plan)
    return dataset, training_dir


def test_fixed_validation_requests_are_separate_from_training_cases():
    cases = prompts.build_cases()
    training_cases = train_prompts.build_cases()
    assert len(cases) == 75
    assert cases == prompts.build_cases()
    assert Counter(case["condition"] for case in cases) == {
        "partial": 23,
        "heavy": 23,
        "multiple": 15,
        "no-duck": 7,
        "ordinary": 7,
    }
    assert len({case["id"] for case in cases}) == 75
    assert {case["seed"] for case in cases} == set(range(800001, 800076))
    for key in ("id", "seed", "prompt", "background"):
        assert not {case[key] for case in cases} & {case[key] for case in training_cases}
    assert {case["intended_split"] for case in cases} == {"val"}
    assert max(Counter(case["reference_index"] for case in cases).values()) == 8
    assert min(Counter(case["reference_index"] for case in cases).values()) == 7
    assert {case["placement"] for case in cases if case["condition"] != "no-duck"} == set(
        prompts.PLACEMENTS
    )
    for condition in ("partial", "heavy", "multiple", "ordinary"):
        selected = [case for case in cases if case["condition"] == condition]
        assert {case["distance"] for case in selected} == set(prompts.SCALES)
        assert {case["clutter"] for case in selected} == {"low", "moderate", "high"}
        assert {case["distractors"] == "none" for case in selected} == {True, False}
    assert all(
        case["suggested_capture_group"].startswith("synthetic-validation-v1-scene-")
        for case in cases
    )


def test_positive_geometry_and_negative_intentions_are_consistent():
    for case in prompts.build_cases():
        assert all(
            isinstance(case[field], str) and case[field] for field in prompts.INTENTION_FIELDS
        )
        assert case["background"] in case["prompt"]
        if case["condition"] == "no-duck":
            assert case["distance"] == case["placement"] == "not-applicable"
            assert "ZERO DUCKS" in case["prompt"]
            assert "percent" not in case["prompt"]
        else:
            assert case["truncation"] == "none"
            assert "fits inside the frame without clipping" in case["prompt"]
            if case["condition"] == "partial":
                assert "Hide approximately 40 to 50 percent" in case["prompt"]
            if case["condition"] == "heavy":
                assert "Hide approximately 70 to 85 percent" in case["prompt"]
            if case["condition"] == "multiple" and case["distance"] == "extreme-close":
                assert "Secondary width is 8 to 12 percent" in case["prompt"]
    occluded = [case for case in prompts.build_cases() if case["condition"] in {"partial", "heavy"}]
    assert any("entire head" in case["hidden_parts"] for case in occluded)
    assert any("belly" in case["visible_parts"] for case in occluded)
    assert any("upside down" in case["pose"] for case in occluded)


def test_plan_uses_ten_new_training_references_and_records_validation_isolation(inputs, tmp_path):
    dataset, training_dir = inputs
    output = tmp_path / "not-created"
    plan = batch.build_plan(dataset, training_dir, output)
    old = json.loads((training_dir / "batch-plan.json").read_text())
    previous = {reference["image_id"] for reference in old["references"]}
    current = {reference["image_id"] for reference in plan["references"]}
    assert len(current) == 10 and not current & previous
    assert plan["excluded_training_reference_ids"] == sorted(previous)
    assert plan["planned_generation_count"] == 75
    assert plan["approved_target"] == {
        "count": 50,
        "condition_counts": {
            "partial": 15,
            "heavy": 15,
            "multiple": 10,
            "no-duck": 5,
            "ordinary": 5,
        },
    }
    assert plan["intended_split"] == "val" and plan["review_status"] == "unreviewed"
    assert plan["shared_source_capture_groups"] == ["original-group-0", "original-group-1"]
    assert plan["training_batch_plan_sha256"] == batch.flux.sha256(training_dir / "batch-plan.json")
    assert plan["runtime"]["model_revision"] == batch.flux.MODEL_REVISION
    assert plan["runtime"]["width"] == plan["runtime"]["height"] == 768
    for reference in plan["references"]:
        derived = reference["derived_from"]
        assert derived["source_split"] == "train"
        assert derived["original_sha256"] == reference["image_id"]
        assert derived["source_id"] == reference["image_id"]
        assert derived["padding_fraction_per_side"] == 0.15
        assert derived["crop_xyxy"] == [14, 4, 66, 56]
        assert derived["model_input_size"] == [52, 52]
    assert not output.exists()


def test_dry_run_does_not_generate_or_write(inputs, tmp_path, monkeypatch, capsys):
    dataset, training_dir = inputs

    def forbidden(*args):
        pytest.fail("Dry runs must not generate, download or prepare runner outputs")

    for name in ("plan", "generate", "download_model"):
        monkeypatch.setattr(batch.flux, name, forbidden)
    before = {str(path): path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}
    output = tmp_path / "not-created"
    assert (
        batch.main(
            [
                "--dataset",
                str(dataset),
                "--training-batch",
                str(training_dir),
                "--output-dir",
                str(output),
            ]
        )
        == 0
    )
    plan = json.loads(capsys.readouterr().out)
    assert plan["planned_generation_count"] == 75
    assert not output.exists()
    assert before == {
        str(path): path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()
    }


@pytest.mark.parametrize(
    "field,value",
    [
        ("format", "wrong"),
        ("version", 5),
        ("prompt_revision", "occlusion-v2"),
        ("stage", "pilot"),
        ("status", "failed"),
        ("planned_generation_count", 149),
        ("reference_count", 9),
        ("cases", []),
    ],
)
def test_wrong_or_incomplete_training_batch_refused(inputs, field, value):
    dataset, training_dir = inputs
    path = training_dir / "batch-plan.json"
    record = json.loads(path.read_text())
    record[field] = value
    _save(path, record)
    with pytest.raises(ValueError):
        batch.build_plan(dataset, training_dir)


@pytest.mark.parametrize("fault", ["duplicate", "bad-id", "group"])
def test_training_reference_provenance_is_checked(inputs, fault):
    dataset, training_dir = inputs
    path = training_dir / "batch-plan.json"
    record = json.loads(path.read_text())
    if fault == "duplicate":
        record["references"][0] = copy.deepcopy(record["references"][1])
    elif fault == "bad-id":
        record["references"][0]["image_id"] = "not-a-hash"
    else:
        record["references"][0]["capture_group"] = "wrong-group"
    _save(path, record)
    with pytest.raises(ValueError):
        batch.build_plan(dataset, training_dir)


def test_too_few_unused_references_never_falls_back_to_training_sources(inputs):
    dataset, training_dir = inputs
    plan = json.loads((training_dir / "batch-plan.json").read_text())
    old_ids = {reference["image_id"] for reference in plan["references"]}
    manifest_path = dataset / "dataset-manifest.json"
    manifest = json.loads(manifest_path.read_text())
    unused = [record for record in manifest["records"] if record["id"] not in old_ids]
    manifest["records"] = [
        record for record in manifest["records"] if record["id"] in old_ids
    ] + unused[:9]
    _save(manifest_path, manifest)
    with pytest.raises(ValueError, match="Need 10.*found 9"):
        batch.build_plan(dataset, training_dir)


def test_different_source_manifest_is_refused(inputs):
    dataset, training_dir = inputs
    manifest_path = dataset / "dataset-manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["note"] = "new dataset version"
    _save(manifest_path, manifest)
    with pytest.raises(ValueError, match="original reference dataset manifest"):
        batch.build_plan(dataset, training_dir)


def _fake_generate(record):
    Path(record["output_dir"]).mkdir()
    record["status"] = "generated_unreviewed"
    record["images"] = [
        {"id": case["id"], "review_status": "unreviewed"} for case in record["cases"]
    ]
    batch.flux.write_manifest(record)


def test_generation_preserves_original_and_derived_provenance_for_all_75(
    inputs, tmp_path, monkeypatch
):
    dataset, training_dir = inputs
    calls = []

    def generate(record):
        calls.append(record)
        _fake_generate(record)

    monkeypatch.setattr(batch.flux, "generate", generate)
    output = tmp_path / "generated"
    plan = batch.build_plan(dataset, training_dir, output)
    batch.run_batch(plan)
    saved = json.loads((output / "validation-plan.json").read_text())
    assert saved["status"] == "generated_unreviewed"
    assert len(calls) == 10
    assert sum(len(call["cases"]) for call in calls) == 75
    assert len(list((output / "reference-inputs").glob("*.png"))) == 10
    for generated, source in zip(calls, saved["references"]):
        assert generated["reference"]["source_id"] == source["image_id"]
        assert generated["reference"]["sha256"] == source["derived_from"]["model_input_sha256"]
        assert generated["reference"]["derived_from"] == source["derived_from"]
        assert generated["validation_batch"]["intended_split"] == "val"
        assert (
            generated["validation_batch"]["training_batch_plan_sha256"]
            == saved["training_batch_plan_sha256"]
        )
        assert generated["validation_batch"]["approved_target"]["count"] == 50
        assert all(case["intended_split"] == "val" for case in generated["cases"])


@pytest.mark.parametrize("fault", ["prompt", "reference", "training-plan", "source-pixels"])
def test_modified_plan_or_sources_are_rejected_before_output(inputs, tmp_path, monkeypatch, fault):
    dataset, training_dir = inputs
    output = tmp_path / "not-created"
    plan = batch.build_plan(dataset, training_dir, output)
    if fault == "prompt":
        plan["cases"][0]["prompt"] = "changed"
    elif fault == "reference":
        plan["references"][0]["derived_from"]["crop_xyxy"][0] += 1
    elif fault == "training-plan":
        path = training_dir / "batch-plan.json"
        old = json.loads(path.read_text())
        old["note"] = "changed provenance"
        _save(path, old)
    else:
        Path(plan["references"][0]["path"]).write_bytes(b"changed source")
    monkeypatch.setattr(
        batch.flux, "generate", lambda _: pytest.fail("Must reject before generation")
    )
    with pytest.raises(ValueError):
        batch.run_batch(plan)
    assert not output.exists()


@pytest.mark.parametrize("interrupt", [False, True])
def test_later_failure_retains_completed_validation_files(
    inputs, tmp_path, monkeypatch, capsys, interrupt
):
    dataset, training_dir = inputs
    calls = []

    def generate(record):
        calls.append(record)
        if len(calls) == 2:
            raise KeyboardInterrupt() if interrupt else RuntimeError("generation failed")
        _fake_generate(record)

    monkeypatch.setattr(batch.flux, "generate", generate)
    output = tmp_path / "failed"
    result = batch.main(
        [
            "--dataset",
            str(dataset),
            "--training-batch",
            str(training_dir),
            "--output-dir",
            str(output),
            "--run",
        ]
    )
    assert result == (130 if interrupt else 1)
    assert capsys.readouterr().err
    saved = json.loads((output / "validation-plan.json").read_text())
    assert saved["status"] == ("interrupted" if interrupt else "failed")
    assert saved["reference_runs"][0]["status"] == "generated_unreviewed"
    assert saved["reference_runs"][1]["status"] == saved["status"]
    assert saved["reference_runs"][2]["status"] == "planned"
    assert (Path(saved["reference_runs"][0]["output_dir"]) / "manifest.json").is_file()


def test_existing_directory_is_preserved(inputs, tmp_path):
    dataset, training_dir = inputs
    output = tmp_path / "existing"
    output.mkdir()
    keep = output / "keep.txt"
    keep.write_text("original", "utf-8")
    with pytest.raises(ValueError, match="already exists"):
        batch.build_plan(dataset, training_dir, output)
    assert keep.read_text() == "original"
