"""Verify controlled probe cropping and provenance without importing the Mac model runtime."""

from __future__ import annotations

import hashlib
import importlib.util
import io
import json
from collections import Counter
from pathlib import Path

import pytest
from PIL import Image

SOURCE = Path(__file__).resolve().parents[1] / "scripts/generate_occlusion_probe.py"
SPEC = importlib.util.spec_from_file_location("occlusion_probe", SOURCE)
assert SPEC is not None and SPEC.loader is not None
probe = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(probe)


@pytest.fixture
def dataset(tmp_path):
    root = tmp_path / "dataset"
    records = []
    for index in range(10):
        image = Image.new("RGB", (100, 80), (20 + index, 70, 100))
        stream = io.BytesIO()
        image.save(stream, format="PNG")
        payload = stream.getvalue()
        image_id = hashlib.sha256(payload).hexdigest()
        record = {
            "id": image_id,
            "image_sha256": image_id,
            "captureGroup": f"train-group-{index % 2}",
            "split": "train",
            "annotationStatus": "labelled",
            "condition": "unobscured",
            "boxes": [[10, 10, 20 + index, 30 + index]],
            "width": 100,
            "height": 80,
            "mime": "image/png",
            "imagePath": f"images/train/duck_{image_id[:16]}.png",
        }
        path = root / record["imagePath"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
        records.append(record)
    write_manifest(root, {"source_kind": "real", "records": records})
    return root


def manifest(root):
    return json.loads((root / "dataset-manifest.json").read_text("utf-8"))


def write_manifest(root, value):
    (root / "dataset-manifest.json").write_text(json.dumps(value), "utf-8")


def test_plan_selects_largest_single_duck_and_computes_padded_crop(dataset, tmp_path):
    selected = manifest(dataset)["records"][-1]
    record = probe.build_plan(dataset, output_dir=tmp_path / "new-probe")
    reference = record["reference"]
    assert reference["original_sha256"] == selected["id"]
    assert reference["original_box_xyxy"] == [10, 10, 29, 39]
    assert reference["crop_xyxy"] == [7, 5, 32, 44]
    assert reference["model_input_size"] == [25, 39]
    assert reference["padding_fraction_per_side"] == 0.15
    assert len(reference["model_input_sha256"]) == 64
    assert reference["dataset_manifest_sha256"] == probe.flux.sha256(
        dataset / "dataset-manifest.json"
    )
    assert record["planned_generation_count"] == 6
    assert Counter(case["condition"] for case in record["cases"]) == {"partial": 3, "heavy": 3}
    assert {case["seed"] for case in record["cases"]} == set(range(660001, 660007))
    assert len({case["id"] for case in record["cases"]}) == 6
    assert not (tmp_path / "new-probe").exists()


def test_crop_is_clamped_to_oriented_image_bounds(dataset, tmp_path):
    value = manifest(dataset)
    value["records"][-1]["boxes"] = [[0, 0, 99, 79]]
    write_manifest(dataset, value)
    record = probe.build_plan(dataset, output_dir=tmp_path / "probe")
    assert record["reference"]["crop_xyxy"] == [0, 0, 100, 80]


def test_explicit_reference_and_full_reference_mode(dataset, tmp_path):
    chosen = manifest(dataset)["records"][0]
    record = probe.build_plan(
        dataset, reference_id=chosen["id"], full_reference=True, output_dir=tmp_path / "probe"
    )
    assert record["reference"]["source_id"] == chosen["id"]
    assert record["reference"]["crop_xyxy"] == [0, 0, 100, 80]
    assert record["reference"]["model_input_size"] == [100, 80]
    assert record["reference"]["padding_fraction_per_side"] == 0
    assert record["reference"]["mode"] == "full-reference"


def test_exif_orientation_defines_crop_coordinates(dataset, tmp_path):
    value = manifest(dataset)
    chosen = value["records"][-1]
    old_path = dataset / chosen["imagePath"]
    with Image.open(old_path) as image:
        exif = Image.Exif()
        exif[274] = 6
        buffer = io.BytesIO()
        image.save(buffer, format="PNG", exif=exif)
    payload = buffer.getvalue()
    image_id = hashlib.sha256(payload).hexdigest()
    chosen.update(
        id=image_id,
        image_sha256=image_id,
        width=80,
        height=100,
        boxes=[[10, 20, 50, 80]],
        imagePath=f"images/train/duck_{image_id[:16]}.png",
    )
    (dataset / chosen["imagePath"]).write_bytes(payload)
    old_path.unlink()
    write_manifest(dataset, value)
    record = probe.build_plan(dataset, reference_id=image_id, output_dir=tmp_path / "probe")
    assert record["reference"]["oriented_size"] == [80, 100]
    assert record["reference"]["crop_xyxy"] == [4, 11, 56, 89]
    with Image.open(io.BytesIO(probe._input_bytes(record["reference"]))) as cropped:
        assert cropped.size == (52, 78)
        assert not cropped.getexif()


@pytest.mark.parametrize("fault", ["bounds", "dimensions", "hash", "source-kind", "nontraining"])
def test_invalid_original_reference_or_metadata_is_refused(dataset, tmp_path, fault):
    value = manifest(dataset)
    chosen = value["records"][-1]
    if fault == "bounds":
        chosen["boxes"] = [[10, 10, 200, 50]]
    elif fault == "dimensions":
        chosen["width"] = 101
    elif fault == "hash":
        (dataset / chosen["imagePath"]).write_bytes(b"changed source")
    elif fault == "source-kind":
        value["source_kind"] = "synthetic"
    else:
        chosen["split"] = "val"
    write_manifest(dataset, value)
    with pytest.raises(ValueError):
        probe.build_plan(dataset, output_dir=tmp_path / "probe")
    assert not (tmp_path / "probe").exists()


@pytest.mark.parametrize("reference_id", ["short-id", "f" * 64])
def test_reference_override_is_restricted_to_selected_full_ids(dataset, reference_id):
    with pytest.raises(ValueError, match="reference-id"):
        probe.build_plan(dataset, reference_id=reference_id)


def test_dry_run_cli_has_no_output_writes_or_model_calls(dataset, tmp_path, monkeypatch, capsys):
    def forbidden(*args):
        pytest.fail("Planning must not call the generator, model planner or downloader")

    for name in ("plan", "generate", "download_model"):
        monkeypatch.setattr(probe.flux, name, forbidden)
    before = {str(path): path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}
    output = tmp_path / "probe"
    assert probe.main(["--dataset", str(dataset), "--output-dir", str(output)]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "planned"
    assert not output.exists()
    assert before == {
        str(path): path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()
    }


def fake_generate(record, *, fail=False):
    root = Path(record["output_dir"])
    root.mkdir()
    for case in record["cases"]:
        path = root / f"{case['id']}-seed-{case['seed']}.png"
        Image.new("RGB", (16, 16), "yellow").save(path, format="PNG")
        record["images"].append(
            {"id": case["id"], "path": path.name, "review_status": "unreviewed"}
        )
        if fail:
            record["status"] = "failed"
            probe.flux.write_manifest(record)
            raise RuntimeError("controlled probe failure")
    record["status"] = "generated_unreviewed"
    probe.flux.write_manifest(record)


@pytest.mark.parametrize("full_reference", [False, True])
def test_run_saves_derived_reference_and_six_cases_with_original_provenance(
    dataset, tmp_path, monkeypatch, full_reference
):
    calls = []

    def generate(record):
        calls.append(record)
        fake_generate(record)

    monkeypatch.setattr(probe.flux, "generate", generate)
    record = probe.build_plan(dataset, full_reference=full_reference, output_dir=tmp_path / "probe")
    reference = record["reference"]
    original = Path(reference["original_path"]).read_bytes()
    probe.run_probe(record)
    assert Path(reference["original_path"]).read_bytes() == original
    output = Path(record["output_dir"])
    assert probe.flux.sha256(output / "reference-input.png") == reference["model_input_sha256"]
    with Image.open(output / "reference-input.png") as image:
        assert list(image.size) == reference["model_input_size"]
    saved = json.loads((output / "probe-plan.json").read_text())
    generated = json.loads((output / "images/manifest.json").read_text())
    assert saved["status"] == generated["status"] == "generated_unreviewed"
    assert len(calls) == 1 and len(calls[0]["cases"]) == 6
    assert len(generated["images"]) == 6
    assert generated["reference"]["source_id"] == reference["original_sha256"]
    assert generated["reference"]["sha256"] == reference["model_input_sha256"]
    assert generated["reference"]["derived_from"] == reference
    assert generated["runtime"]["steps"] == 4 and generated["runtime"]["guidance"] == 1


def test_failed_probe_keeps_completed_image_reference_and_manifests(
    dataset, tmp_path, monkeypatch, capsys
):
    monkeypatch.setattr(probe.flux, "generate", lambda record: fake_generate(record, fail=True))
    output = tmp_path / "failed-probe"
    assert probe.main(["--dataset", str(dataset), "--output-dir", str(output), "--run"]) == 1
    assert "controlled probe failure" in capsys.readouterr().err
    assert (output / "reference-input.png").is_file()
    assert len(list((output / "images").glob("*.png"))) == 1
    assert json.loads((output / "probe-plan.json").read_text())["status"] == "failed"
    assert json.loads((output / "images/manifest.json").read_text())["status"] == "failed"


def test_existing_probe_is_never_overwritten(dataset, tmp_path):
    output = tmp_path / "existing-probe"
    output.mkdir()
    keep = output / "keep.txt"
    keep.write_text("keep previous evidence")
    with pytest.raises(ValueError, match="already exists"):
        probe.build_plan(dataset, output_dir=output)
    assert keep.read_text() == "keep previous evidence"


def test_source_change_after_plan_is_refused_before_creating_output(dataset, tmp_path):
    output = tmp_path / "probe"
    record = probe.build_plan(dataset, output_dir=output)
    Path(record["reference"]["original_path"]).write_bytes(b"changed original")
    with pytest.raises(ValueError, match="SHA-256 changed"):
        probe.run_probe(record)
    assert not output.exists()
