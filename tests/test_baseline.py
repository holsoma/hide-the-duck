from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import ClassVar

import pytest
import yaml

from hide_duck.detection import baseline


def hardware(cuda=False, mps=False):
    return SimpleNamespace(
        __version__="test-torch",
        cuda=SimpleNamespace(
            is_available=lambda: cuda,
            device_count=lambda: 1 if cuda else 0,
            get_device_name=lambda index: "test GPU",
        ),
        backends=SimpleNamespace(mps=SimpleNamespace(is_available=lambda: mps)),
    )


@pytest.mark.parametrize(
    ("cuda", "mps", "expected"), [(True, True, "0"), (False, True, "mps"), (False, False, "cpu")]
)
def test_auto_device_prefers_cuda_then_apple_mps_then_cpu(cuda, mps, expected):
    assert baseline.select_device("auto", hardware(cuda=cuda, mps=mps)) == expected


def test_explicit_unavailable_device_refuses_instead_of_silent_fallback():
    with pytest.raises(ValueError, match="MPS is unavailable"):
        baseline.select_device("mps", hardware())
    with pytest.raises(ValueError, match="unavailable"):
        baseline.select_device("1", hardware(cuda=True))
    assert baseline.select_device("cpu", hardware(cuda=True)) == "cpu"


def audited_dataset(tmp_path):
    root = tmp_path / "reviewed-images"
    root.mkdir()
    data_yaml = root / "data.yaml"
    data_yaml.write_text(
        "path: .\ntrain: images/train\nval: images/val\ntest: images/test\n"
        "names: {0: duck}\n",
        encoding="utf-8",
    )
    return {
        "data_yaml": str(data_yaml), "dataset_root": str(root),
        "split_paths": {split: str(root / f"images/{split}") for split in ("train", "val", "test")},
        "dataset_fingerprint": "dataset-sha256", "dataset_manifest_sha256": "manifest-sha256",
        "review_fingerprint": "approval-sha256", "review_manifest_sha256": "review-file-sha256",
        "counts": {split: {"images": 2, "objects": 2, "negatives": 0, "groups": 2}
                   for split in ("train", "val", "test")},
        "warnings": [],
    }


@pytest.fixture
def fake_environment(monkeypatch):
    monkeypatch.setattr(baseline, "_capture_environment", lambda *args: {
        "versions": {"torch": "test-version"}, "git": {"commit": "test-commit"},
        "hardware": {"selected_device": args[2]},
    })


class FakeYOLO:
    calls: ClassVar[list] = []

    def __init__(self, checkpoint):
        self.ckpt_path = checkpoint
        self.names = {0: "duck"}
        self.task = "detect"
        path = Path(checkpoint)
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            path.write_bytes(b"software test starting checkpoint")

    def train(self, **arguments):
        self.calls.append(("train", arguments))
        run = Path(arguments["project"]) / arguments["name"]
        weights = run / "weights"
        weights.mkdir(parents=True)
        (weights / "best.pt").write_bytes(b"software test best checkpoint")
        (weights / "last.pt").write_bytes(b"software test last checkpoint")
        (run / "results.csv").write_text("epoch,metrics/mAP50(B)\n1,0.5\n", "utf-8")

    def val(self, **arguments):
        self.calls.append(("val", arguments))
        return SimpleNamespace(box=SimpleNamespace(mp=0.5, mr=0.25, map50=0.4, map=0.2))


@pytest.mark.parametrize("tracking", ["disabled", "online", "offline"])
def test_train_audits_before_model_loading_and_refuses_pending_reviews(
    tmp_path, fake_environment, tracking, monkeypatch
):
    model_calls = []
    monkeypatch.setattr(baseline, "_start_tracking", lambda *args: pytest.fail("Tracking before audit"))

    def refuse(data, **arguments):
        assert arguments == {"reviews": None, "require_review": True, "require_real": True}
        raise ValueError("Independent review is pending")

    with pytest.raises(ValueError, match="review is pending"):
        baseline.train_baseline(
            tmp_path / "data.yaml", output=tmp_path / "runs",
            dataset_validator=refuse, model_factory=lambda value: model_calls.append(value),
            torch_module=hardware(),
            tracking=tracking,
        )
    assert model_calls == []
    assert not (tmp_path / "runs").exists()


def test_train_records_portable_arguments_hashes_and_excludes_test_split(tmp_path, fake_environment):
    FakeYOLO.calls = []
    audit = audited_dataset(tmp_path)
    report = baseline.train_baseline(
        Path(audit["data_yaml"]), output=tmp_path / "runs", epochs=2, batch=4, imgsz=320,
        model_factory=FakeYOLO, dataset_validator=lambda *args, **kwargs: audit,
        torch_module=hardware(mps=True),
    )
    train, validation = FakeYOLO.calls
    assert train[0] == "train" and validation[0] == "val"
    args = train[1]
    assert args["device"] == "mps" and args["workers"] == 0 and args["batch"] == 4
    assert args["epochs"] == 2 and args["imgsz"] == 320
    assert args["optimizer"] == "AdamW" and args["lr0"] == 0.001
    assert args["amp"] is False and args["deterministic"] is True and args["resume"] is False
    assert args["mosaic"] == 0 and args["mixup"] == 0
    run_data = yaml.safe_load(Path(args["data"]).read_text("utf-8"))
    assert "test" not in run_data and "download" not in run_data
    assert run_data["names"] == {0: "duck"}
    assert all(Path(run_data[split]).is_absolute() for split in ("train", "val"))
    assert validation[1]["split"] == "val" and validation[1]["conf"] == 0.001
    assert validation[1]["save_json"] is False and validation[1]["plots"] is True
    assert report["validation"]["metric_backend"] == "ultralytics-native"
    assert report["validation"]["coco_json_evaluation"] is False
    assert report["status"] == "complete" and report["test_split_used"] is False
    assert report["dataset_fingerprint"] == "dataset-sha256"
    assert len(report["starting_checkpoint_sha256"]) == 64
    assert len(report["best_checkpoint_sha256"]) == 64
    assert report["validation"]["metrics"]["recall"] == 0.25
    assert "not measured at the deployed confidence threshold" in (
        report["validation"]["metric_interpretation"]
    )
    assert json.loads((Path(report["run_dir"]) / "run.json").read_text()) == report
    assert (Path(report["run_dir"]) / "effective-config.yaml").is_file()
    assert (Path(report["run_dir"]) / "dataset-audit.json").is_file()
    second = baseline.train_baseline(
        Path(audit["data_yaml"]), output=tmp_path / "runs", epochs=1,
        model_factory=FakeYOLO, dataset_validator=lambda *args, **kwargs: audit,
        torch_module=hardware(),
    )
    assert report["run_dir"] != second["run_dir"]
    assert Path(report["best_checkpoint"]).read_bytes() == b"software test best checkpoint"


def test_failed_training_preserves_failure_evidence(tmp_path, fake_environment):
    audit = audited_dataset(tmp_path)

    class FailedTrainer(FakeYOLO):
        def train(self, **arguments):
            raise RuntimeError("technical training failure")

    with pytest.raises(RuntimeError, match="technical training failure"):
        baseline.train_baseline(
            Path(audit["data_yaml"]), output=tmp_path / "runs", model_factory=FailedTrainer,
            dataset_validator=lambda *args, **kwargs: audit, torch_module=hardware(),
        )
    reports = list((tmp_path / "runs").glob("*/run.json"))
    assert len(reports) == 1
    report = json.loads(reports[0].read_text("utf-8"))
    assert report["status"] == "failed" and "technical training failure" in report["error"]
    assert "best_checkpoint" not in report


def test_no_empty_or_negative_only_validation_split_reaches_training(tmp_path, fake_environment):
    audit = audited_dataset(tmp_path)
    audit["counts"]["val"]["objects"] = 0
    with pytest.raises(ValueError, match="at least one labelled duck"):
        baseline.train_baseline(
            Path(audit["data_yaml"]), output=tmp_path / "runs",
            dataset_validator=lambda *args, **kwargs: audit, torch_module=hardware(),
        )
    assert not (tmp_path / "runs").exists()


def test_validation_uses_only_val_and_refuses_generic_coco_head(tmp_path, fake_environment):
    FakeYOLO.calls = []
    audit = audited_dataset(tmp_path)
    checkpoint = tmp_path / "trained.pt"
    checkpoint.write_bytes(b"software test checkpoint")
    report = baseline.validate_baseline(
        Path(audit["data_yaml"]), checkpoint=checkpoint, output=tmp_path / "validation",
        model_factory=FakeYOLO, dataset_validator=lambda *args, **kwargs: audit,
        torch_module=hardware(),
    )
    assert len(FakeYOLO.calls) == 1 and FakeYOLO.calls[0][0] == "val"
    assert FakeYOLO.calls[0][1]["split"] == "val"
    assert FakeYOLO.calls[0][1]["save_json"] is False
    assert report["validation"]["validation_arguments"]["save_json"] is False
    assert report["status"] == "complete"

    class GenericHead(FakeYOLO):
        def __init__(self, checkpoint):
            super().__init__(checkpoint)
            self.names = {0: "person", 1: "bicycle"}

    with pytest.raises(ValueError, match="one class"):
        baseline.validate_baseline(
            Path(audit["data_yaml"]), checkpoint=checkpoint, output=tmp_path / "validation",
            model_factory=GenericHead, dataset_validator=lambda *args, **kwargs: audit,
            torch_module=hardware(),
        )


def test_missing_custom_checkpoint_never_turns_into_download(tmp_path, fake_environment):
    audit = audited_dataset(tmp_path)
    with pytest.raises(FileNotFoundError, match="does not exist"):
        baseline.train_baseline(
            Path(audit["data_yaml"]), output=tmp_path / "runs", checkpoint="missing-duck.pt",
            dataset_validator=lambda *args, **kwargs: audit, torch_module=hardware(),
        )
    assert not (tmp_path / "runs").exists()


def test_validation_refuses_missing_weights_and_non_detection_models(tmp_path, fake_environment):
    audit = audited_dataset(tmp_path)
    with pytest.raises(FileNotFoundError, match="existing local"):
        baseline.validate_baseline(
            Path(audit["data_yaml"]), checkpoint=tmp_path / "yolo11n.pt",
            output=tmp_path / "validation", model_factory=FakeYOLO,
            dataset_validator=lambda *args, **kwargs: audit, torch_module=hardware(),
        )
    assert not (tmp_path / "validation").exists()
    checkpoint = tmp_path / "segmentation.pt"
    checkpoint.write_bytes(b"software test segmentation checkpoint")

    class SegmentationModel(FakeYOLO):
        def __init__(self, checkpoint):
            super().__init__(checkpoint)
            self.task = "segment"

    with pytest.raises(ValueError, match="object detection"):
        baseline.validate_baseline(
            Path(audit["data_yaml"]), checkpoint=checkpoint, output=tmp_path / "validation",
            model_factory=SegmentationModel, dataset_validator=lambda *args, **kwargs: audit,
            torch_module=hardware(),
        )


def test_starting_non_detection_checkpoint_is_rejected_before_training(tmp_path, fake_environment):
    audit = audited_dataset(tmp_path)
    checkpoint = tmp_path / "segmentation.pt"
    checkpoint.write_bytes(b"software test segmentation checkpoint")
    FakeYOLO.calls = []

    class SegmentationModel(FakeYOLO):
        def __init__(self, checkpoint):
            super().__init__(checkpoint)
            self.task = "segment"

    with pytest.raises(ValueError, match="object detection"):
        baseline.train_baseline(
            Path(audit["data_yaml"]), checkpoint=checkpoint, output=tmp_path / "runs",
            model_factory=SegmentationModel, dataset_validator=lambda *args, **kwargs: audit,
            torch_module=hardware(),
        )
    assert not FakeYOLO.calls


def test_config_refuses_synthetic_ratio_and_invalid_tracking_mode(tmp_path):
    config = yaml.safe_load(baseline.DEFAULT_CONFIG.read_text("utf-8"))
    config["data"]["synthetic_sampling_ratio"] = 0.5
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(config), "utf-8")
    with pytest.raises(ValueError, match="real data only"):
        baseline._load_config(path)
    config["data"]["synthetic_sampling_ratio"] = 0
    for mode in ("online", "offline", "disabled"):
        config["tracking"]["mode"] = mode
        path.write_text(yaml.safe_dump(config), "utf-8")
        assert baseline._load_config(path)["tracking"]["mode"] == mode
    config["tracking"]["mode"] = "invalid"
    path.write_text(yaml.safe_dump(config), "utf-8")
    with pytest.raises(ValueError, match="tracking.mode"):
        baseline._load_config(path)
