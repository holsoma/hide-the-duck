"""Check that public gallery derivatives retain review provenance and omit private data."""

import csv
import hashlib
import importlib.util
import io
import json
from pathlib import Path

import pytest
from PIL import Image

from hide_duck.data.dataset import DatasetError, prepare_dataset

SOURCE = Path(__file__).resolve().parents[1] / "app" / "export_collection.py"
SPEC = importlib.util.spec_from_file_location("collection_export", SOURCE)
exporter = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(exporter)


@pytest.fixture
def reviewed_source(tmp_path):
    labels = tmp_path / "labels"
    batch = labels / "private-batch-name"
    batch.mkdir(parents=True)
    records = []
    for index, split in enumerate(("train", "val")):
        image = Image.new("RGB", (1200, 1600), (50 + index * 100, 75, 110))
        exif = Image.Exif()
        exif[270] = "private-camera-description"
        stream = io.BytesIO()
        image.save(stream, format="JPEG", exif=exif)
        payload = stream.getvalue()
        image_id = hashlib.sha256(payload).hexdigest()
        image_path = f"images/{split}/duck_{image_id[:16]}.jpg"
        label_path = f"labels/{split}/duck_{image_id[:16]}.txt"
        (batch / image_path).parent.mkdir(parents=True)
        (batch / image_path).write_bytes(payload)
        (batch / label_path).parent.mkdir(parents=True)
        (batch / label_path).write_text("0 0.333333 0.375000 0.500000 0.500000\n")
        records.append({
            "id": image_id, "originalName": "private-camera-file.jpg", "mime": "image/jpeg",
            "width": 1200, "height": 1600, "boxes": [[100, 200, 700, 1000]],
            "annotationStatus": "labelled", "reviewStatus": "pending",
            "captureGroup": f"private-room-{split}", "split": split,
            "condition": "partial-occlusion", "tags": ["clutter"],
            "annotator": "private-annotator", "notes": "private-annotation-note",
            "imagePath": image_path, "labelPath": label_path,
        })
    manifest = {
        "format": "hide-the-duck-annotations", "version": 1, "classes": {"0": "duck"},
        "boxRule": "visible-extent", "coordinateFormat": "pixel-xyxy",
        "imagesIncluded": True, "records": records,
    }
    (batch / "annotations.json").write_text(json.dumps(manifest), encoding="utf-8")
    dataset = tmp_path / "prepared"
    prepare_dataset(batch, dataset)
    reviews = dataset / "reviews.csv"
    with reviews.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    for row in rows:
        row.update(reviewer="independent-reviewer", status="approved", notes="private-review-note")
    with reviews.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=["image_id", "reviewer", "status", "notes"])
        writer.writeheader()
        writer.writerows(rows)
    return labels, dataset, records


def selection(record, filename="fixture"):
    return ((record["id"][:16], filename, "Partial occlusion", "The duck is partly covered."),)


@pytest.mark.parametrize("max_edge,image_size,thumbnail_size,boxes", [
    (64, (48, 64), (48, 64), [[4.0, 8.0, 28.0, 40.0]]),
    (1200, (900, 1200), (360, 480), [[75.0, 150.0, 525.0, 750.0]]),
])
def test_only_selected_training_pixels_and_public_facts_are_exported(
    reviewed_source, tmp_path, max_edge, image_size, thumbnail_size, boxes,
):
    labels, dataset, records = reviewed_source
    output = tmp_path / "public"
    path = exporter.export_collection(labels, dataset, output, selections=selection(records[0]),
                                      max_edge=max_edge)
    value = json.loads(path.read_text())
    photo = value["gallery"][0]
    assert photo["image"] == "assets/gallery/fixture.jpg"
    assert photo["thumbnail"] == "assets/gallery/fixture-thumb.jpg"
    assert photo["reviewStatus"] == "approved" and photo["split"] == "train"
    assert (photo["width"], photo["height"]) == image_size
    assert photo["boxes"] == boxes
    for filename, expected_size in (("fixture.jpg", image_size),
                                    ("fixture-thumb.jpg", thumbnail_size)):
        with Image.open(output / "gallery" / filename) as image:
            assert image.size == expected_size
            assert not image.getexif()
            assert not {"exif", "icc_profile", "comment", "xmp"}.intersection(image.info)
    assert {file.relative_to(output).as_posix() for file in output.rglob("*") if file.is_file()} == {
        "collection.json", "gallery/fixture.jpg", "gallery/fixture-thumb.jpg",
        "training/baseline.json",
    }
    assert all("private" not in file.read_text() for file in output.rglob("*.json"))
    baseline = json.loads((output / "training" / "baseline.json").read_text())
    assert baseline["dataset"]["images"] == 2
    assert baseline["configured_training"]["settings_verified_for_published_run"] is False
    assert baseline["run"]["metrics_status"] == "awaiting_export"
    assert value["matrix"][4]["counts"] == {"train": 1, "validation": 1, "test": None}


def test_source_changed_since_review_preserves_public_manifest(reviewed_source, tmp_path):
    labels, dataset, records = reviewed_source
    output = tmp_path / "public"
    output.mkdir()
    previous = output / "collection.json"
    previous.write_text("existing public export")
    source = labels / "private-batch-name" / records[0]["imagePath"]
    source.write_bytes(b"changed since review")
    with pytest.raises(ValueError, match="differs from the reviewed"):
        exporter.export_collection(labels, dataset, output, selections=selection(records[0]))
    assert previous.read_text() == "existing public export"
    assert not (output / "gallery").exists()


def test_validation_image_cannot_be_published_as_training(reviewed_source, tmp_path):
    labels, dataset, records = reviewed_source
    output = tmp_path / "public"
    with pytest.raises(ValueError, match="only training photographs"):
        exporter.export_collection(labels, dataset, output, selections=selection(records[1]))
    assert not output.exists()


def test_pending_independent_review_refuses_export(reviewed_source, tmp_path):
    labels, dataset, records = reviewed_source
    reviews = dataset / "reviews.csv"
    reviews.write_text(reviews.read_text().replace(",approved,", ",pending,"))
    output = tmp_path / "public"
    with pytest.raises(DatasetError, match="Independent review is incomplete"):
        exporter.export_collection(labels, dataset, output, selections=selection(records[0]))
    assert not output.exists()


def test_source_path_cannot_escape_annotation_export(reviewed_source, tmp_path):
    labels, dataset, records = reviewed_source
    manifest_path = labels / "private-batch-name" / "annotations.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["records"][0]["imagePath"] = "../outside.jpg"
    manifest_path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="remain inside"):
        exporter.export_collection(labels, dataset, tmp_path / "public",
                                   selections=selection(records[0]))


@pytest.mark.parametrize("filename", ["../outside", "image.jpg", "bad/name"])
def test_unsafe_output_filename_is_rejected(reviewed_source, tmp_path, filename):
    labels, dataset, records = reviewed_source
    output = tmp_path / "public"
    with pytest.raises(ValueError, match="plain filename"):
        exporter.export_collection(labels, dataset, output,
                                   selections=selection(records[0], filename))
    assert not output.exists()
