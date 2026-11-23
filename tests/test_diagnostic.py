import copy
import io
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image, ImageOps

from hide_duck.data import diagnostic as data_tools
from hide_duck.data.dataset import DatasetError
from hide_duck.detection import compare, diagnostic
from hide_duck.tracking import diagnostic_report
from hide_duck.tracking.diagnostic_report import load_results


def test_diagnostic_overlay_keeps_both_styles_for_coincident_boxes(tmp_path):
    Image.new("RGB", (160, 100), "#303030").save(tmp_path / "photo.png")
    box = [30, 25, 120, 75]
    record = {"id": "photo", "imagePath": "photo.png", "width": 160, "height": 100, "boxes": [box]}
    detections = [{"image_id": "photo", "detections": [{"box": box, "confidence": 0.9}]}]
    rows = [{"image_id": "photo", "primary_category": "ordinary", "capture_group": "scene", "shot": 1}]
    diagnostic.write_examples(tmp_path / "examples", {"dataset_root": str(tmp_path), "records": [record]},
                              detections, rows, 0.25)
    with Image.open(tmp_path / "examples/photo.jpg") as overlay:
        # At the lower edge the cyan dots have visible gaps above the background.
        line = [overlay.getpixel((x, 77)) for x in range(35, 115)]
        dotted = [b > r + 45 and g > r + 45 for r, g, b in line]
        assert sum(on and not before for before, on in zip(dotted, dotted[1:])) >= 6
        # Just inside that same edge the coincident orange line is continuous.
        for x in range(35, 115):
            r, g, b = overlay.getpixel((x, 73))
            assert r > g + 40 and r > b + 55


def test_metadata_removal_preserves_oriented_pixels_and_only_orientation():
    image = Image.new("RGB", (20, 30), "yellow")
    image.putpixel((2, 4), (1, 20, 240))
    metadata = Image.Exif()
    metadata[274] = 6
    metadata[271] = "Private camera"
    metadata[306] = "2026:11:10 12:34:56"
    metadata[34853] = {1: "N", 2: (1.0, 2.0, 3.0), 3: "E", 4: (103.0, 5.0, 6.0)}
    source = io.BytesIO()
    image.save(source, format="JPEG", exif=metadata)
    cleaned = data_tools.strip_jpeg_metadata(source.getvalue() + b"\x00\x00\x00")
    assert cleaned.endswith(b"\xff\xd9")
    with Image.open(io.BytesIO(source.getvalue())) as original, Image.open(io.BytesIO(cleaned)) as public:
        assert set(public.getexif()) == {274}
        assert public.getexif()[274] == 6
        assert ImageOps.exif_transpose(original).tobytes() == ImageOps.exif_transpose(public).tobytes()
        assert ImageOps.exif_transpose(public).size == (30, 20)
    assert b"Private camera" not in cleaned
    assert b"2026:11:10" not in cleaned


def _audit():
    records = []
    categories = ["ordinary", "ordinary", "low-light", "head-occluded", "body-occluded",
                  "small-target", "clutter", "negative"]
    for group in range(10):
        for shot, category in enumerate(categories, 1):
            image_id = f"{group * 8 + shot:064x}"
            records.append({"id": image_id, "image_sha256": image_id,
                            "sourceImageSha256": f"{1000 + group * 8 + shot:064x}",
                            "captureGroup": f"g{group}", "shotNumber": shot,
                            "primaryCategory": category})
    return {"records": records, "split_paths": {"diagnostic": "images/diagnostic"},
            "review_counts": {"pending": 80}, "dataset_fingerprint": "fake"}


def _validation(monkeypatch, audit):
    def validate(path, **kwargs):
        if Path(path).name == "diagnostic.yaml":
            if kwargs.get("require_review", True) and audit["review_counts"].get("pending"):
                raise DatasetError("Independent review is incomplete")
            return copy.deepcopy(audit)
        return {"dataset_fingerprint": compare.BASELINE_DATA_FINGERPRINT,
                "records": [{"id": "original", "image_sha256": "original", "captureGroup": "train"}]}
    monkeypatch.setattr(data_tools, "validate_dataset", validate)


def test_pending_review_requires_explicit_provisional_option(monkeypatch):
    audit = _audit()
    _validation(monkeypatch, audit)
    with pytest.raises(DatasetError, match="review"):
        data_tools.audit_diagnostic(Path("diagnostic.yaml"))
    result = data_tools.audit_diagnostic(Path("diagnostic.yaml"), allow_pending=True)
    assert result["review_counts"] == {"pending": 80}
    assert result["baseline_isolation_verified"] is True


def test_mixed_diagnostics_require_the_seven_library_edits():
    audit = _audit()
    audit["source_kind"] = "mixed"
    group = audit["records"][:8]
    for record in group:
        record["captureGroup"] = data_tools.LIBRARY_GROUP
    for record in group[:7]:
        record["colourEdit"] = "yellow-to-blue"
    assert data_tools.diagnostic_release_version(audit) == "v2"
    group[7]["colourEdit"] = "yellow-to-blue"
    with pytest.raises(DatasetError, match="Library 1"):
        data_tools.diagnostic_release_version(audit)


@pytest.mark.parametrize("kind", ["missing", "duplicate-shot", "category", "wrong-role", "rejected",
                                  "source-overlap", "group-overlap"])
def test_diagnostic_audit_rejects_invalid_collections(monkeypatch, kind):
    audit = _audit()
    if kind == "missing":
        audit["records"].pop()
    elif kind == "duplicate-shot":
        audit["records"][0]["shotNumber"] = 2
    elif kind == "category":
        audit["records"][0]["primaryCategory"] = "low-light"
    elif kind == "wrong-role":
        audit["split_paths"]["train"] = "images/train"
    elif kind == "rejected":
        audit["review_counts"] = {"rejected": 1, "pending": 79}
    elif kind == "source-overlap":
        audit["records"][0]["sourceImageSha256"] = "original"
    else:
        for r in audit["records"][:8]:
            r["captureGroup"] = "train"
    _validation(monkeypatch, audit)
    with pytest.raises(DatasetError):
        data_tools.audit_diagnostic(Path("diagnostic.yaml"), allow_pending=True)


def test_errors_use_one_to_one_matching_and_keep_negative_false_boxes():
    record = {"id": "one", "captureGroup": "g1", "shotNumber": 1, "primaryCategory": "multiple-ducks",
              "boxes": [[0, 0, 10, 10], [20, 20, 30, 30], [40, 40, 50, 50]]}
    negative = {**record, "id": "two", "boxes": [], "primaryCategory": "negative"}
    detections = [{"box": [0, 0, 10, 10], "confidence": .9},
                  {"box": [0, 0, 10, 10], "confidence": .8},
                  {"box": [24, 24, 34, 34], "confidence": .7},
                  {"box": [40, 40, 50, 50], "confidence": .24}]
    rows = diagnostic.localise_errors([record, negative],
        [{"image_id": "one", "detections": detections},
         {"image_id": "two", "detections": detections[:1]}], .25)
    assert rows[0]["missed_objects"] == 2
    assert rows[0]["poor_placement_objects"] == 1
    assert rows[0]["no_overlap_objects"] == 1
    assert rows[0]["false_boxes"] == 2
    assert rows[1]["missed_objects"] == 0
    assert rows[1]["false_boxes"] == 1


def test_clipped_zero_area_predictions_are_recorded_and_other_bad_boxes_rejected():
    class Tensor:
        def __init__(self, data):
            self.data = data

        def cpu(self):
            return self

        def tolist(self):
            return self.data

    result = SimpleNamespace(orig_shape=(100, 80), boxes=SimpleNamespace(
        xyxy=Tensor([[80, 10, 80, 20], [10, 10, 20, 20]]),
        conf=Tensor([.02, .9]), cls=Tensor([0, 0])))
    model = SimpleNamespace(predict=lambda **kwargs: [result])
    audit = {"dataset_root": ".", "records": [{"imagePath": "x.jpg", "id": "x", "height": 100, "width": 80}]}
    with pytest.raises(RuntimeError, match="zero-area"):
        compare._predictions(model, audit, diagnostic.SETTINGS, "cpu")
    rows = compare._predictions(model, audit, diagnostic.SETTINGS, "cpu", skip_degenerate=True)
    assert len(rows[0]["detections"]) == 1
    assert rows[0]["discarded_zero_area_boxes"] == 1
    result.boxes.xyxy.data[0] = [-1, 10, 4, 20]
    with pytest.raises(RuntimeError, match="invalid duck box"):
        compare._predictions(model, audit, diagnostic.SETTINGS, "cpu", skip_degenerate=True)


def test_report_rejects_changed_data_settings_predictions_and_duplicate_roles(tmp_path):
    paths = []
    for role in ("B0", "B1"):
        directory = tmp_path / role
        directory.mkdir()
        prediction = directory / "predictions.json"
        prediction.write_text("{}")
        record = {"format": "hide-the-duck-diagnostic-evaluation", "status": "complete",
                  "role": role, "test_split_used": False,
                  "prediction_sha256": diagnostic.baseline._hash_file(prediction),
                  "dataset_fingerprint": "v1", "review_fingerprint": "r1", "settings": diagnostic.SETTINGS}
        path = directory / "diagnostic.json"
        path.write_text(json.dumps(record))
        paths.append(path)
    assert len(load_results(paths)) == 2
    with pytest.raises(ValueError, match="one result"):
        load_results([paths[0], paths[0]])
    changed = json.loads(paths[1].read_text())
    changed["dataset_fingerprint"] = "v2"
    paths[1].write_text(json.dumps(changed))
    with pytest.raises(ValueError, match="identical"):
        load_results(paths)
    (paths[0].parent / "predictions.json").write_text('{"changed":true}')
    with pytest.raises(ValueError, match="predictions"):
        load_results([paths[0]])


def test_b1_refuses_wrong_counts_and_diagnostic_leakage(monkeypatch):
    audit = {"records": [{"id": "same", "image_sha256": "same", "captureGroup": "same"}],
             "split_paths": {"train": "train", "val": "val"},
             "counts": {"train": {"images": 165}, "val": {"images": 50}}}
    monkeypatch.setattr(diagnostic, "validate_dataset", lambda *a, **k: audit)
    with pytest.raises(DatasetError, match="125"):
        diagnostic.check_b1_data(Path("b1.yaml"), audit)
    audit["counts"]["train"]["images"] = 125
    with pytest.raises(DatasetError, match="overlaps"):
        diagnostic.check_b1_data(Path("b1.yaml"), audit)


def test_b1_split_counts_only_new_capture_groups(monkeypatch):
    def group(split, name, size):
        return [{"id": f"{name}-{i}", "image_sha256": f"{name}-{i}", "label_sha256": "label",
                 "captureGroup": name, "split": split} for i in range(size)]

    pilot = (group("train", "train-a", 25) + group("train", "train-b", 15)
             + group("train", "train-c", 5) + group("val", "val-a", 10))
    added = [record for split, count in (("train", 10), ("val", 5))
             for n in range(count) for record in group(split, f"{split}-{n}", 8)]
    audit = {"records": pilot + added, "counts": {"train": {"images": 125}, "val": {"images": 50}},
             "split_paths": {"train": "train", "val": "val"}}
    path = Path("b1.yaml")
    monkeypatch.setattr(diagnostic, "validate_dataset",
                        lambda data: audit if data == path else {"records": pilot})
    assert diagnostic.check_b1_data(path, {"records": []}) is audit

    for group_name, wrong_group, message in (
        ("train-0", "train-1", "10 new train groups"),
        ("val-0", "val-1", "5 new val groups"),
        ("train-0", "train-a", "separate from the pilot"),
    ):
        member = next(record for record in added if record["captureGroup"] == group_name)
        member["captureGroup"] = wrong_group
        with pytest.raises(DatasetError, match=message):
            diagnostic.check_b1_data(path, {"records": []})
        member["captureGroup"] = group_name


def test_released_b1_checks_dataset_reviews_and_diagnostic_identity(monkeypatch):
    reference = compare._read(diagnostic.B1_RELEASE)
    data = Path("b1.yaml")
    probe = {"dataset_fingerprint": reference["diagnostic_fingerprint"], "records": []}
    records = []
    for split, groups in reference["new_groups"].items():
        for name, size in groups.items():
            for i in range(size):
                image_id = f"{name}-{i}"
                records.append({"id": image_id, "image_sha256": image_id,
                                "captureGroup": name, "split": split})
    audit = {"dataset_fingerprint": reference["dataset_fingerprint"],
             "review_fingerprint": reference["review_fingerprint"],
             "records": records, "split_paths": {"train": "train", "val": "val"},
             "counts": {s: {"images": n} for s, n in reference["counts"].items()}}
    monkeypatch.setattr(diagnostic, "validate_dataset",
                        lambda path: audit if path == data else {"records": []})
    assert diagnostic.check_b1_data(data, probe, released=True) is audit
    with pytest.raises(DatasetError, match="diagnostic v2"):
        diagnostic.check_b1_data(data, dict(probe, dataset_fingerprint="other"), released=True)
    for field in ("review_fingerprint", "dataset_fingerprint"):
        with monkeypatch.context() as patch:
            patch.setitem(audit, field, "other")
            with pytest.raises(DatasetError, match="differ"):
                diagnostic.check_b1_data(data, probe, released=True)


def test_retry_saved_pair_only_publishes(tmp_path, monkeypatch):
    summary = {"format": "hide-the-duck-diagnostic-report", "models": {"B0": {}, "B1": {}}}
    diagnostic.baseline._write_json(tmp_path / "summary.json", summary)
    (tmp_path / "report.md").write_text("Local paired results")
    published = []
    monkeypatch.setattr(sys, "argv", ["diagnostic", "report", "--publish", "--output", str(tmp_path)])
    monkeypatch.setattr(diagnostic_report, "publish_report", lambda path: published.append(path))
    diagnostic.main()
    assert published == [tmp_path]
    del summary["models"]["B1"]
    diagnostic.baseline._write_json(tmp_path / "summary.json", summary)
    with pytest.raises(SystemExit, match="2"):
        diagnostic.main()
    assert published == [tmp_path]


def test_remote_report_is_aggregate_only_and_reuses_the_existing_report(tmp_path, monkeypatch):
    monkeypatch.setattr(diagnostic.baseline, "ROOT", tmp_path)
    monkeypatch.setattr(diagnostic_report, "load_environment", lambda: None)
    monkeypatch.setenv("WANDB_ENTITY", "test-entity")
    monkeypatch.setenv("WANDB_PROJECT", "test-project")
    fixed = {"overall": {"images": 80, "fn": 31}, "by_category": {}, "by_scene": {},
             "by_tag": {}, "per_image": [{"image_id": "PRIVATE-IMAGE-ID"}]}
    summary = {"dataset_fingerprint": "v1", "review_counts": {"pending": 80},
               "settings": diagnostic.SETTINGS, "counts": {"images": 80},
               "provisional": True, "test_split_used": False,
               "models": {"B0": {"checkpoint_sha256": "b0", "ap": {"map50": .8},
                                  "fixed": fixed, "errors": [], "training": None}}}
    diagnostic.baseline._write_json(tmp_path / "summary.json", summary)
    (tmp_path / "report.md").write_text("Aggregate results only")
    calls = {"files": [], "saves": 0, "inits": 0, "existing": []}

    class Artifact:
        def __init__(self, *args, **kwargs):
            pass

        def add_file(self, path, name):
            calls["files"].append(name)
            assert "PRIVATE-IMAGE-ID" not in Path(path).read_text()

    class Report:
        url = "https://wandb.ai/test-entity/test-project/reports/test--abc"

        def __init__(self, **kwargs):
            self.blocks = kwargs.get("blocks")

        @classmethod
        def from_url(cls, url):
            calls["existing"].append(url)
            return cls()

        def save(self):
            calls["saves"] += 1

    run = SimpleNamespace(entity="test-entity", id="test-run", url="https://wandb.ai/run",
                          summary={}, log=lambda *a, **k: None,
                          log_artifact=lambda *a, **k: SimpleNamespace(wait=lambda **k: None),
                          finish=lambda **k: None)

    def init(**kwargs):
        calls["inits"] += 1
        if calls["inits"] == 2:
            calls["retry_id"] = kwargs["id"]
            raise ConnectionError("Connection unavailable")
        if calls["inits"] == 3:
            assert kwargs["resume"] == "allow" and kwargs["id"] == calls["retry_id"]
        return run

    sdk = SimpleNamespace(init=init, Settings=lambda **k: k, Table=lambda **k: k, Artifact=Artifact)
    reports = SimpleNamespace(Report=Report, Runset=lambda **k: k, MarkdownBlock=lambda **k: k,
                              LinePlot=lambda **k: k,
                              PanelGrid=lambda **k: k)
    first = diagnostic_report.publish_report(tmp_path, sdk=sdk, reports_sdk=reports)
    assert first["status"] == "published"
    assert calls["files"] == ["aggregate-summary.json", "report.md"]
    assert diagnostic_report.publish_report(tmp_path, sdk=sdk, reports_sdk=reports) == first
    assert calls["inits"] == 1
    summary["models"]["B1"] = copy.deepcopy(summary["models"]["B0"])
    summary["models"]["B1"]["training"] = {"image_counts": {"train": 125, "val": 50},
                                           "edited_training_photographs": 14,
                                           "history": [{"epoch": 1, "metrics/mAP50(B)": .42}]}
    diagnostic.baseline._write_json(tmp_path / "summary.json", summary)
    with pytest.raises(diagnostic_report.WandbStartError, match="test-entity/test-project"):
        diagnostic_report.publish_report(tmp_path, sdk=sdk, reports_sdk=reports)
    pending = json.loads((tmp_path / "publication.json").read_text())
    assert pending["status"] == "init_failed" and pending["previous_report_url"] == Report.url
    diagnostic_report.publish_report(tmp_path, sdk=sdk, reports_sdk=reports)
    assert calls["saves"] == 2
    assert calls["existing"] == [Report.url]
    uploaded = json.loads((tmp_path / "aggregate-summary.json").read_text())
    assert uploaded["models"]["B1"]["training"]["history"][0]["metrics/mAP50(B)"] == .42
    assert uploaded["models"]["B1"]["training"]["edited_training_photographs"] == 14
