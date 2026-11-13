import csv
import hashlib
import io
import json
import stat
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from PIL import Image

from hide_duck.data import dataset as dataset_tools
from hide_duck.data.dataset import DatasetError, prepare_dataset, validate_dataset


def _export(tmp_path: Path, *, test: bool = True, negative: bool = True) -> Path:
    source = tmp_path / "export"
    source.mkdir()
    records = []
    specification = [("train", "train-room", "labelled"),
                     ("val", "validation-room", "labelled")]
    if test:
        specification.append(("test", "test-room", "labelled"))
    if negative:
        specification.append(("train", "train-room", "negative"))
    for index, (split, group, status) in enumerate(specification):
        image = Image.new("RGB", (100, 80), (index * 40, 75, 110))
        stream = io.BytesIO()
        image.save(stream, format="PNG")
        data = stream.getvalue()
        image_id = hashlib.sha256(data).hexdigest()
        image_path = f"images/{split}/duck_{image_id[:16]}.png"
        label_path = f"labels/{split}/duck_{image_id[:16]}.txt"
        boxes = [[20, 10, 60, 50]] if status == "labelled" else []
        if index == 0:
            boxes.append([70, 50, 90, 70])
        record = {"id": image_id, "originalName": f"camera-{index}.png", "mime": "image/png",
                  "width": 100, "height": 80, "boxes": boxes, "annotationStatus": status,
                  "reviewStatus": "pending", "captureGroup": group, "split": split,
                  "condition": "no-duck" if status == "negative" else "partial-occlusion",
                  "tags": ["clutter"], "annotator": "Amos", "notes": "A checked capture group",
                  "imagePath": image_path, "labelPath": label_path}
        (source / image_path).parent.mkdir(parents=True, exist_ok=True)
        (source / label_path).parent.mkdir(parents=True, exist_ok=True)
        (source / image_path).write_bytes(data)
        lines = [f"0 {(b[0] + b[2]) / 200:.6f} {(b[1] + b[3]) / 160:.6f} "
                 f"{(b[2] - b[0]) / 100:.6f} {(b[3] - b[1]) / 80:.6f}" for b in boxes]
        (source / label_path).write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
        records.append(record)
    manifest = {"format": "hide-the-duck-annotations", "version": 1, "classes": {"0": "duck"},
                "boxRule": "visible-extent", "coordinateFormat": "pixel-xyxy",
                "imagesIncluded": True, "records": records, "reviewStatus": "pending"}
    _write_manifest(source, manifest)
    (source / "README.txt").write_text("Browser annotation export\n", encoding="utf-8")
    return source


def _manifest(source: Path) -> dict:
    return json.loads((source / "annotations.json").read_text(encoding="utf-8"))


def _write_manifest(source: Path, value: dict) -> None:
    (source / "annotations.json").write_text(json.dumps(value), encoding="utf-8")


def _zip(source: Path, target: Path) -> Path:
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for file in source.rglob("*"):
            if file.is_file():
                archive.write(file, file.relative_to(source).as_posix())
    return target


def test_collection_metadata_survives_preparation_and_category_counts_are_disjoint(tmp_path: Path):
    source = _export(tmp_path)
    manifest = _manifest(source)
    for record in manifest["records"]:
        record.update(primaryCategory="negative" if record["annotationStatus"] == "negative"
                      else "low-light", shotNumber=3, collectionPlan="first-cycle-real")
        record["tags"] = ["small-target", "clutter"]
    _write_manifest(source, manifest)
    output = tmp_path / "prepared"
    report = prepare_dataset(source, output)
    audit = validate_dataset(output / "data.yaml", require_review=False)
    assert audit["dataset_fingerprint"] == report["dataset_fingerprint"]
    assert audit["primary_categories"]["train"] == {"low-light": 1, "negative": 1}
    assert audit["scene_tags"]["train"] == {"small-target": 2, "clutter": 2}
    assert all(record["shotNumber"] == 3 for record in audit["records"])
    assert all(record["collectionPlan"] == "first-cycle-real" for record in audit["records"])


@pytest.mark.parametrize("fields", [
    {"primaryCategory": "unknown"}, {"primaryCategory": "negative"},
    {"primaryCategory": "ordinary"}, {"shotNumber": True}, {"shotNumber": "3"},
    {"shotNumber": 9}, {"collectionPlan": "unknown"},
])
def test_collection_metadata_rejects_invalid_values(tmp_path: Path, fields: dict):
    source = _export(tmp_path)
    manifest = _manifest(source)
    manifest["records"][0].update(fields)
    _write_manifest(source, manifest)
    with pytest.raises(DatasetError):
        prepare_dataset(source, tmp_path / "prepared")


def test_diagnostic_export_has_an_explicit_role_and_cannot_be_used_as_training(tmp_path: Path) -> None:
    source = _export(tmp_path)
    diagnostic = tmp_path / "diagnostic-export"
    diagnostic.mkdir()
    manifest = _manifest(source)
    manifest["records"] = [record for record in manifest["records"] if record["split"] == "val"]
    for record in manifest["records"]:
        record["split"] = "diagnostic"
        record["tags"] = ["low-light", "head-occluded"]
        for key in ("imagePath", "labelPath"):
            old_path = record[key]
            record[key] = old_path.replace("/val/", "/diagnostic/")
            target = diagnostic / record[key]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((source / old_path).read_bytes())
    _write_manifest(diagnostic, manifest)
    output = tmp_path / "prepared-diagnostic"
    report = prepare_dataset(diagnostic, output, required_splits=("diagnostic",))
    assert report["counts"]["diagnostic"]["images"] == len(manifest["records"])
    assert set(report["split_paths"]) == {"diagnostic"}
    assert report["records"][0]["tags"] == ["low-light", "head-occluded"]
    config = yaml.safe_load((output / "data.yaml").read_text(encoding="utf-8"))
    assert config["diagnostic"] == "images/diagnostic"
    assert not any(split in config for split in ("train", "val", "test"))
    with pytest.raises(DatasetError):
        validate_dataset(output / "data.yaml", require_review=False)


def _approve(output: Path, *, reviewer: str = "Sarah") -> None:
    path = output / "reviews.csv"
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    for row in rows:
        row.update(status="approved", reviewer=reviewer, notes="Targets and extent checked")
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["image_id", "reviewer", "status", "notes"])
        writer.writeheader()
        writer.writerows(rows)


def _batch(source: Path, target: Path, splits: set[str]) -> Path:
    target.mkdir()
    manifest = _manifest(source)
    manifest["records"] = [record for record in manifest["records"] if record["split"] in splits]
    for record in manifest["records"]:
        for key in ("imagePath", "labelPath"):
            destination = target / record[key]
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes((source / record[key]).read_bytes())
    _write_manifest(target, manifest)
    return target


@pytest.mark.parametrize("as_zip", [False, True])
def test_prepare_and_review_roundtrip_with_test_and_negatives(tmp_path: Path, as_zip: bool) -> None:
    source = _export(tmp_path)
    original = _manifest(source)
    if as_zip:
        source = _zip(source, tmp_path / "annotations.zip")
    output = tmp_path / "prepared"
    report = prepare_dataset(source, output)
    assert report["source_kind"] == "real"
    assert report["counts"]["train"] == {"images": 2, "objects": 2, "groups": 1, "negatives": 1}
    assert report["counts"]["val"]["objects"] == 1
    assert report["counts"]["test"]["images"] == 1
    assert report["review_counts"] == {"pending": 4}
    assert report["split_paths"]["test"] == str(output / "images" / "test")
    config = yaml.safe_load((output / "data.yaml").read_text(encoding="utf-8"))
    assert config == {"path": ".", "train": "images/train", "val": "images/val",
                      "test": "images/test", "names": {0: "duck"}}
    for record in original["records"]:
        assert hashlib.sha256((output / record["imagePath"]).read_bytes()).hexdigest() == record["id"]
    with pytest.raises(DatasetError, match="Independent review is incomplete"):
        validate_dataset(output / "data.yaml")
    _approve(output)
    validated = validate_dataset(output / "data.yaml")
    assert validated["dataset_fingerprint"] == report["dataset_fingerprint"]
    assert validated["review_counts"] == {"approved": 4}
    assert validated["review_manifest_sha256"] != report["review_manifest_sha256"]


def test_prepared_dataset_is_portable_and_does_not_need_input_config(tmp_path: Path) -> None:
    source = _export(tmp_path, test=False)
    output = tmp_path / "prepared"
    report = prepare_dataset(source, output)
    moved = tmp_path / "new-machine" / "data"
    moved.parent.mkdir()
    output.rename(moved)
    _approve(moved)
    validated = validate_dataset(moved / "data.yaml")
    assert validated["dataset_fingerprint"] == report["dataset_fingerprint"]
    assert validated["dataset_root"] == str(moved)
    assert "test" not in validated["split_paths"]


def test_multiple_batches_require_coverage_only_after_merging(tmp_path: Path) -> None:
    source = _export(tmp_path)
    training = _batch(source, tmp_path / "colleague-training", {"train"})
    validation = _batch(source, tmp_path / "colleague-validation", {"val", "test"})
    validation_zip = _zip(validation, tmp_path / "validation.zip")
    output = tmp_path / "prepared"
    report = prepare_dataset([training, validation_zip], output)
    assert report["counts"]["train"]["images"] == 2
    assert report["counts"]["val"]["images"] == 1
    assert report["counts"]["test"]["images"] == 1
    manifest = json.loads((output / "dataset-manifest.json").read_text(encoding="utf-8"))
    assert [item["name"] for item in manifest["source_exports"]] == [training.name, validation_zip.name]
    assert all(len(item["annotations_sha256"]) == 64 for item in manifest["source_exports"])
    _approve(output)
    assert validate_dataset(output / "data.yaml")["dataset_fingerprint"] == report["dataset_fingerprint"]


@pytest.mark.parametrize("conflict", ["duplicate-image", "capture-group"])
def test_cross_batch_conflicts_are_rejected_before_output(tmp_path: Path, conflict: str) -> None:
    source = _export(tmp_path)
    first = _batch(source, tmp_path / "first", {"train"})
    second = _batch(source, tmp_path / "second",
                    {"train", "val", "test"} if conflict == "duplicate-image" else {"val", "test"})
    if conflict == "capture-group":
        manifest = _manifest(second)
        manifest["records"][0]["captureGroup"] = "train-room"
        _write_manifest(second, manifest)
    output = tmp_path / "prepared"
    message = "Duplicate image SHA" if conflict == "duplicate-image" else "more than one split"
    with pytest.raises(DatasetError, match=message):
        prepare_dataset([first, second], output)
    assert not output.exists()


def test_prepare_refuses_nonempty_output(tmp_path: Path) -> None:
    source = _export(tmp_path)
    output = tmp_path / "prepared"
    output.mkdir()
    (output / "keep.txt").write_text("Original content", encoding="utf-8")
    with pytest.raises(DatasetError, match="nonempty"):
        prepare_dataset(source, output)
    assert (output / "keep.txt").read_text(encoding="utf-8") == "Original content"


@pytest.mark.parametrize("attack", ["traversal", "absolute", "backslash", "symlink",
                                  "duplicate", "bomb", "unexpected"])
def test_unsafe_zip_is_rejected_before_creating_output(tmp_path: Path, attack: str) -> None:
    source = _export(tmp_path)
    archive_path = _zip(source, tmp_path / "unsafe.zip")
    with zipfile.ZipFile(archive_path, "a", compression=zipfile.ZIP_DEFLATED) as archive:
        if attack == "symlink":
            entry = zipfile.ZipInfo("README-link.txt")
            entry.create_system = 3
            entry.external_attr = (stat.S_IFLNK | 0o777) << 16
            archive.writestr(entry, "../../outside")
        elif attack == "bomb":
            archive.writestr("SPLITS_REQUIRED.txt", b"a" * (2 * 1024 * 1024))
        else:
            name = {"traversal": "../escape.txt", "absolute": "/escape.txt",
                    "backslash": "..\\escape.txt", "duplicate": "annotations.json",
                    "unexpected": "train.py"}[attack]
            with pytest.warns(UserWarning) if attack == "duplicate" else _no_warning():
                archive.writestr(name, "bad payload")
    output = tmp_path / "prepared"
    with pytest.raises(DatasetError):
        prepare_dataset(archive_path, output)
    assert not output.exists()
    assert not (tmp_path / "escape.txt").exists()


def _no_warning():
    from contextlib import nullcontext
    return nullcontext()


@pytest.mark.parametrize("fault", ["group-overlap", "duplicate-hash", "unassigned",
                                  "missing-label", "extra-image", "different-hash",
                                  "dimension-mismatch", "label-mismatch", "class-mismatch",
                                  "nan-coordinate", "negative-with-box", "missing-annotator",
                                  "missing-condition", "invalid-condition", "invalid-tag"])
def test_annotation_corruption_is_rejected(tmp_path: Path, fault: str) -> None:
    source = _export(tmp_path)
    manifest = _manifest(source)
    first, validation = manifest["records"][:2]
    if fault == "group-overlap":
        validation["captureGroup"] = first["captureGroup"]
    elif fault == "duplicate-hash":
        validation["id"] = first["id"]
    elif fault == "unassigned":
        first["split"] = "unassigned"
    elif fault == "missing-label":
        (source / first["labelPath"]).unlink()
    elif fault == "extra-image":
        (source / "images/train/duck_aaaaaaaaaaaaaaaa.png").write_bytes(b"unlisted")
    elif fault == "different-hash":
        (source / first["imagePath"]).write_bytes(b"different bytes")
    elif fault == "dimension-mismatch":
        first["width"] = 120
    elif fault == "label-mismatch":
        (source / first["labelPath"]).write_text("0 0.3 0.3 0.1 0.1\n0 0.8 0.75 0.2 0.25\n")
    elif fault == "class-mismatch":
        label_path = source / first["labelPath"]
        label_path.write_text(label_path.read_text().replace("0 ", "1 ", 1))
    elif fault == "nan-coordinate":
        (source / first["labelPath"]).write_text("0 nan 0.3 0.1 0.1\n0 0.8 0.75 0.2 0.25\n")
    elif fault == "negative-with-box":
        manifest["records"][-1]["boxes"] = [[1, 1, 5, 5]]
    elif fault == "missing-annotator":
        first["annotator"] = " "
    elif fault == "missing-condition":
        first["condition"] = "unassigned"
    elif fault == "invalid-condition":
        first["condition"] = []
    elif fault == "invalid-tag":
        first["tags"] = [{}]
    _write_manifest(source, manifest)
    output = tmp_path / "prepared"
    with pytest.raises(DatasetError):
        prepare_dataset(source, output)
    assert not output.exists()


def test_train_and_validation_each_need_positives(tmp_path: Path) -> None:
    source = _export(tmp_path)
    manifest = _manifest(source)
    validation = manifest["records"][1]
    validation.update(boxes=[], annotationStatus="negative", condition="no-duck")
    (source / validation["labelPath"]).write_text("")
    _write_manifest(source, manifest)
    with pytest.raises(DatasetError, match="val split needs"):
        prepare_dataset(source, tmp_path / "prepared")


def test_dataset_manifest_and_annotation_changes_are_detected(tmp_path: Path) -> None:
    source = _export(tmp_path)
    output = tmp_path / "prepared"
    prepare_dataset(source, output)
    _approve(output)
    manifest = _manifest(output)
    manifest["records"][0]["notes"] = "Changed after review"
    _write_manifest(output, manifest)
    with pytest.raises(DatasetError, match="annotations.json changed"):
        validate_dataset(output / "data.yaml")


def test_even_a_matching_pixel_box_edit_invalidates_existing_reviews(tmp_path: Path) -> None:
    source = _export(tmp_path)
    output = tmp_path / "prepared"
    prepare_dataset(source, output)
    _approve(output)
    label = output / _manifest(output)["records"][0]["labelPath"]
    label.write_bytes(label.read_bytes() + b"\n")
    with pytest.raises(DatasetError, match="changed after preparation"):
        validate_dataset(output / "data.yaml")


@pytest.mark.parametrize("reviewer", ["", "Amos", "  aMoS  "])
def test_approval_requires_a_named_different_reviewer(tmp_path: Path, reviewer: str) -> None:
    source = _export(tmp_path)
    output = tmp_path / "prepared"
    prepare_dataset(source, output)
    _approve(output, reviewer=reviewer)
    with pytest.raises(DatasetError, match="reviewer different"):
        validate_dataset(output / "data.yaml")


def test_missing_review_or_unknown_review_identifier_is_rejected(tmp_path: Path) -> None:
    source = _export(tmp_path)
    output = tmp_path / "prepared"
    prepare_dataset(source, output)
    _approve(output)
    path = output / "reviews.csv"
    lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text("\n".join(lines[:-1]), encoding="utf-8")
    with pytest.raises(DatasetError, match="missing one or more"):
        validate_dataset(output / "data.yaml")
    path.unlink()
    with pytest.raises(DatasetError, match="Missing independent review"):
        validate_dataset(output / "data.yaml")


def test_synthetic_data_can_be_audited_but_cannot_train_the_baseline(tmp_path: Path) -> None:
    source = _export(tmp_path)
    output = tmp_path / "synthetic"
    prepare_dataset(source, output, source_kind="synthetic")
    _approve(output)
    with pytest.raises(DatasetError, match="baseline requires real"):
        validate_dataset(output / "data.yaml")
    assert validate_dataset(output / "data.yaml", require_real=False)["source_kind"] == "synthetic"


def test_jpeg_exif_orientation_is_checked_against_visible_dimensions(tmp_path: Path) -> None:
    source = _export(tmp_path)
    manifest = _manifest(source)
    first = manifest["records"][0]
    image = Image.new("RGB", (80, 100), "orange")
    exif = Image.Exif()
    exif[274] = 6  # A clockwise rotation swaps width and height for annotation coordinates.
    stream = io.BytesIO()
    image.save(stream, format="JPEG", exif=exif)
    data = stream.getvalue()
    old_image, old_label = source / first["imagePath"], source / first["labelPath"]
    image_id = hashlib.sha256(data).hexdigest()
    first.update(id=image_id, mime="image/jpeg", originalName="oriented.jpg",
                 imagePath=f"images/train/duck_{image_id[:16]}.jpg",
                 labelPath=f"labels/train/duck_{image_id[:16]}.txt")
    (source / first["imagePath"]).write_bytes(data)
    old_image.unlink()
    old_label.rename(source / first["labelPath"])
    _write_manifest(source, manifest)
    report = prepare_dataset(source, tmp_path / "prepared")
    assert report["counts"]["train"]["objects"] == 2


def test_yaml_cannot_redirect_to_unreviewed_files(tmp_path: Path) -> None:
    source = _export(tmp_path)
    output = tmp_path / "prepared"
    prepare_dataset(source, output)
    _approve(output)
    path = output / "data.yaml"
    path.write_text("path: .\ntrain: ../other-images\nval: images/val\nnames:\n  0: duck\n")
    with pytest.raises(DatasetError, match="Expected train"):
        validate_dataset(path)


def test_only_known_split_caches_are_ignored_in_prepared_datasets(tmp_path: Path) -> None:
    source = _export(tmp_path)
    output = tmp_path / "prepared"
    report = prepare_dataset(source, output)
    _approve(output)
    for split in ("train", "val", "test"):
        (output / "labels" / f"{split}.cache").write_bytes(b"Generated cache, never read by audit")
    assert validate_dataset(output / "data.yaml")["dataset_fingerprint"] == report["dataset_fingerprint"]
    record = _manifest(output)["records"][0]
    image_path = output / record["imagePath"]
    original_image = image_path.read_bytes()
    image_path.write_bytes(b"Changed image while a cache exists")
    with pytest.raises(DatasetError, match="SHA-256 identifier"):
        validate_dataset(output / "data.yaml")
    image_path.write_bytes(original_image)
    label_path = output / record["labelPath"]
    original_label = label_path.read_bytes()
    label_path.write_bytes(b"")
    with pytest.raises(DatasetError, match="object count differs"):
        validate_dataset(output / "data.yaml")
    label_path.write_bytes(original_label)
    (output / "labels" / "unknown.cache").write_bytes(b"Unexpected cache")
    with pytest.raises(DatasetError, match="Unexpected file"):
        validate_dataset(output / "data.yaml")
    (source / "labels/train.cache").write_bytes(b"Untrusted input cache")
    with pytest.raises(DatasetError, match="Unexpected file"):
        prepare_dataset(source, tmp_path / "second")


@pytest.mark.parametrize("split,source_kind", [
    ("train", "synthetic"), ("val", "real"), ("val", "synthetic"), ("test", "real"),
])
@pytest.mark.parametrize("as_zip", [False, True])
def test_single_split_exports_keep_payload_and_review_checks(
    tmp_path: Path, split: str, source_kind: str, as_zip: bool
) -> None:
    full_export = _export(tmp_path)
    source = _batch(full_export, tmp_path / "single-export", {split})
    (source / "SPLITS_REQUIRED.txt").write_text("Browser export has no training YAML yet.\n")
    original = _manifest(source)
    assert not (source / "data.yaml").exists()
    if as_zip:
        source = _zip(source, tmp_path / "single-export.zip")
    output = tmp_path / "single-prepared"
    report = prepare_dataset(source, output, source_kind=source_kind, required_splits=(split,))
    assert report["required_splits"] == [split]
    assert report["source_kind"] == source_kind
    assert report["counts"][split]["images"] == len(original["records"])
    assert report["counts"]["val" if split == "train" else "train"]["images"] == 0
    assert yaml.safe_load((output / "data.yaml").read_text()) == {
        "path": ".", split: f"images/{split}", "names": {0: "duck"},
    }
    with pytest.raises(DatasetError, match="Independent review is incomplete"):
        validate_dataset(output / "data.yaml", require_real=source_kind == "real",
                         required_splits=(split,))
    _approve(output)
    validated = validate_dataset(output / "data.yaml", require_real=source_kind == "real",
                                 required_splits=(split,))
    assert validated["review_counts"] == {"approved": len(original["records"])}
    assert validated["dataset_fingerprint"] == report["dataset_fingerprint"]
    expected = {record["id"]: record for record in original["records"]}
    for record in validated["records"]:
        assert record["id"] in expected
        assert record["image_sha256"] == record["id"]
        assert record["label_sha256"] == hashlib.sha256(
            (output / record["labelPath"]).read_bytes()).hexdigest()
        assert record["boxes"] == expected[record["id"]]["boxes"]
        assert record["captureGroup"] == expected[record["id"]]["captureGroup"]
    missing_split = "val" if split == "train" else "train"
    with pytest.raises(DatasetError, match=f"Expected {missing_split}"):
        validate_dataset(output / "data.yaml", require_real=False)


def test_train_only_synthetic_data_needs_explicit_synthetic_validation(tmp_path: Path) -> None:
    full_export = _export(tmp_path)
    source = _batch(full_export, tmp_path / "training-export", {"train"})
    output = tmp_path / "synthetic-training"
    prepare_dataset(source, output, source_kind="synthetic", required_splits=("train",))
    _approve(output)
    with pytest.raises(DatasetError, match="baseline requires real"):
        validate_dataset(output / "data.yaml", required_splits=("train",))
    assert validate_dataset(output / "data.yaml", require_real=False,
                            required_splits=("train",))["source_kind"] == "synthetic"


def test_real_baseline_still_refuses_train_only_dataset_before_model_loading(tmp_path: Path) -> None:
    from hide_duck.detection.baseline import train_baseline

    full_export = _export(tmp_path)
    source = _batch(full_export, tmp_path / "training-export", {"train"})
    output = tmp_path / "real-training"
    prepare_dataset(source, output, required_splits=("train",))
    _approve(output)

    def forbidden(*args):
        pytest.fail("The real baseline must refuse missing validation before loading a model")

    with pytest.raises(DatasetError, match="Expected val"):
        train_baseline(output / "data.yaml", model_factory=forbidden,
                       output=tmp_path / "baseline-runs", torch_module=object())
    assert not (tmp_path / "baseline-runs").exists()


@pytest.mark.parametrize("split", ["train", "val", "test"])
def test_single_split_still_needs_a_labelled_duck(tmp_path: Path, split: str) -> None:
    full_export = _export(tmp_path)
    source = _batch(full_export, tmp_path / "negative-only-export", {split})
    manifest = _manifest(source)
    for record in manifest["records"]:
        record.update(boxes=[], annotationStatus="negative", condition="no-duck")
        (source / record["labelPath"]).write_text("")
    _write_manifest(source, manifest)
    with pytest.raises(DatasetError, match=f"The {split} split needs images"):
        prepare_dataset(source, tmp_path / "prepared", required_splits=(split,))
    assert not (tmp_path / "prepared").exists()


@pytest.mark.parametrize("required_splits", [(), ("unknown",), ("train", "train"), "train", ["train"], (None,)])
def test_invalid_required_splits_are_rejected_before_io(tmp_path: Path, required_splits) -> None:
    with pytest.raises(DatasetError, match="required_splits"):
        prepare_dataset(tmp_path / "absent", tmp_path / "prepared", required_splits=required_splits)
    with pytest.raises(DatasetError, match="required_splits"):
        validate_dataset(tmp_path / "absent.yaml", required_splits=required_splits)
    assert not (tmp_path / "prepared").exists()


def test_optional_splits_remain_checked_for_group_leakage(tmp_path: Path) -> None:
    source = _export(tmp_path)
    manifest = _manifest(source)
    manifest["records"][1]["captureGroup"] = manifest["records"][0]["captureGroup"]
    _write_manifest(source, manifest)
    with pytest.raises(DatasetError, match="more than one split"):
        prepare_dataset(source, tmp_path / "prepared", required_splits=("train",))
    assert not (tmp_path / "prepared").exists()


@pytest.mark.parametrize("fault", ["image", "label", "same-reviewer"])
def test_train_only_audit_does_not_bypass_payload_integrity_or_reviews(tmp_path: Path, fault: str) -> None:
    full_export = _export(tmp_path)
    source = _batch(full_export, tmp_path / "training-export", {"train"})
    output = tmp_path / "prepared"
    report = prepare_dataset(source, output, source_kind="synthetic", required_splits=("train",))
    _approve(output, reviewer="Amos" if fault == "same-reviewer" else "Sarah")
    record = report["records"][0]
    if fault == "image":
        (output / record["imagePath"]).write_bytes(b"changed image")
        message = "SHA-256 identifier"
    elif fault == "label":
        label = output / record["labelPath"]
        label.write_bytes(label.read_bytes() + b"\n")
        message = "changed after preparation"
    else:
        message = "reviewer different"
    with pytest.raises(DatasetError, match=message):
        validate_dataset(output / "data.yaml", require_real=False, required_splits=("train",))


@pytest.mark.parametrize("extra_yaml_split", [False, True])
def test_yaml_membership_matches_all_audited_splits(tmp_path: Path, extra_yaml_split: bool) -> None:
    full_export = _export(tmp_path)
    source = (_batch(full_export, tmp_path / "training-export", {"train"})
              if extra_yaml_split else full_export)
    output = tmp_path / "prepared"
    prepare_dataset(source, output, required_splits=("train",))
    _approve(output)
    yaml_path = output / "data.yaml"
    config = yaml.safe_load(yaml_path.read_text())
    if extra_yaml_split:
        config["val"] = "images/val"
    else:
        del config["val"]
    yaml_path.write_text(yaml.safe_dump(config))
    with pytest.raises(DatasetError, match="val split in data.yaml does not match"):
        validate_dataset(yaml_path, required_splits=("train",))


@pytest.mark.parametrize("split,source_kind", [
    ("train", "synthetic"), ("val", "real"), ("val", "synthetic"), ("test", "real"),
])
def test_single_split_prepare_and_validate_cli(
    tmp_path: Path, monkeypatch, capsys, split: str, source_kind: str
) -> None:
    source = _batch(_export(tmp_path), tmp_path / "single-export", {split})
    output = tmp_path / "prepared"
    monkeypatch.setattr(sys, "argv", ["hide-duck-data", "prepare", str(source), "--output", str(output),
                                      "--source-kind", source_kind, "--required-splits", split])
    dataset_tools.main()
    report = json.loads(capsys.readouterr().out)
    assert report["required_splits"] == [split]
    assert report["source_kind"] == source_kind
    _approve(output)
    arguments = ["hide-duck-data", "validate", str(output / "data.yaml"), "--required-splits", split]
    if source_kind == "synthetic":
        monkeypatch.setattr(sys, "argv", arguments)
        with pytest.raises(SystemExit) as error:
            dataset_tools.main()
        assert error.value.code == 2
        assert "baseline requires real" in capsys.readouterr().err
        arguments.append("--allow-synthetic")
    monkeypatch.setattr(sys, "argv", arguments)
    dataset_tools.main()
    assert json.loads(capsys.readouterr().out)["review_counts"] == {
        "approved": len(_manifest(source)["records"]),
    }


def test_cli_defaults_still_require_both_training_and_validation(tmp_path: Path, monkeypatch, capsys) -> None:
    source = _batch(_export(tmp_path), tmp_path / "single-export", {"train"})
    output = tmp_path / "prepared"
    monkeypatch.setattr(sys, "argv", ["hide-duck-data", "prepare", str(source), "--output", str(output)])
    with pytest.raises(SystemExit) as error:
        dataset_tools.main()
    assert error.value.code == 2
    assert "val split needs images" in capsys.readouterr().err
    assert not output.exists()


def _windows_permission_error(winerror: int) -> PermissionError:
    error = PermissionError("simulated temporary directory lock")
    error.winerror = winerror
    return error


@pytest.mark.parametrize("winerror", [5, 32])
def test_prepare_retries_transient_windows_directory_locks_without_changing_metadata(
    tmp_path: Path, monkeypatch, winerror: int
) -> None:
    source = _export(tmp_path)
    output = tmp_path / "prepared"
    original_rename = Path.rename
    renames = []
    delays = []

    def rename(path, target):
        if path.name == "dataset" and Path(target) == output:
            renames.append((path, target))
            if len(renames) < 3:
                raise _windows_permission_error(winerror)
        return original_rename(path, target)

    monkeypatch.setattr(dataset_tools, "sys", SimpleNamespace(platform="win32"))
    monkeypatch.setattr(dataset_tools.time, "sleep", delays.append)
    monkeypatch.setattr(Path, "rename", rename)
    report = prepare_dataset(source, output)
    assert len(renames) == 3
    assert delays == [0.05, 0.1]
    assert len({str(path) for path, _ in renames}) == 1
    assert (output / "annotations.json").read_bytes() == (source / "annotations.json").read_bytes()
    assert report["review_counts"] == {"pending": 4}
    _approve(output)
    validated = validate_dataset(output / "data.yaml")
    assert validated["dataset_fingerprint"] == report["dataset_fingerprint"]
    assert validated["review_counts"] == {"approved": 4}
    for record in validated["records"]:
        assert (output / record["imagePath"]).read_bytes() == (source / record["imagePath"]).read_bytes()
        assert (output / record["labelPath"]).read_bytes() == (source / record["labelPath"]).read_bytes()


@pytest.mark.parametrize("winerror", [5, 32])
def test_persistent_windows_directory_lock_stops_after_four_attempts(
    tmp_path: Path, monkeypatch, winerror: int
) -> None:
    staging, output = tmp_path / "staging", tmp_path / "prepared"
    staging.mkdir()
    (staging / "metadata.json").write_text("keep original staged metadata")
    error = _windows_permission_error(winerror)
    attempts = []
    delays = []

    def rename(path, target):
        attempts.append((path, target))
        raise error

    monkeypatch.setattr(dataset_tools, "sys", SimpleNamespace(platform="win32"))
    monkeypatch.setattr(dataset_tools.time, "sleep", delays.append)
    monkeypatch.setattr(Path, "rename", rename)
    with pytest.raises(PermissionError) as raised:
        dataset_tools._rename_prepared_directory(staging, output)
    assert raised.value is error
    assert len(attempts) == 4
    assert delays == pytest.approx([0.05, 0.1, 0.15])
    assert (staging / "metadata.json").read_text() == "keep original staged metadata"
    assert not output.exists()


@pytest.mark.parametrize("platform,error", [
    ("linux", _windows_permission_error(5)),
    ("darwin", _windows_permission_error(32)),
    ("win32", _windows_permission_error(2)),
    ("win32", PermissionError("no Windows error code")),
    ("win32", FileExistsError("target already exists")),
])
def test_directory_rename_does_not_retry_unrelated_errors(
    tmp_path: Path, monkeypatch, platform: str, error: OSError
) -> None:
    staging, output = tmp_path / "staging", tmp_path / "prepared"
    staging.mkdir()
    output.mkdir()
    (output / "keep.txt").write_text("existing output must remain")
    attempts = []

    def rename(path, target):
        attempts.append((path, target))
        raise error

    def forbidden_sleep(_):
        pytest.fail("Unrelated rename errors must fail immediately")

    monkeypatch.setattr(dataset_tools, "sys", SimpleNamespace(platform=platform))
    monkeypatch.setattr(dataset_tools.time, "sleep", forbidden_sleep)
    monkeypatch.setattr(Path, "rename", rename)
    with pytest.raises(type(error)) as raised:
        dataset_tools._rename_prepared_directory(staging, output)
    assert raised.value is error
    assert len(attempts) == 1
    assert (output / "keep.txt").read_text() == "existing output must remain"
