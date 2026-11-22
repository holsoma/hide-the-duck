"""Exercise local presenter scoring without requiring unpublished B1 weights."""
import hashlib
import importlib.util
import json
import time
from pathlib import Path

import pytest

from hide_duck.data import dataset
from hide_duck.detection import compare, predict

path = Path(__file__).resolve().parents[1] / "app/demo_scoring.py"
spec = importlib.util.spec_from_file_location("demo_scoring", path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


@pytest.fixture
def run(tmp_path, monkeypatch):
    weight = tmp_path / "model.pt"
    weight.write_bytes(b"test model")
    digest = hashlib.sha256(weight.read_bytes()).hexdigest()
    for role, split in [("diagnostic", "diagnostic"), ("validation", "val")]:
        (tmp_path / f"{role}.yaml").write_text(f"{split}: images/{split}\n")
    cfg = {"run_id": "workflow-test", "confidence": 0.25, "target_category": "head-occluded",
           "approved_batch_sha256": "b" * 64,
           "B1": {"checkpoint": "model.pt", "sha256": digest},
           "candidate": {"checkpoint": "model.pt", "sha256": digest}}
    for role in module.STAGES:
        cfg[role] = {"data": f"{role}.yaml", "fingerprint": "a" * 64}
    config = tmp_path / "run.json"
    config.write_text(json.dumps(cfg))
    def audit(path, *, required_splits, require_review, require_real):
        split = required_splits[0]
        assert require_real and require_review == (split == "val")
        records = []
        for i in range(50 if split == "val" else 80):
            category = ["ordinary", "head-occluded", "negative"][i % 3]
            records.append({"id": str(i), "split": split, "condition": "unassigned",
                            "captureGroup": str(i // 5), "primaryCategory": category,
                            "boxes": [] if category == "negative" else [[1, 2, 5, 6]]})
        return {"dataset_root": str(tmp_path), "dataset_fingerprint": "a" * 64, "records": records}
    monkeypatch.setattr(dataset, "validate_dataset", audit)
    monkeypatch.setattr(predict, "_load_model", lambda p: type("Duck", (), {"task":"detect", "names":{0:"duck"}})())
    monkeypatch.setattr(predict, "select_device", lambda device: "cpu")
    def predictions(model, subset, *args, **kwargs):
        r = subset["records"][0]
        boxes = [] if r["primaryCategory"] == "head-occluded" else [{"box":[1,2,5,6], "confidence":.9}]
        return [{"image_id":r["id"], "detections":boxes}]
    monkeypatch.setattr(compare, "_predictions", predictions)
    return module.DemoRuns(config)


def finished(run):
    for _ in range(500):
        job = run.status()["job"]
        if job["state"] != "running":
            return job
        time.sleep(.01)
    pytest.fail("Scoring job did not finish")


def test_diagnostic_and_validation_use_registered_inputs(run):
    for stage, count in [("diagnostic", 80), ("validation", 100)]:
        job = run.start(stage)
        result = finished(run)
        assert result["id"] == job["id"] and result["state"] == "complete"
        assert result["completed"] == result["total"] == count
        assert set(result["results"]) == set(module.STAGES[stage])
        assert result["results"]["B1"]["target_misses"] > 0
        assert result["results"]["B1"]["false_boxes_on_negatives"] > 0
        assert result["results"]["B1"]["ordinary_detected"] == result["results"]["B1"]["ordinary_objects"]


def test_refuse_missing_models_and_recheck_registered_identity(run):
    run.config["candidate"]["checkpoint"] = "missing.pt"
    assert run.status()["available"] == {"diagnostic":True, "validation":False}
    with pytest.raises(ValueError):
        run.start("validation")
    run.config["B1"]["sha256"] = "f" * 64
    run.start("diagnostic")
    assert finished(run)["state"] == "failed"


def test_sealed_role_cannot_be_scored(run):
    (run.root / "diagnostic.yaml").write_text("test: images/test\n")
    run.start("diagnostic")
    assert finished(run)["state"] == "failed"
