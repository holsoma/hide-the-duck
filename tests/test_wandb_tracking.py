from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_baseline import FakeYOLO, audited_dataset, hardware

from hide_duck.detection import baseline
from hide_duck.tracking.wandb import WandbTracker, public_config


@pytest.fixture
def fake_environment(monkeypatch):
    monkeypatch.setattr(
        baseline,
        "_capture_environment",
        lambda *args: {
            "versions": {"torch": "test-version"},
            "git": {"commit": "test-commit"},
            "hardware": {"selected_device": args[2]},
        },
    )


class FakeArtifact:
    def __init__(self, name, type, metadata):
        self.name, self.type, self.metadata = name, type, metadata
        self.files = {}

    def add_file(self, path, name):
        self.files[name] = Path(path).read_bytes()

    def wait(self, timeout):
        assert timeout == 30
        return SimpleNamespace(version="v2", qualified_name=f"team/ducks/{self.name}:v2")


class FakeRun:
    def __init__(self, directory):
        self.id, self.entity, self.url = "run123", "team", "https://wandb.ai/team/ducks/runs/run123"
        self.dir = str(directory / "wandb/offline-run-test/files")
        self.disabled = False
        self.logs, self.artifacts, self.aliases = [], [], []
        self.summary, self.exit_code = {}, None

    def define_metric(self, *args, **kwargs):
        pass

    def log(self, values):
        self.logs.append(values)

    def log_artifact(self, artifact, aliases):
        self.artifacts.append(artifact)
        self.aliases.append(aliases)
        return artifact

    def finish(self, exit_code):
        self.exit_code = exit_code


class FakeSDK:
    Artifact = FakeArtifact
    Settings = staticmethod(lambda **kwargs: kwargs)
    Image = staticmethod(lambda path: {"image": Path(path).name})

    def init(self, **kwargs):
        self.arguments = kwargs
        self.current = FakeRun(Path(kwargs["dir"]))
        return self.current


def inputs(tmp_path):
    effective = baseline._load_config(None)
    audit = audited_dataset(tmp_path)
    report = {
        "status": "complete",
        "started_at": "test-start",
        "completed_at": "test-end",
        "training_arguments": {"epochs": 2, "device": "mps", "batch": 4},
        "versions": {"torch": "test"},
        "hardware": {"selected_device": "mps"},
        "git": {"commit": "commit123", "branch": "test", "working_tree": " M file"},
        "validation": {"split": "val", "metrics": {"map50": 0.4}, "checkpoint_sha256": "hash"},
        "run_dir": str(tmp_path),
        "error": "/Users/private-user/error-with-secret",
    }
    options = {
        "mode": "offline",
        "project": "ducks",
        "entity": "team",
        "tags": ["baseline"],
        "job_type": "baseline",
    }
    return effective, audit, report, options


def test_config_logs_identity_and_settings_without_user_paths_or_test_details(tmp_path):
    effective, audit, report, _ = inputs(tmp_path)
    effective["model"]["starting_checkpoint"] = r"C:\Users\private-user\models\baseline.pt"
    effective["runtime"] = {"api_key": "secret-token"}
    audit["reviews"] = "/Users/private-user/reviews.csv"
    safe = public_config(effective, audit, report)
    serialised = json.dumps(safe)
    assert "private-user" not in serialised and "secret-token" not in serialised
    assert safe["model"]["starting_checkpoint"] == "baseline.pt"
    assert safe["data"]["counts"] == {s: audit["counts"][s] for s in ("train", "val")}
    assert safe["data"]["review_fingerprint"] == "approval-sha256"
    assert safe["training"]["device"] == "mps" and safe["git"]["dirty"] is True
    assert safe["data"]["synthetic_sampling_ratio"] == 0
    assert all(key not in safe for key in ("sampling", "exposure", "provenance"))


def synthetic_details():
    return {
        "sampling": {
            "policy": "uniform-with-replacement", "batch_size": 8, "batches_per_epoch": 13,
            "epochs": 10, "planned_optimizer_updates": 130, "observed_optimizer_updates": 130,
            "planned_draws": 1040, "observed_draws": 1040,
        },
        "exposure": {
            "expected_draws_per_image": 1040 / 55, "minimum_observed_draws": 10,
            "maximum_observed_draws": 26, "unique_images_sampled": 55,
        },
        "provenance": {
            "synthetic_fingerprint": "a" * 64, "synthetic_55_fingerprint": "a" * 64,
            "validation_fingerprint": "b" * 64, "comparison_fingerprint": "c" * 64,
            "baseline_sha256": "d" * 64, "synthetic_image_count": 55,
            "validation_image_count": 50, "validation_source_kind": "synthetic",
            "nested_subset_verified": True,
        },
    }


def test_synthetic_config_logs_only_declared_safe_counters_and_fingerprints(tmp_path):
    effective, audit, report, _ = inputs(tmp_path)
    effective["data"]["synthetic_sampling_ratio"] = 1.0
    effective["experiment"]["stage"] = "synthetic-finetuning"
    expected = synthetic_details()
    report.update(expected)
    report["sampling"]["local_schedule"] = "/Users/private-user/draws.json"
    report["exposure"]["per_image_counts"] = {"private-image-id": 20}
    report["provenance"]["source_audits"] = {"raw_records": ["secret-token"]}
    audit["source_audits"] = {"raw_records": ["secret-token"]}
    safe = public_config(effective, audit, report)
    assert safe["data"]["synthetic_sampling_ratio"] == 1.0
    assert safe["experiment"]["stage"] == "synthetic-finetuning"
    for section, values in synthetic_details().items():
        assert safe[section] == values
    serialised = json.dumps(safe)
    assert all(value not in serialised for value in (
        "private-user", "private-image-id", "secret-token", "source_audits", "per_image_counts",
    ))


def test_public_run_details_ignore_wrong_types_paths_and_nonfinite_values(tmp_path):
    effective, audit, report, _ = inputs(tmp_path)
    report.update({
        "sampling": {"policy": "https://private.invalid/?token=secret-token", "batch_size": True,
                     "epochs": "10", "planned_draws": -1, "observed_draws": 16},
        "exposure": {"expected_draws_per_image": float("inf"), "minimum_observed_draws": -1,
                     "maximum_observed_draws": 3.5, "unique_images_sampled": 2},
        "provenance": {"synthetic_fingerprint": "/Users/private-user/manifest.json",
                       "baseline_sha256": {"token": "secret-token"},
                       "synthetic_image_count": 55, "nested_subset_verified": "true",
                       "validation_source_kind": "/Users/private-user/synthetic"},
    })
    safe = public_config(effective, audit, report)
    assert safe["sampling"] == {"observed_draws": 16}
    assert safe["exposure"] == {"unique_images_sampled": 2}
    assert safe["provenance"] == {"synthetic_image_count": 55}
    assert "secret-token" not in json.dumps(safe)


def test_epoch_logging_deduplicates_best_model_callback_and_ignores_nonfinite_values(tmp_path):
    effective, audit, report, options = inputs(tmp_path)
    sdk = FakeSDK()
    tracker = WandbTracker(tmp_path, options, effective, audit, report, sdk=sdk)
    csv_path = tmp_path / "results.csv"
    trainer = SimpleNamespace(csv=csv_path)
    csv_path.write_text("epoch, train/box_loss, metrics/mAP50(B), bad\n1, 1.2, 0.3, nan\n", "utf-8")
    tracker.log_epoch(trainer)
    tracker.log_epoch(trainer)
    csv_path.write_text(
        "epoch,train/box_loss,metrics/mAP50(B),bad\n1,1.2,0.3,nan\n2,0.9,0.4,inf\n", "utf-8"
    )
    tracker.log_epoch(trainer)
    tracker.log_epoch(trainer)
    assert len(sdk.current.logs) == 2
    assert sdk.current.logs[1] == {"epoch": 2.0, "train/box_loss": 0.9, "metrics/mAP50(B)": 0.4}


def test_complete_run_saves_checkpoints_metrics_and_allowed_plots_only(tmp_path):
    effective, audit, report, options = inputs(tmp_path)
    options["mode"] = "online"
    weights = tmp_path / "train/weights"
    weights.mkdir(parents=True)
    (weights / "best.pt").write_bytes(b"best")
    (weights / "last.pt").write_bytes(b"last")
    (tmp_path / "train/results.csv").write_text("epoch,loss\n1,0.2\n", "utf-8")
    (tmp_path / "train/results.png").write_bytes(b"plot stub")
    (tmp_path / "train/train_batch0.png").write_bytes(b"photograph stub")
    sdk = FakeSDK()
    tracker = WandbTracker(tmp_path, options, effective, audit, report, sdk=sdk)
    tracker.finish(report)
    assert sdk.current.exit_code == 0
    assert sdk.current.summary["best_validation/map50"] == 0.4
    assert sdk.current.summary["test_split_used"] is False
    model, evaluation = sdk.current.artifacts
    assert model.name.startswith("yolo11n-baseline-")
    assert model.files == {"best.pt": b"best", "last.pt": b"last"}
    assert set(evaluation.files) == {"report.json", "train/results.csv", "train/results.png"}
    assert "private-user" not in evaluation.files["report.json"].decode()
    assert all(
        a["version"] == "v2" and a["qualified_name"].endswith(":v2")
        for a in tracker.info()["artifacts"]
    )
    assert sdk.current.aliases == [["run-run123"], ["run-run123"]]


@pytest.mark.parametrize("status", ["complete", "failed"])
def test_synthetic_finish_refreshes_actual_updates_exposures_and_model_stage(tmp_path, status):
    effective, audit, report, options = inputs(tmp_path)
    effective["data"]["synthetic_sampling_ratio"] = 1.0
    effective["experiment"]["stage"] = "synthetic-finetuning"
    report.update(synthetic_details())
    report["sampling"]["observed_optimizer_updates"] = 0
    report["sampling"]["observed_draws"] = 0
    report["exposure"].update(minimum_observed_draws=0, maximum_observed_draws=0, unique_images_sampled=0)
    weights = tmp_path / "train/weights"
    weights.mkdir(parents=True)
    (weights / "best.pt").write_bytes(b"best")
    (weights / "last.pt").write_bytes(b"last")
    sdk = FakeSDK()
    tracker = WandbTracker(tmp_path, options, effective, audit, report, sdk=sdk)

    class RunConfig(dict):
        def update(self, values, *, allow_val_change=False):
            assert allow_val_change is True
            super().update(values)

    sdk.current.config = RunConfig()
    report.update(synthetic_details())
    report["status"] = status
    report["provenance"]["raw_records"] = [{"path": "/Users/private-user/secret-token.jpg"}]
    tracker.finish(report)
    assert sdk.current.exit_code == (0 if status == "complete" else 1)
    assert sdk.current.summary["sampling/observed_optimizer_updates"] == 130
    assert sdk.current.summary["sampling/observed_draws"] == 1040
    assert sdk.current.summary["exposure/unique_images_sampled"] == 55
    assert sdk.current.config["sampling"]["observed_optimizer_updates"] == 130
    model, evaluation = sdk.current.artifacts
    assert model.name.startswith("yolo11n-synthetic-finetuning-")
    assert model.metadata["sampling"]["observed_optimizer_updates"] == 130
    assert model.metadata["provenance"]["nested_subset_verified"] is True
    public = json.loads(evaluation.files["report.json"])
    assert public["config"]["sampling"] == synthetic_details()["sampling"]
    assert public["config"]["exposure"] == synthetic_details()["exposure"]
    assert public["config"]["provenance"] == synthetic_details()["provenance"]
    serialised = json.dumps({"public": public, "metadata": model.metadata})
    assert "private-user" not in serialised and "secret-token" not in serialised


def test_tracking_options_apply_cli_then_environment_and_keep_disabled_local(monkeypatch, tmp_path):
    monkeypatch.setattr("hide_duck.config.load_environment", lambda: None)
    monkeypatch.setenv("WANDB_PROJECT", "environment-project")
    monkeypatch.setenv("WANDB_ENTITY", "environment-team")
    effective = baseline._load_config(None)
    options = baseline._tracking_options(
        effective, "offline", "cli-project", "cli-team", "baseline"
    )
    assert options["project"] == "cli-project" and options["entity"] == "cli-team"
    effective = baseline._load_config(None)
    options = baseline._tracking_options(effective, "online", None, None, "baseline")
    assert options["project"] == "environment-project" and options["entity"] == "environment-team"
    monkeypatch.setattr(
        "hide_duck.config.load_environment",
        lambda: pytest.fail("Loaded .env for disabled tracking"),
    )
    effective = baseline._load_config(None)
    assert baseline._tracking_options(effective, None, None, None, "baseline")["mode"] == "disabled"
    unused = tmp_path / "unused"
    assert baseline._start_tracking(unused, effective, {}, {}) is None
    assert not unused.exists()


@pytest.mark.parametrize("failure", ["training", "tracking", "none"])
def test_training_lifecycle_preserves_local_results_and_finishes_wandb(
    tmp_path, fake_environment, monkeypatch, failure
):
    sdk = FakeSDK()
    audit = audited_dataset(tmp_path)
    monkeypatch.setattr("hide_duck.config.load_environment", lambda: None)
    monkeypatch.delenv("WANDB_ENTITY", raising=False)
    monkeypatch.delenv("WANDB_PROJECT", raising=False)
    monkeypatch.setattr(
        baseline,
        "_start_tracking",
        lambda run, effective, audit, report: WandbTracker(
            run, effective["tracking"], effective, audit, report, sdk=sdk
        ),
    )

    class TrackedYOLO(FakeYOLO):
        def add_callback(self, event, callback):
            assert event == "on_fit_epoch_end"
            self.callback = callback

        def train(self, **arguments):
            if failure == "training":
                raise RuntimeError("training failed")
            super().train(**arguments)
            self.callback(SimpleNamespace(csv=Path(arguments["project"]) / "train/results.csv"))
            if failure == "tracking":
                sdk.current.log_artifact = lambda *args, **kwargs: (_ for _ in ()).throw(
                    RuntimeError("upload failed")
                )

    arguments = {
        "output": tmp_path / "runs",
        "model_factory": TrackedYOLO,
        "dataset_validator": lambda *args, **kwargs: audit,
        "torch_module": hardware(),
        "tracking": "offline",
        "wandb_entity": "team",
    }
    if failure == "training":
        with pytest.raises(RuntimeError, match="training failed"):
            baseline.train_baseline(Path(audit["data_yaml"]), **arguments)
        assert sdk.current.exit_code == 1
        report = json.loads(next((tmp_path / "runs").glob("*/run.json")).read_text())
        assert report["status"] == "failed"
    else:
        report = baseline.train_baseline(Path(audit["data_yaml"]), **arguments)
        assert report["status"] == "complete" and sdk.current.exit_code == 0
        assert Path(report["best_checkpoint"]).is_file()
        assert bool(report["tracking"]["errors"]) == (failure == "tracking")
        assert json.loads((Path(report["run_dir"]) / "run.json").read_text()) == report


@pytest.mark.parametrize("b1_fallback", [False, True])
def test_login_failure_preserves_strict_training_or_completes_b1_locally(
    tmp_path, fake_environment, monkeypatch, b1_fallback
):
    audit = audited_dataset(tmp_path)
    monkeypatch.setattr("hide_duck.config.load_environment", lambda: None)

    class FailedSDK(FakeSDK):
        def init(self, **kwargs):
            raise RuntimeError("authentication failed")

    monkeypatch.setattr(
        baseline,
        "_start_tracking",
        lambda run, effective, audit, report: WandbTracker(
            run, effective["tracking"], effective, audit, report, sdk=FailedSDK()
        ),
    )
    FakeYOLO.calls = []
    options = dict(output=tmp_path / "runs", model_factory=FakeYOLO,
                   dataset_validator=lambda *args, **kwargs: audit, torch_module=hardware(),
                   tracking="online", wandb_entity="team", allow_local_tracking_fallback=b1_fallback)
    if b1_fallback:
        baseline.train_baseline(Path(audit["data_yaml"]), **options)
    else:
        with pytest.raises(RuntimeError, match="wandb login"):
            baseline.train_baseline(Path(audit["data_yaml"]), **options)
    report = json.loads(next((tmp_path / "runs").glob("*/run.json")).read_text())
    if b1_fallback:
        assert report["status"] == "complete"
        assert report["tracking"]["mode"] == "disabled" and report["tracking"]["requested_mode"] == "online"
        assert Path(report["best_checkpoint"]).is_file() and report["validation"]["metrics"]
    else:
        assert not FakeYOLO.calls
        assert report["status"] == "failed"
