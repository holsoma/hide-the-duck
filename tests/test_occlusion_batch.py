"""Check fixed batch planning without a Mac, model dependencies or generated images."""

from __future__ import annotations

import hashlib
import importlib.util
import io
import json
from pathlib import Path

import pytest
from PIL import Image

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
        buffer = io.BytesIO()
        Image.new("RGB", (80, 60), (index * 11, 150, 200)).save(buffer, format="PNG")
        data = buffer.getvalue()
        image_id = hashlib.sha256(data).hexdigest()
        image_path = f"images/train/duck_{image_id[:16]}.png"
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
                "boxes": [[20, 10, 60, 50]],
                "width": 80,
                "height": 60,
                "mime": "image/png",
                "captureGroup": f"group-{index % 3}",
            }
        )
    write_manifest(root, {"source_kind": "real", "records": records})
    return root


def manifest(root):
    return json.loads((root / "dataset-manifest.json").read_text(encoding="utf-8"))


def write_manifest(root, value):
    (root / "dataset-manifest.json").write_text(json.dumps(value), encoding="utf-8")


def test_full_default_and_stages_share_exactly_the_same_150_cases(dataset):
    full = batch.build_plan(dataset)
    subsets = [batch.build_plan(dataset, stage) for stage in ("pilot", "main", "extension")]
    assert full["stage"] == "full"
    assert full["version"] == 6
    assert full["prompt_revision"] == "occlusion-v6"
    assert full["planned_generation_count"] == 150
    assert full["condition_counts"] == {
        "partial": 45, "heavy": 45, "multiple": 30, "no-duck": 15, "ordinary": 15,
    }
    assert full["stage_generation_counts"] == {"full": 150, "pilot": 30, "main": 53, "extension": 67}
    assert [len(subset["cases"]) for subset in subsets] == [30, 53, 67]
    all_cases = [case for subset in subsets for case in subset["cases"]]
    assert len({case["id"] for case in all_cases}) == 150
    assert {case["seed"] for case in all_cases} == set(range(700001, 700151))
    assert sorted(all_cases, key=lambda case: case["id"]) == sorted(
        full["cases"], key=lambda case: case["id"]
    )
    assert [reference["case_count"] for reference in full["references"]] == [15] * 10
    assert batch.build_plan(dataset)["cases"] == full["cases"]
    for subset in subsets:
        assert [reference["image_id"] for reference in subset["references"]] == [
            reference["image_id"] for reference in full["references"]
        ]
    assert full["candidate_targets"] == {
        "full": {"count": 150, "condition_counts": full["condition_counts"]}
    }
    assert full["approved_targets"] == {
        "55": {"count": 55, "condition_counts": {
            "partial": 16, "heavy": 16, "multiple": 11, "no-duck": 6, "ordinary": 6,
        }},
        "100": {"count": 100, "condition_counts": {
            "partial": 30, "heavy": 30, "multiple": 20, "no-duck": 10, "ordinary": 10,
        }},
    }
    assert full["approved_additions_for_100"] == {
        "partial": 14, "heavy": 14, "multiple": 9, "no-duck": 4, "ordinary": 4,
    }
    assert "fixed subset" in full["approved_subset_rule"]
    assert "identical image bytes, annotations and capture groups" in full["approved_subset_rule"]
    assert full["candidate_allowance_factor"] == 1.5
    assert full["runtime"]["width"] == full["runtime"]["height"] == 768
    assert full["runtime"]["model_revision"] == batch.flux.MODEL_REVISION
    assert set(full["case_intentions"]) == {case["id"] for case in full["cases"]}
    for field in batch.INTENTION_FIELDS:
        assert sum(full["intention_coverage"][field].values()) == 150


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


@pytest.mark.parametrize("stage,expected_count", [(None, 150), ("pilot", 30), ("main", 53), ("extension", 67)])
def test_dry_run_prints_plan_without_writes_or_runner_calls(
    dataset, tmp_path, monkeypatch, capsys, stage, expected_count
):
    def forbidden(*args):
        pytest.fail("Dry runs must not plan runner files, download or generate")

    monkeypatch.setattr(batch.flux, "plan", forbidden)
    monkeypatch.setattr(batch.flux, "generate", forbidden)
    monkeypatch.setattr(batch.flux, "download_model", forbidden)
    before = {str(path): path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}
    output = tmp_path / "not-created"
    args = ["--dataset", str(dataset), "--output-dir", str(output)]
    if stage is not None:
        args.extend(["--stage", stage])
    assert batch.main(args) == 0
    record = json.loads(capsys.readouterr().out)
    assert record["stage"] == (stage or "full")
    assert record["planned_generation_count"] == expected_count
    assert record["status"] == "planned"
    assert record["version"] == 6 and record["prompt_revision"] == "occlusion-v6"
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


@pytest.mark.parametrize("stage,expected_count", [("full", 150), ("pilot", 30), ("main", 53), ("extension", 67)])
def test_run_saves_plan_prompts_and_calls_existing_runner_for_each_reference(
    dataset, tmp_path, monkeypatch, stage, expected_count
):
    calls = []

    def generate(record):
        calls.append(record)
        fake_generate(record)

    monkeypatch.setattr(batch.flux, "generate", generate)
    output = tmp_path / "generated"
    record = batch.build_plan(dataset, stage, output_dir=output)
    batch.run_batch(record)
    saved = json.loads((output / "batch-plan.json").read_text())
    assert saved["status"] == "generated_unreviewed"
    assert saved["review_status"] == "unreviewed"
    assert saved["version"] == 6 and saved["prompt_revision"] == "occlusion-v6"
    assert len(calls) == 10
    assert len(list((output / "prompts").glob("*.json"))) == 10
    assert sum(len(item["cases"]) for item in calls) == expected_count
    for item, run in zip(calls, saved["reference_runs"]):
        reference = saved["references"][run["reference_index"]]
        assert item["reference"]["source_id"] == reference["image_id"]
        assert item["reference"]["capture_group"] == reference["capture_group"]
        derived = item["reference"]["derived_from"]
        assert derived == reference["derived_from"]
        assert derived["source_id"] == derived["original_sha256"] == reference["image_id"]
        assert derived["capture_group"] == reference["capture_group"]
        assert derived["source_split"] == "train"
        assert derived["dataset_manifest_sha256"] == saved["dataset_manifest_sha256"]
        assert derived["original_box_xyxy"] == [20, 10, 60, 50]
        assert derived["crop_xyxy"] == [14, 4, 66, 56]
        assert derived["padding_fraction_per_side"] == 0.15
        assert derived["mode"] == "padded-label-box-crop"
        assert derived["model_input_size"] == [52, 52]
        assert derived["model_input_sha256"] != reference["image_id"]
        assert item["reference"]["sha256"] == derived["model_input_sha256"]
        input_path = Path(item["reference"]["path"])
        assert input_path.parent == output / "reference-inputs"
        assert batch.flux.sha256(input_path) == derived["model_input_sha256"]
        with Image.open(input_path) as crop:
            assert crop.format == "PNG" and crop.size == (52, 52)
            assert crop.mode == "RGB" and not crop.info
        assert item["batch"]["case_intentions"] == {
            case["id"]: saved["case_intentions"][case["id"]] for case in item["cases"]
        }
        assert item["batch"]["stage"] == stage
        assert item["batch"]["prompt_revision"] == saved["prompt_revision"]
        assert item["runtime"]["width"] == item["runtime"]["height"] == 768
        manifest_path = Path(item["output_dir"]) / "manifest.json"
        per_reference = json.loads(manifest_path.read_text())
        assert per_reference["status"] == "generated_unreviewed"
        assert per_reference["batch"]["prompt_revision"] == "occlusion-v6"
        assert all(case["id"].startswith("v6-") for case in per_reference["cases"])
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
    assert saved["reference_runs"][1]["status"] == "failed"
    assert saved["reference_runs"][2]["status"] == "planned"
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


@pytest.mark.parametrize(
    "change,message",
    [
        ({"width": 79}, "oriented dimensions"),
        ({"width": True}, "positive integers"),
        ({"width": 50000, "height": 50000}, "24 million"),
        ({"mime": "image/jpeg"}, "recorded MIME"),
        ({"mime": None}, "recorded MIME"),
        ({"boxes": [[20, 10, 20, 50]]}, "positive area"),
        ({"boxes": [[20, 10, 81, 50]]}, "positive area"),
        ({"boxes": [[1, 1, 2, 2]]}, "at least 16 pixels"),
        ({"boxes": [[20.0, 10, 60, 50]]}, "integer-coordinate"),
        ({"boxes": [[20, 10, 60, 50], [1, 1, 4, 4]]}, "exactly one"),
    ],
)
def test_invalid_crop_source_refused_during_planning(dataset, change, message):
    selected = batch.select_references(dataset)[0][0]["image_id"]
    value = manifest(dataset)
    source = next(record for record in value["records"] if record["id"] == selected)
    source.update(change)
    write_manifest(dataset, value)
    with pytest.raises(ValueError, match=message):
        batch.build_plan(dataset)


def test_crop_uses_oriented_coordinates_and_removes_metadata(tmp_path):
    path = tmp_path / "oriented.jpg"
    original = Image.new("RGB", (60, 80), "red")
    original.paste("blue", (0, 0, 60, 40))
    exif = Image.Exif()
    exif[274] = 6
    original.save(path, exif=exif)
    image_id = batch.flux.sha256(path)
    reference = {"path": str(path), "sha256": image_id, "image_id": image_id, "capture_group": "a"}
    source = {"width": 80, "height": 60, "boxes": [[0, 0, 40, 40]], "mime": "image/jpeg"}
    derived = batch._derive_reference(reference, source, "a" * 64, tmp_path / "input.png")
    assert derived["crop_xyxy"] == [0, 0, 46, 46]
    assert derived["oriented_size"] == [80, 60]
    with Image.open(io.BytesIO(batch._input_bytes(derived))) as crop:
        assert crop.size == (46, 46)
        assert crop.getpixel((5, 5))[0] > 240
        assert crop.getpixel((43, 5))[2] > 240
        assert not crop.getexif() and not crop.info
    assert not (tmp_path / "input.png").exists()


def test_animated_reference_refused(tmp_path):
    path = tmp_path / "animated.png"
    Image.new("RGB", (80, 60), "red").save(
        path, save_all=True, append_images=[Image.new("RGB", (80, 60), "blue")], duration=100,
    )
    image_id = batch.flux.sha256(path)
    reference = {"path": str(path), "sha256": image_id, "image_id": image_id, "capture_group": "a"}
    source = {"width": 80, "height": 60, "boxes": [[20, 10, 60, 50]], "mime": "image/png"}
    with pytest.raises(ValueError, match="still JPEG/PNG"):
        batch._derive_reference(reference, source, "a" * 64, tmp_path / "input.png")


@pytest.mark.parametrize("fault", ["source", "manifest", "crop"])
def test_changed_source_or_crop_is_refused_before_output_creation(dataset, tmp_path, monkeypatch, fault):
    output = tmp_path / "not-created"
    record = batch.build_plan(dataset, output_dir=output)
    if fault == "source":
        Path(record["references"][0]["path"]).write_bytes(b"changed")
        message = "original reference SHA-256 changed"
    elif fault == "manifest":
        value = manifest(dataset)
        value["note"] = "changed after planning"
        write_manifest(dataset, value)
        message = "manifest changed"
    else:
        record["references"][0]["derived_from"]["crop_xyxy"][0] += 1
        message = "Derived reference bytes changed"
    monkeypatch.setattr(batch.flux, "generate", lambda _: pytest.fail("Must fail before generation"))
    with pytest.raises(ValueError, match=message):
        batch.run_batch(record)
    assert not output.exists()


@pytest.mark.parametrize("fault", ["version", "revision", "case", "count", "intentions"])
def test_changed_batch_plan_refused_before_output_creation(dataset, tmp_path, fault):
    output = tmp_path / "not-created"
    record = batch.build_plan(dataset, output_dir=output)
    if fault == "version":
        record["version"] = 2
    elif fault == "revision":
        record["prompt_revision"] = "occlusion-v2"
    elif fault == "case":
        record["cases"][0]["prompt"] = "a different prompt"
    elif fault == "count":
        record["planned_generation_count"] = 149
    else:
        record["case_intentions"] = {}
    with pytest.raises(ValueError, match="registered plan"):
        batch.run_batch(record)
    assert not output.exists()


def test_keyboard_interrupt_preserves_completed_run(dataset, tmp_path, monkeypatch, capsys):
    calls = []

    def generate(record):
        calls.append(record)
        if len(calls) == 2:
            raise KeyboardInterrupt()
        fake_generate(record)

    monkeypatch.setattr(batch.flux, "generate", generate)
    output = tmp_path / "interrupted-batch"
    assert batch.main(["--dataset", str(dataset), "--output-dir", str(output), "--run"]) == 130
    assert "Interrupted" in capsys.readouterr().err
    saved = json.loads((output / "batch-plan.json").read_text())
    assert saved["status"] == "interrupted"
    assert saved["reference_runs"][0]["status"] == "generated_unreviewed"
    assert saved["reference_runs"][1]["status"] == "interrupted"
    assert saved["reference_runs"][2]["status"] == "planned"
    assert (Path(saved["reference_runs"][0]["output_dir"]) / "manifest.json").is_file()
