"""Check that published training evidence excludes private run data and rejects bad inputs."""

import importlib.util
import json
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[1] / "app" / "export_training.py"
SPEC = importlib.util.spec_from_file_location("training_export", SOURCE)
exporter = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(exporter)


@pytest.fixture
def run(tmp_path):
    root = tmp_path / "run"
    (root / "train").mkdir(parents=True)
    (root / "validation").mkdir()
    records = {
        "run.json": {
            "status": "complete", "stage": "baseline-real-only", "test_split_used": False,
            "class_names": {"0": "duck"}, "run_dir": "/Users/private/run",
            "tracking": {"url": "https://wandb.ai/team/ducks/runs/abc", "api_key": "secret"},
            "dataset_fingerprint": "a" * 64,
        },
        "validation.json": {
            "split": "val", "checkpoint": "/Users/private/best.pt",
            "checkpoint_sha256": "b" * 64,
            "metrics": {"precision": 0.8, "recall": 0.7, "map50": 0.75, "map50_95": 0.5},
        },
        "dataset-audit.json": {
            "source_kind": "real", "data_yaml": "/Users/private/data.yaml",
            "counts": {
                "train": {"images": 45, "objects": 40, "groups": 3, "negatives": 5},
                "val": {"images": 10, "objects": 7, "groups": 1, "negatives": 3},
                "test": {"images": 35},
            },
        },
    }
    for filename, value in records.items():
        (root / filename).write_text(json.dumps(value), encoding="utf-8")
    (root / "train/results.csv").write_text(" epoch,loss\n1,0.9\n2,0.7\n", encoding="utf-8")
    (root / "train/results.png").write_bytes(b"plot fixture")
    (root / "validation/val_batch0_pred.jpg").write_bytes(b"private photograph")
    (root / "train/best.pt").write_bytes(b"private model")
    return root


def test_export_keeps_only_public_validation_evidence(run, tmp_path):
    output = tmp_path / "public"
    path = exporter.export_training(
        run, output, report_embed_url="https://wandb.ai/team/ducks/reports/Baseline--abc?view=embed",
    )
    text = path.read_text()
    value = json.loads(text)
    assert value["epochs_completed"] == 2
    assert value["metrics"]["map50_95"] == 0.5
    assert "test" not in value["counts"]
    assert all(token not in text for token in ("private", "secret", "api_key", "/Users/"))
    assert {file.name for file in output.iterdir()} == {"summary.json", "results.png"}
    assert value["report_embed_url"].endswith("?view=embed")


def test_export_keeps_configured_coreweave_report_by_default(run, tmp_path):
    path = exporter.export_training(run, tmp_path / "public")
    value = json.loads(path.read_text())
    assert value["report_embed_url"] == exporter.DEFAULT_REPORT_EMBED_URL
    assert exporter.wandb_url(value["report_embed_url"], report=True) == value["report_embed_url"]


@pytest.mark.parametrize("url", [
    "javascript:alert(1)", "http://wandb.ai/a/reports/b", "https://wandb.ai.evil/a/reports/b",
    "https://user:secret@wandb.ai/a/reports/b", "https://wandb.ai/a/runs/b",
    "http://forge.coreweave.com/wandb/monkeyyey-singapore-institute-of-technology/hide-the-duck/reports/pilot",
    "https://forge.coreweave.com.evil/wandb/monkeyyey-singapore-institute-of-technology/hide-the-duck/reports/pilot",
    "https://user:secret@forge.coreweave.com/wandb/monkeyyey-singapore-institute-of-technology/hide-the-duck/reports/pilot",
    "https://forge.coreweave.com/wandb/another-entity/hide-the-duck/reports/pilot",
    "https://forge.coreweave.com/wandb/monkeyyey-singapore-institute-of-technology/another-project/reports/pilot",
    "https://forge.coreweave.com/wandb/monkeyyey-singapore-institute-of-technology/hide-the-duck/runs/pilot",
    "https://forge.coreweave.com/login",
])
def test_bad_embed_preserves_existing_public_summary(run, tmp_path, url):
    output = tmp_path / "public"
    output.mkdir()
    previous = output / "summary.json"
    previous.write_text("keep previous export")
    with pytest.raises(ValueError):
        exporter.export_training(run, output, report_embed_url=url)
    assert previous.read_text() == "keep previous export"


@pytest.mark.parametrize("changes", [{"split": "test"}, {"metrics": {"precision": float("nan")}}])
def test_test_results_and_invalid_metrics_are_rejected(run, tmp_path, changes):
    path = run / "validation.json"
    value = json.loads(path.read_text())
    value.update(changes)
    path.write_text(json.dumps(value))
    with pytest.raises(ValueError):
        exporter.export_training(run, tmp_path / "public")
    assert not (tmp_path / "public").exists()


def test_coreweave_report_is_not_accepted_as_a_run_link():
    with pytest.raises(ValueError):
        exporter.wandb_url(exporter.DEFAULT_REPORT_EMBED_URL)
