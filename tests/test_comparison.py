"""Exercise three-model provenance, common metrics and publication without cloud writes."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from test_baseline import hardware
from test_synthetic_finetune import _prepare, _records

from hide_duck.data.dataset import DatasetError, validate_dataset
from hide_duck.detection import baseline, compare, finetune
from hide_duck.tracking import comparison_report as reporting


def test_primary_categories_partition_photos_while_tags_overlap():
    records = [
        {"id": "a", "captureGroup": "one", "condition": "unobscured",
         "primaryCategory": "low-light", "tags": ["small-target", "clutter"],
         "boxes": [[0, 0, 10, 10]]},
        {"id": "b", "captureGroup": "one", "condition": "unobscured",
         "primaryCategory": "small-target", "tags": ["clutter"], "boxes": [[0, 0, 10, 10]]},
        {"id": "c", "captureGroup": "two", "condition": "no-duck",
         "primaryCategory": "negative", "tags": ["distractors"], "boxes": []},
        {"id": "d", "captureGroup": "older", "condition": "unobscured",
         "boxes": [[0, 0, 10, 10]]},
    ]
    predictions = [{"image_id": record["id"], "detections": []} for record in records]
    result = compare.fixed_metrics(records, predictions, 0.25)
    assert sum(row["images"] for row in result["by_category"].values()) == 4
    assert result["by_category"]["low-light"]["fn"] == 1
    assert result["by_category"]["small-target"]["images"] == 1
    assert result["by_category"]["unassigned"]["images"] == 1
    assert result["by_category"]["negative"]["negative_image_false_positive_rate"] == 0
    assert result["by_tag"]["clutter"]["images"] == 2
    assert result["by_tag"]["small-target"]["images"] == 1
    assert result["by_category"]["head-occluded"]["recall"] is None


def make_inputs(root: Path, monkeypatch) -> dict:
    """Prepared tiny-colour fixtures with reviewed labels, never real test photographs."""
    checkpoint = root / "baseline-20261006.pt"
    checkpoint.write_bytes(b"baseline fixture")
    monkeypatch.setattr(finetune, "BASELINE_SHA256", baseline._hash_file(checkpoint))
    train = _records(list(range(100)))
    val = _records(list(range(100, 150)), split="val")
    for record in val:
        record["captureGroup"] = "validation-" + record["captureGroup"]
    small = _prepare(root / "sf55-data", train[:55], kind="synthetic", split="train")
    large = _prepare(root / "sf100-data", train, kind="synthetic", split="train")
    validation = _prepare(root / "synthetic-val", val, kind="synthetic", split="val")
    original = _prepare(
        root / "baseline-data",
        _records(list(range(175, 220))) + _records(list(range(220, 230)), split="val"),
        kind="real",
        split="train",
    )
    base_audit = validate_dataset(original)
    monkeypatch.setattr(compare, "BASELINE_DATA_FINGERPRINT", base_audit["dataset_fingerprint"])
    test = _records([240, 241, 242, 243], split="test")
    test[0]["condition"] = "partial-occlusion"
    test[1]["condition"] = "heavy-occlusion"
    test[2].update(boxes=[], annotationStatus="negative", condition="no-duck")
    for index, record in enumerate(test):
        record["captureGroup"] = f"test-scene-{index // 2}"
    test_yaml = _prepare(root / "test-data", test, kind="real", split="test")
    baseline_run = root / "baseline-run"
    (baseline_run / "train").mkdir(parents=True)
    baseline._write_json(
        baseline_run / "run.json",
        {
            "status": "complete",
            "dataset_fingerprint": base_audit["dataset_fingerprint"],
            "best_checkpoint_sha256": baseline._hash_file(checkpoint),
            "tracking": {"url": "https://wandb.ai/example/ducks/runs/base1234"},
        },
    )
    (baseline_run / "train/results.csv").write_text(
        "epoch,metrics/mAP50(B),metrics/mAP50-95(B)\n1,0.6,0.4\n", "utf-8"
    )
    result = {
        "checkpoint": checkpoint,
        "baseline_data": original,
        "baseline_run": baseline_run,
        "test": test_yaml,
    }
    for count in (55, 100):
        directory = root / f"sf{count}-run"
        weights = directory / "train/weights"
        weights.mkdir(parents=True)
        plan = finetune.plan_finetuning(
            collection_size=count,
            synthetic_55=small,
            synthetic_100=large,
            validation=validation,
            checkpoint=checkpoint,
        )
        report = copy.deepcopy(plan)
        report.update(status="complete", started_at="2026-10-28T00:00:00Z")
        for name in ("best", "last"):
            path = weights / f"{name}.pt"
            path.write_bytes(f"SF{count} {name} weights fixture".encode())
            report[f"{name}_checkpoint_sha256"] = baseline._hash_file(path)
        report["sampling"].update(observed_optimizer_updates=200, observed_draws=1600)
        report.update(best_checkpoint_sampling_epoch=10, best_checkpoint_optimizer_updates=100)
        report["tracking"] = {"url": f"https://wandb.ai/example/ducks/runs/sf{count}"}
        (directory / "input-baseline.pt").write_bytes(checkpoint.read_bytes())
        (directory / "train/results.csv").write_text(
            "epoch,metrics/mAP50(B),metrics/mAP50-95(B),private\n1,0.7,0.5,/Users/private\n",
            "utf-8",
        )
        baseline._write_json(directory / "run.json", report)
        baseline._write_json(
            directory / "dataset-audit.json", {"source_audits": plan["source_audits"]}
        )
        result[f"sf{count}_run"] = directory
    return result


@pytest.fixture(scope="module")
def inputs(tmp_path_factory):
    root = tmp_path_factory.mktemp("comparison-inputs")
    with pytest.MonkeyPatch.context() as patch:
        yield make_inputs(root, patch)


def _report(inputs, role=55):
    path = inputs[f"sf{role}_run"] / "run.json"
    return path, json.loads(path.read_text("utf-8"))


def test_plan_checks_all_three_models_without_backend_or_writes(inputs, monkeypatch):
    monkeypatch.setattr(baseline, "_load_torch", lambda: pytest.fail("Plan imported Torch"))
    root = inputs["checkpoint"].parent
    before = {str(path): path.stat().st_mtime_ns for path in root.rglob("*") if path.is_file()}
    plan = compare.plan_comparison(**inputs)
    assert plan["status"] == "planned" and plan["test_split_used"] is False
    assert set(plan["models"]) == {"B0", "SF55", "SF100"}
    assert plan["test_audit"]["source_kind"] == "real"
    assert plan["test_audit"]["required_splits"] == ["test"]
    assert plan["settings"]["confidence"] == 0.25
    assert plan["training_runs"]["SF55"]["sources"]["validation"]["counts"]["val"]["images"] == 50
    assert before == {
        str(path): path.stat().st_mtime_ns for path in root.rglob("*") if path.is_file()
    }


@pytest.mark.parametrize("change", ["incomplete", "baseline", "budget", "comparison", "settings"])
def test_incoherent_training_runs_are_rejected(inputs, tmp_path, change):
    path, value = _report(inputs)
    old = path.read_bytes()
    try:
        if change == "incomplete":
            value["status"] = "failed"
        elif change == "baseline":
            value["starting_checkpoint_sha256"] = "0" * 64
        elif change == "budget":
            value["sampling"]["observed_optimizer_updates"] = 199
        elif change == "comparison":
            value["provenance"]["comparison_fingerprint"] = "0" * 64
        else:
            value["training_arguments"]["lr0"] = 0.001
        baseline._write_json(path, value)
        with pytest.raises(ValueError):
            compare.plan_comparison(**inputs)
    finally:
        path.write_bytes(old)


def test_changed_checkpoint_is_rejected(inputs):
    path = inputs["sf55_run"] / "train/weights/best.pt"
    original = path.read_bytes()
    try:
        path.write_bytes(b"changed")
        with pytest.raises(ValueError, match="checkpoint is missing or changed"):
            compare.plan_comparison(**inputs)
    finally:
        path.write_bytes(original)


@pytest.mark.parametrize(
    "source,field",
    [("original", "captureGroup"), ("synthetic", "id"), ("validation", "image_sha256")],
)
def test_test_overlap_is_rejected_for_all_prior_sources(inputs, monkeypatch, source, field):
    native = compare.validate_dataset
    saved = json.loads((inputs["sf100_run"] / "dataset-audit.json").read_text())
    target = (
        native(inputs["baseline_data"])["records"][0]
        if source == "original"
        else saved["source_audits"]["validation" if source == "validation" else "synthetic_100"][
            "records"
        ][0]
    )

    def validator(path, **kwargs):
        audit = native(path, **kwargs)
        if Path(path) == inputs["test"]:
            audit["records"][0][field] = target[field]
        return audit

    monkeypatch.setattr(compare, "validate_dataset", validator)
    with pytest.raises(DatasetError, match="Real test overlaps"):
        compare.plan_comparison(**inputs)


def test_fixed_matching_counts_duplicate_detections_misses_and_negative_false_alarms():
    records = [
        {
            "id": "a",
            "captureGroup": "one",
            "condition": "partial-occlusion",
            "boxes": [[0, 0, 10, 10]],
        },
        {
            "id": "b",
            "captureGroup": "two",
            "condition": "heavy-occlusion",
            "boxes": [[0, 0, 10, 10]],
        },
        {"id": "c", "captureGroup": "two", "condition": "no-duck", "boxes": []},
    ]
    predictions = [
        {
            "image_id": "a",
            "detections": [
                {"box": [0, 0, 10, 10], "confidence": 0.9},
                {"box": [0, 0, 10, 10], "confidence": 0.8},
            ],
        },
        {"image_id": "b", "detections": [{"box": [0, 0, 10, 10], "confidence": 0.1}]},
        {"image_id": "c", "detections": [{"box": [0, 0, 10, 10], "confidence": 0.5}]},
    ]
    metrics = compare.fixed_metrics(records, predictions, 0.25)
    assert metrics["overall"]["tp"] == 1
    assert metrics["overall"]["fp"] == 2
    assert metrics["overall"]["fn"] == 1
    assert metrics["overall"]["precision"] == 1 / 3
    assert metrics["overall"]["recall"] == 0.5
    assert metrics["overall"]["negative_image_false_positive_rate"] == 1
    assert metrics["by_scene"]["unobscured"]["recall"] is None
    assert metrics["by_scene"]["partial-occlusion"]["recall"] == 1
    assert metrics["by_scene"]["heavy-occlusion"]["recall"] == 0
    with pytest.raises(ValueError, match="exactly once"):
        compare.fixed_metrics(records, predictions[:-1], 0.25)


class Tensor:
    def __init__(self, values):
        self.values = values

    def cpu(self):
        return self

    def tolist(self):
        return self.values


def fake_backend(output: Path, *, fail_on=None):
    calls = []

    class Model:
        task, names = "detect", {0: "duck"}

        def __init__(self, checkpoint):
            self.role = (
                "B0"
                if Path(checkpoint).name == "baseline-20261006.pt"
                else ("SF55" if "sf55-run" in checkpoint else "SF100")
            )

        def predict(self, **kwargs):
            calls.append((self.role, "predict", kwargs))
            return [
                SimpleNamespace(
                    orig_shape=(80, 100),
                    boxes=SimpleNamespace(
                        xyxy=Tensor([[20.0, 10.0, 60.0, 50.0]]),
                        conf=Tensor([0.8]),
                        cls=Tensor([0.0]),
                    ),
                )
            ]

        def val(self, **kwargs):
            calls.append((self.role, "val", kwargs))
            directory = Path(kwargs["project"])
            assert (directory / f"{self.role.lower()}-predictions.json").is_file()
            assert kwargs["split"] == "test" and kwargs["conf"] == 0.001
            assert yaml.safe_load(Path(kwargs["data"]).read_text())["train"] is None
            if self.role == fail_on:
                raise RuntimeError("simulated evaluation failure")
            return SimpleNamespace(box=SimpleNamespace(map50=0.7, map=0.5))

    return Model, calls


@pytest.fixture
def evaluated(inputs, tmp_path, monkeypatch):
    monkeypatch.setattr(
        baseline,
        "_capture_environment",
        lambda *args: {
            "versions": {"ultralytics": finetune.ULTRALYTICS_VERSION},
            "git": {"commit": "fixture"},
            "hardware": {"selected_device": "cpu"},
        },
    )
    model, calls = fake_backend(tmp_path)
    result = compare.evaluate_comparison(
        **inputs,
        device="cpu",
        output=tmp_path / "runs",
        model_factory=model,
        torch_module=hardware(),
    )
    return Path(result["run_dir"]) / "comparison.json", result, calls


def test_all_three_use_identical_test_settings_and_save_predictions_before_metrics(evaluated):
    path, result, calls = evaluated
    assert result["status"] == "complete" and result["test_split_used"] is True
    assert len([call for call in calls if call[1] == "predict"]) == 12
    validations = [kwargs for _, operation, kwargs in calls if operation == "val"]
    assert len(validations) == 3
    assert (
        len(
            {
                json.dumps(
                    {key: value for key, value in kwargs.items() if key != "name"}, sort_keys=True
                )
                for kwargs in validations
            }
        )
        == 1
    )
    assert result["models"]["B0"]["fixed"]["overall"]["negative_image_false_positive_rate"] == 1
    assert set(result["training_history"]) == {"B0", "SF55", "SF100"}
    assert all("private" not in row for rows in result["training_history"].values() for row in rows)
    assert (path.parent / "report.md").is_file() and (path.parent / "metrics.csv").is_file()
    assert len(result["differences"]) == 3
    for difference in result["differences"].values():
        assert difference["point_difference"]["recall"] == 0
        assert difference["paired_group_bootstrap_95_percent"]["recall"]["lower"] == 0
    public = (path.parent / "comparison-public.json").read_text()
    assert "test-scene-" not in public and str(path.parent) not in public
    assert '"per_image"' not in public and "originalName" not in public
    assert '"by_category"' in public and '"by_tag"' in public
    markdown = (path.parent / "report.md").read_text()
    assert "Primary photo categories" in markdown and "Additional condition tags" in markdown


def test_failed_second_model_retains_first_predictions_and_never_has_complete_report(
    inputs, tmp_path, monkeypatch
):
    monkeypatch.setattr(baseline, "_capture_environment", lambda *args: {})
    model, _ = fake_backend(tmp_path, fail_on="SF55")
    with pytest.raises(RuntimeError, match="simulated evaluation failure"):
        compare.evaluate_comparison(
            **inputs, output=tmp_path / "runs", model_factory=model, torch_module=hardware()
        )
    path = next((tmp_path / "runs").glob("*/comparison.json"))
    assert json.loads(path.read_text())["status"] == "failed"
    assert (path.parent / "b0-predictions.json").is_file()
    assert (path.parent / "sf55-predictions.json").is_file()
    assert not (path.parent / "report.md").exists()
    with pytest.raises(ValueError, match="completed"):
        reporting.write_local_report(path)


def fake_publication(*, fail=False, shutdown_fail=False):
    calls = {"logs": [], "files": [], "saves": [], "init": []}

    class Run:
        entity, id, url, disabled = (
            "example",
            "abcd1234",
            "https://wandb.ai/example/ducks/runs/abcd1234",
            False,
        )

        def __init__(self):
            self.summary = {}

        def log(self, item):
            calls["logs"].append(item)

        def log_artifact(self, artifact):
            return SimpleNamespace(
                wait=lambda **kwargs: SimpleNamespace(qualified_name="example/ducks/report:v0")
            )

        def finish(self, **kwargs):
            if shutdown_fail:
                raise RuntimeError("shutdown failed")

    class Artifact:
        def __init__(self, **kwargs):
            pass

        def add_file(self, path, name):
            calls["files"].append(name)

    class Report:
        url = "https://wandb.ai/example/ducks/reports/comparison--abc"

        def __init__(self, **kwargs):
            calls["saves"].append(kwargs)

        def save(self):
            if fail:
                raise RuntimeError("network failed")

    def initialise(**kwargs):
        calls["init"].append(kwargs)
        return Run()

    sdk = SimpleNamespace(
        init=initialise,
        Artifact=Artifact,
        Settings=lambda **kwargs: kwargs,
        Table=lambda **kwargs: kwargs,
    )
    reports = SimpleNamespace(
        Report=Report,
        MarkdownBlock=lambda **kwargs: kwargs,
        Runset=lambda **kwargs: kwargs,
        PanelGrid=lambda **kwargs: kwargs,
        LinePlot=lambda **kwargs: kwargs,
    )
    return sdk, reports, calls


def test_publish_uploads_sanitised_all_model_report_and_is_idempotent(evaluated, monkeypatch):
    path, _, _ = evaluated
    monkeypatch.setattr(reporting, "load_environment", lambda: None)
    sdk, reports, calls = fake_publication()
    result = reporting.publish_comparison(
        comparison=path, wandb_project="ducks", sdk=sdk, reports_sdk=reports
    )
    assert result["status"] == "published"
    assert result["report_url"].startswith("https://wandb.ai/")
    assert all("predictions" not in name for name in calls["files"])
    assert set(calls["files"]) == {
        "comparison-public.json",
        "metrics.csv",
        "report.md",
        "report.html",
        "training-history.json",
    }
    assert len(calls["saves"]) == 1
    assert "B0" in calls["saves"][0]["blocks"][0]["text"]
    assert len(calls["saves"][0]["blocks"][1]["panels"]) == 3
    assert (
        reporting.publish_comparison(
            comparison=path, wandb_project="ducks", sdk=sdk, reports_sdk=reports
        )
        == result
    )
    assert len(calls["init"]) == 1


def test_failed_publication_retains_local_results_and_remote_run_receipt(evaluated, monkeypatch):
    path, _, _ = evaluated
    monkeypatch.setattr(reporting, "load_environment", lambda: None)
    sdk, reports, _ = fake_publication(fail=True)
    with pytest.raises(RuntimeError, match="local results"):
        reporting.publish_comparison(comparison=path, sdk=sdk, reports_sdk=reports)
    receipt = json.loads((path.parent / "publication.json").read_text())
    assert receipt["status"] == "failed" and receipt["run_id"] == "abcd1234"
    assert json.loads(path.read_text())["status"] == "complete"
    assert (path.parent / "report.md").is_file()
    with pytest.raises(ValueError, match="earlier publication"):
        reporting.publish_comparison(comparison=path, sdk=sdk, reports_sdk=reports)


def test_report_save_survives_sdk_shutdown_failure(evaluated, monkeypatch):
    path, _, _ = evaluated
    monkeypatch.setattr(reporting, "load_environment", lambda: None)
    sdk, reports, _ = fake_publication(shutdown_fail=True)
    receipt = reporting.publish_comparison(comparison=path, sdk=sdk, reports_sdk=reports)
    assert receipt["status"] == "published"
    assert receipt["shutdown_error_type"] == "RuntimeError" and receipt["report_url"]


def test_modified_saved_predictions_cannot_be_published(evaluated):
    path, _, _ = evaluated
    (path.parent / "b0-predictions.json").write_text("{}")
    with pytest.raises(ValueError, match="predictions changed"):
        reporting.write_local_report(path)


@pytest.mark.parametrize("change", ["result", "project", "entity"])
def test_published_receipt_cannot_mask_changed_results_or_destination(
    evaluated, monkeypatch, change
):
    path, _, _ = evaluated
    monkeypatch.setattr(reporting, "load_environment", lambda: None)
    sdk, reports, calls = fake_publication()
    reporting.publish_comparison(
        comparison=path, wandb_project="ducks", wandb_entity="example", sdk=sdk, reports_sdk=reports
    )
    args = {"wandb_project": "ducks", "wandb_entity": "example"}
    if change == "result":
        record = json.loads(path.read_text())
        record["models"]["B0"]["ap"]["map50"] = 0.2
        baseline._write_json(path, record)
    elif change == "project":
        args["wandb_project"] = "another-project"
    else:
        args["wandb_entity"] = "another-entity"
    export = (path.parent / "comparison-public.json").read_bytes()
    with pytest.raises(ValueError, match="different results or a different destination"):
        reporting.publish_comparison(comparison=path, sdk=sdk, reports_sdk=reports, **args)
    assert (path.parent / "comparison-public.json").read_bytes() == export
    assert len(calls["init"]) == 1


@pytest.mark.parametrize("confidence", [0.001, 0, 1, float("nan"), float("inf"), True])
def test_invalid_operating_points_fail_before_audit(confidence):
    with pytest.raises(ValueError, match="confidence"):
        compare.plan_comparison(
            sf55_run=Path("missing"),
            sf100_run=Path("missing"),
            test=Path("missing"),
            confidence=confidence,
        )
