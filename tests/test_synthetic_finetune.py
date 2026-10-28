from __future__ import annotations

import builtins
import copy
import hashlib
import io
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from PIL import Image
from test_baseline import hardware
from test_dataset import _approve

from hide_duck.data.dataset import DatasetError, prepare_dataset
from hide_duck.detection import baseline, finetune


def _records(indices: list[int], *, split: str = "train") -> list[dict]:
    categories = (["partial-occlusion"] * 16 + ["heavy-occlusion"] * 16
                  + ["multiple"] * 11 + ["no-duck"] * 6 + ["unobscured"] * 6
                  + ["partial-occlusion"] * 14 + ["heavy-occlusion"] * 14
                  + ["multiple"] * 9 + ["no-duck"] * 4 + ["unobscured"] * 4)
    result = []
    for index in indices:
        stream = io.BytesIO()
        Image.new("RGB", (100, 80), (index, 75, 110)).save(stream, format="PNG")
        pixels = stream.getvalue()
        image_id = hashlib.sha256(pixels).hexdigest()
        category = categories[index] if index < len(categories) else "unobscured"
        boxes = [] if category == "no-duck" else [[20, 10, 60, 50]]
        if category == "multiple":
            boxes.append([70, 50, 90, 70])
        result.append({
            "id": image_id, "originalName": f"image-{index}.png", "mime": "image/png",
            "width": 100, "height": 80, "boxes": boxes,
            "annotationStatus": "labelled" if boxes else "negative", "reviewStatus": "pending",
            "captureGroup": f"synthetic-{split}-group-{index // 10}",
            "split": split, "condition": "partial-occlusion" if category == "multiple" else category,
            "tags": [], "annotator": "Amos", "notes": "Visible extent checked",
            "imagePath": f"images/{split}/duck_{image_id[:16]}.png",
            "labelPath": f"labels/{split}/duck_{image_id[:16]}.txt", "_pixels": pixels,
        })
    return result


def _prepare(root: Path, records: list[dict], *, kind: str, split: str,
             approved: bool = True) -> Path:
    export = root / "export"
    export.mkdir(parents=True)
    metadata = []
    for source in records:
        record = copy.deepcopy(source)
        pixels = record.pop("_pixels")
        for key in ("imagePath", "labelPath"):
            (export / record[key]).parent.mkdir(parents=True, exist_ok=True)
        (export / record["imagePath"]).write_bytes(pixels)
        lines = [f"0 {(box[0] + box[2]) / 200:.6f} {(box[1] + box[3]) / 160:.6f} "
                 f"{(box[2] - box[0]) / 100:.6f} {(box[3] - box[1]) / 80:.6f}"
                 for box in record["boxes"]]
        (export / record["labelPath"]).write_text("\n".join(lines) + ("\n" if lines else ""), "utf-8")
        metadata.append(record)
    (export / "annotations.json").write_text(json.dumps({
        "format": "hide-the-duck-annotations", "version": 1, "classes": {"0": "duck"},
        "boxRule": "visible-extent", "coordinateFormat": "pixel-xyxy", "imagesIncluded": True,
        "reviewStatus": "pending", "records": metadata,
    }), "utf-8")
    prepared = root / "prepared"
    prepare_dataset(export, prepared, source_kind=kind, required_splits=(split,))
    if approved:
        _approve(prepared)
    return prepared / "data.yaml"


@pytest.fixture(scope="module")
def prepared_collections(tmp_path_factory):
    tmp_path = tmp_path_factory.mktemp("reviewed-synthetic-collections")
    synthetic = _records(list(range(100)))
    validation = _records(list(range(200, 250)), split="val")
    checkpoint = tmp_path / "baseline-20261006.pt"
    checkpoint.write_bytes(b"exact saved trained baseline fixture")
    config = yaml.safe_load(finetune.DEFAULT_CONFIG.read_text("utf-8"))
    config["training"].update(epochs=2, batches_per_epoch=3)
    config_file = tmp_path / "quick.yaml"
    config_file.write_text(yaml.safe_dump(config), "utf-8")
    return {
        "synthetic_55": _prepare(tmp_path / "sf55", synthetic[:55], kind="synthetic", split="train"),
        "synthetic_100": _prepare(tmp_path / "sf100", synthetic, kind="synthetic", split="train"),
        "validation": _prepare(tmp_path / "validation", validation, kind="synthetic", split="val"),
        "checkpoint": checkpoint, "config": config_file,
        "synthetic_records": synthetic, "validation_records": validation,
    }


@pytest.fixture
def collections(prepared_collections, monkeypatch):
    monkeypatch.setattr(finetune, "BASELINE_SHA256", hashlib.sha256(
        prepared_collections["checkpoint"].read_bytes()
    ).hexdigest())
    return prepared_collections


def _inputs(collections, size=55, *, config=True):
    result = {key: collections[key] for key in ("synthetic_55", "validation", "checkpoint")}
    result["collection_size"] = size
    if size == 100:
        result["synthetic_100"] = collections["synthetic_100"]
    if config:
        result["config"] = collections["config"]
    return result


@pytest.fixture
def fake_environment(monkeypatch):
    monkeypatch.setattr(baseline, "_capture_environment", lambda *args: {
        "versions": {"torch": "test-torch"}, "git": {"commit": "test-commit"},
        "hardware": {"selected_device": args[2]},
    })


def _backend(*, mode="complete"):
    instances, training_calls, validation_calls = [], [], []

    def trainer_factory(plan, state):
        return SimpleNamespace(plan=plan, state=state)

    class FakeModel:
        def __init__(self, checkpoint):
            self.ckpt_path = checkpoint
            self.task, self.names = "detect", {0: "duck"}
            self.loaded_bytes = Path(checkpoint).read_bytes()
            instances.append(self)

        def train(self, **arguments):
            training_calls.append(arguments)
            trainer = arguments["trainer"]
            planned = trainer.plan["sampling"]
            observed_updates = planned["planned_optimizer_updates"]
            observed_draws = planned["planned_draws"]
            if mode == "missing-updates":
                observed_updates -= 1
            elif mode == "extra-updates":
                observed_updates += 1
            elif mode == "missing-draws":
                observed_draws -= 1
            elif mode == "extra-draws":
                observed_draws += 1
            elif mode == "exception":
                observed_updates, observed_draws = 1, planned["batch_size"]
            trainer.state.update(observed_optimizer_updates=observed_updates,
                                 observed_draws=observed_draws)
            sources = trainer.plan["source_audits"]
            source = sources["synthetic_100" if trainer.plan["collection_size"] == 100
                             else "synthetic_55"]
            image_ids = [record["id"] for record in source["records"]]
            trainer.state["image_draws"].update(image_ids[index % len(image_ids)]
                                                for index in range(observed_draws))
            if mode == "exception":
                raise RuntimeError("simulated training failure after one update")
            weights = Path(arguments["project"]) / "train/weights"
            weights.mkdir(parents=True)
            for name in ("best", "last"):
                if mode != f"missing-{name}":
                    (weights / f"{name}.pt").write_bytes(f"trained {name} fixture".encode())

        def val(self, **arguments):
            validation_calls.append(arguments)
            return SimpleNamespace(box=SimpleNamespace(mp=0.8, mr=0.6, map50=0.7, map=0.5))

    return SimpleNamespace(model_factory=FakeModel, trainer_factory=trainer_factory,
                           instances=instances, training=training_calls, validation=validation_calls)


@pytest.mark.parametrize("size", [55, 100])
def test_plan_audits_reviewed_single_split_sources_and_exact_nested_members(collections, size):
    plan = finetune.plan_finetuning(**_inputs(collections, size))
    assert plan["status"] == "planned" and plan["run_name"] == f"sf{size}"
    assert plan["collection_size"] == size
    assert plan["test_split_used"] is False and plan["resume"] is False
    assert plan["fresh_optimiser"] is True
    assert plan["provenance"]["synthetic_image_count"] == size
    assert plan["validation_source_kind"] == "synthetic"
    assert plan["validation_image_count"] == 50
    assert plan["provenance"]["validation_image_count"] == 50
    assert plan["provenance"]["validation_source_kind"] == "synthetic"
    assert plan["provenance"]["nested_subset_verified"] is (size == 100)
    assert plan["source_audits"]["synthetic_55"]["source_kind"] == "synthetic"
    assert plan["source_audits"]["synthetic_55"]["counts"]["val"]["images"] == 0
    assert plan["source_audits"]["validation"]["source_kind"] == "synthetic"
    assert plan["source_audits"]["validation"]["counts"]["train"]["images"] == 0
    assert plan["source_audits"]["synthetic_55"]["review_counts"] == {"approved": 55}
    assert plan["sampling"]["planned_optimizer_updates"] == 6
    assert plan["sampling"]["planned_draws"] == 48
    assert plan["exposure"]["expected_draws_per_image"] == 48 / size
    assert plan["training_arguments"]["nbs"] == plan["training_arguments"]["batch"] == 8


def test_default_plan_has_200_updates_and_1600_draws_and_is_side_effect_free(collections, monkeypatch):
    original_import = builtins.__import__

    def refuse_model_import(name, *args, **kwargs):
        if name.split(".")[0] in {"torch", "ultralytics"}:
            pytest.fail(f"Planning imported heavy backend: {name}")
        return original_import(name, *args, **kwargs)

    root = collections["checkpoint"].parent
    before = {str(path.relative_to(root)): path.read_bytes() for path in root.rglob("*") if path.is_file()}
    monkeypatch.setattr(builtins, "__import__", refuse_model_import)
    plan = finetune.plan_finetuning(**_inputs(collections, config=False))
    after = {str(path.relative_to(root)): path.read_bytes() for path in root.rglob("*") if path.is_file()}
    assert after == before
    assert plan["sampling"]["epochs"] == 20
    assert plan["sampling"]["batches_per_epoch"] == 10
    assert plan["sampling"]["planned_optimizer_updates"] == 200
    assert plan["sampling"]["planned_draws"] == 1600


@pytest.mark.parametrize("which", ["synthetic_55", "synthetic_100", "validation"])
def test_pending_reviews_refuse_training_before_backend_or_output(collections, tmp_path, monkeypatch, which):
    inputs = _inputs(collections, 100)
    source_records = (collections["validation_records"] if which == "validation"
                      else collections["synthetic_records"][:55 if which == "synthetic_55" else 100])
    inputs[which] = _prepare(tmp_path / "pending", source_records,
                             kind="synthetic",
                             split="val" if which == "validation" else "train", approved=False)
    monkeypatch.setattr(baseline, "_load_torch", lambda: pytest.fail("Loaded Torch before audit"))
    output = tmp_path / "must-not-exist"
    with pytest.raises(DatasetError, match="Independent review is incomplete"):
        finetune.train_finetuning(**inputs, output=output,
                                 model_factory=lambda *_: pytest.fail("Loaded a model before audit"))
    assert not output.exists()


@pytest.mark.parametrize("which", ["synthetic_55", "validation"])
def test_source_kind_mismatch_cannot_enter_comparison(collections, tmp_path, which):
    inputs = _inputs(collections)
    records = collections["synthetic_records"][:55] if which == "synthetic_55" else collections["validation_records"]
    inputs[which] = _prepare(tmp_path / "wrong-kind", records,
                             kind="real",
                             split="train" if which == "synthetic_55" else "val")
    with pytest.raises(DatasetError, match="Expected a synthetic"):
        finetune.plan_finetuning(**inputs)


@pytest.mark.parametrize("which", ["synthetic_55", "validation"])
@pytest.mark.parametrize("extra", ["opposite", "test"])
def test_extra_split_is_rejected_even_when_required_split_is_present(
    collections, tmp_path, which, extra,
):
    inputs = _inputs(collections)
    records = copy.deepcopy(collections["synthetic_records"][:55] if which == "synthetic_55"
                            else collections["validation_records"])
    wrong_split = "test" if extra == "test" else ("val" if which == "synthetic_55" else "train")
    records[-1]["split"] = wrong_split
    for key, directory, suffix in (("imagePath", "images", "png"), ("labelPath", "labels", "txt")):
        records[-1][key] = f"{directory}/{wrong_split}/duck_{records[-1]['id'][:16]}.{suffix}"
    records[-1]["captureGroup"] = "separate-extra-split"
    inputs[which] = _prepare(tmp_path / "extra-split", records,
                             kind="synthetic",
                             split="train" if which == "synthetic_55" else "val")
    with pytest.raises(DatasetError, match="must contain .* images only"):
        finetune.plan_finetuning(**inputs)


@pytest.mark.parametrize("count", [54, 99])
def test_collection_counts_are_exact(collections, tmp_path, count):
    size = 55 if count == 54 else 100
    inputs = _inputs(collections, size)
    inputs[f"synthetic_{size}"] = _prepare(tmp_path / "short", collections["synthetic_records"][:count],
                                          kind="synthetic", split="train")
    with pytest.raises(DatasetError, match=f"Expected exactly {size} approved synthetic images"):
        finetune.plan_finetuning(**inputs)


@pytest.mark.parametrize("change", ["missing-member", "label", "group"])
def test_larger_collection_cannot_change_frozen_55_members(collections, tmp_path, change):
    records = copy.deepcopy(collections["synthetic_records"])
    if change == "missing-member":
        records[0] = _records([101])[0]
    elif change == "label":
        records[0]["boxes"][0][0] += 1
    else:
        records[0]["captureGroup"] = "changed-frozen-group"
    inputs = _inputs(collections, 100)
    inputs["synthetic_100"] = _prepare(tmp_path / "changed-100", records, kind="synthetic", split="train")
    with pytest.raises(DatasetError, match="every frozen 55-image member|annotation or group changed"):
        finetune.plan_finetuning(**inputs)


@pytest.mark.parametrize("overlap", ["image", "group"])
def test_synthetic_training_and_validation_are_isolated(collections, tmp_path, overlap):
    records = copy.deepcopy(collections["validation_records"])
    if overlap == "image":
        records[0] = _records([0], split="val")[0]
    else:
        records[0]["captureGroup"] = collections["synthetic_records"][0]["captureGroup"]
    inputs = _inputs(collections)
    inputs["validation"] = _prepare(tmp_path / "overlap", records, kind="synthetic", split="val")
    with pytest.raises(DatasetError, match="overlap in id|overlap in captureGroup"):
        finetune.plan_finetuning(**inputs)


@pytest.mark.parametrize("count", [49, 51])
def test_default_synthetic_validation_count_is_exact(collections, tmp_path, count):
    inputs = _inputs(collections, config=False)
    inputs["validation"] = _prepare(
        tmp_path / "wrong-val-count", _records(list(range(150, 150 + count)), split="val"),
        kind="synthetic", split="val",
    )
    with pytest.raises(DatasetError, match="Expected exactly 50 approved synthetic images"):
        finetune.plan_finetuning(**inputs)


def test_explicit_real_validation_keeps_the_previous_workflow(collections, tmp_path):
    inputs = _inputs(collections)
    inputs["validation"] = _prepare(
        tmp_path / "real-validation", _records([200, 201], split="val"), kind="real", split="val"
    )
    with pytest.raises(DatasetError, match="Expected a synthetic val collection"):
        finetune.plan_finetuning(**inputs)
    plan = finetune.plan_finetuning(**inputs, validation_kind="real")
    assert plan["validation_source_kind"] == "real"
    assert plan["validation_image_count"] == 2
    assert plan["config"]["validation"]["source_kind"] == "real"
    assert plan["config"]["validation"]["image_count"] is None
    assert plan["provenance"]["validation_source_kind"] == "real"
    assert finetune._combined_audit(plan)["source_kind"] == "synthetic-train-real-validation"
    finetune._verify_frozen_inputs(plan)


def test_sf55_checks_validation_against_supplied_future_100_collection(collections, tmp_path):
    records = copy.deepcopy(collections["validation_records"])
    # The reused image is in the additional45, outside SF55 itself.
    records[0] = _records([99], split="val")[0]
    inputs = _inputs(collections)
    inputs["synthetic_100"] = collections["synthetic_100"]
    inputs["validation"] = _prepare(
        tmp_path / "extension-overlap", records, kind="synthetic", split="val"
    )
    with pytest.raises(DatasetError, match="overlap in id"):
        finetune.plan_finetuning(**inputs)


def test_hash_overlap_is_checked_even_when_ids_and_groups_differ():
    train = {"source_kind": "synthetic", "records": [
        {"id": "a", "image_sha256": "same-content", "captureGroup": "train-group"}
    ]}
    val = {"source_kind": "synthetic", "records": [
        {"id": "b", "image_sha256": "same-content", "captureGroup": "val-group"}
    ]}
    with pytest.raises(DatasetError, match="overlap in image_sha256"):
        finetune._check_isolation(train, val)


def test_validation_collection_change_breaks_shared_comparison_fingerprint(collections, tmp_path):
    original = finetune.plan_finetuning(**_inputs(collections))
    records = copy.deepcopy(collections["validation_records"])
    records[0] = _records([190], split="val")[0]
    inputs = _inputs(collections, 100)
    inputs["validation"] = _prepare(
        tmp_path / "different-val", records, kind="synthetic", split="val"
    )
    changed = finetune.plan_finetuning(**inputs)
    assert original["provenance"]["validation_fingerprint"] != changed["provenance"]["validation_fingerprint"]
    assert original["provenance"]["comparison_fingerprint"] != changed["provenance"]["comparison_fingerprint"]


def test_cli_real_validation_option_is_explicit(collections, tmp_path, capsys):
    validation = _prepare(
        tmp_path / "real-val-cli", _records([200, 201], split="val"), kind="real", split="val"
    )
    arguments = ["plan", "--collection-size", "55", "--synthetic-55",
                 str(collections["synthetic_55"]), "--checkpoint", str(collections["checkpoint"]),
                 "--validation", str(validation), "--validation-kind", "real"]
    assert finetune.main(arguments) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["validation_source_kind"] == "real"
    assert report["validation_image_count"] == 2


def test_wrong_baseline_bytes_are_refused_before_creating_run(collections, tmp_path, monkeypatch):
    inputs = _inputs(collections)
    bad = tmp_path / "wrong.pt"
    bad.write_bytes(b"another checkpoint must not override saved B0 identity")
    inputs["checkpoint"] = bad
    monkeypatch.setattr(baseline, "_load_torch", lambda: pytest.fail("Loaded Torch before checksum audit"))
    output = tmp_path / "not-created"
    with pytest.raises(ValueError, match="saved baseline-20261006 SHA-256"):
        finetune.train_finetuning(**inputs, output=output)
    assert not output.exists()


def test_sf100_requires_frozen_subset_input(collections):
    inputs = _inputs(collections, 100)
    del inputs["synthetic_100"]
    with pytest.raises(ValueError, match="SF100 also requires"):
        finetune.plan_finetuning(**inputs)


def test_both_runs_load_new_baseline_snapshots_and_match_update_budget(collections, tmp_path, fake_environment):
    backend = _backend()
    reports = [finetune.train_finetuning(
        **_inputs(collections, size), output=tmp_path / "runs", torch_module=hardware(mps=True),
        model_factory=backend.model_factory, trainer_factory=backend.trainer_factory,
    ) for size in (55, 100)]
    assert len(backend.instances) == 4
    assert backend.instances[0] is not backend.instances[2]
    assert backend.instances[0].loaded_bytes == backend.instances[2].loaded_bytes == collections["checkpoint"].read_bytes()
    assert backend.instances[0].ckpt_path != backend.instances[2].ckpt_path
    assert reports[0]["provenance"]["comparison_fingerprint"] == reports[1]["provenance"]["comparison_fingerprint"]
    for report, arguments, validation in zip(reports, backend.training, backend.validation):
        assert report["status"] == "complete" and report["fresh_optimiser"] is True
        assert report["starting_checkpoint_sha256"] == finetune.BASELINE_SHA256
        assert report["sampling"]["observed_optimizer_updates"] == 6
        assert report["sampling"]["observed_draws"] == 48
        assert arguments["resume"] is False and arguments["pretrained"] is True
        assert arguments["batch"] == arguments["nbs"] == 8
        assert arguments["patience"] == arguments["warmup_epochs"] == 0
        assert arguments["amp"] is False and arguments["compile"] is False
        assert arguments["time"] is None and arguments["workers"] == 0
        assert arguments["device"] == "mps" and arguments["close_mosaic"] == 0
        run = Path(report["run_dir"])
        assert (run / "input-baseline.pt").read_bytes() == collections["checkpoint"].read_bytes()
        assert Path(report["best_checkpoint"]).is_file() and Path(report["last_checkpoint"]).is_file()
        assert json.loads((run / "run.json").read_text()) == report
        assert (run / "sampling-exposure.json").is_file()
        data = yaml.safe_load(Path(arguments["data"]).read_text())
        assert set(data) == {"names", "train", "val"}
        training_paths = Path(data["train"]).read_text().splitlines()
        validation_paths = Path(data["val"]).read_text().splitlines()
        assert len(training_paths) == report["collection_size"] and len(validation_paths) == 50
        assert all("/train/" in Path(path).as_posix() for path in training_paths)
        assert all("/val/" in Path(path).as_posix() for path in validation_paths)
        assert not set(training_paths) & set(validation_paths)
        assert validation["split"] == "val" and validation["data"] == arguments["data"]
        assert report["validation"]["metrics"]["map50"] == 0.7
        assert report["validation"]["source_kind"] == "synthetic"
        assert report["validation"]["image_count"] == 50
        assert report["validation_source_kind"] == "synthetic"
        assert report["validation_image_count"] == 50
        assert json.loads((run / "validation.json").read_text()) == report["validation"]
        audit = json.loads((run / "dataset-audit.json").read_text())
        assert audit["source_kind"] == "synthetic-train-synthetic-validation"
        assert audit["validation_source_kind"] == "synthetic"
        assert audit["validation_image_count"] == 50
        assert report["test_split_used"] is False


@pytest.mark.parametrize("mode", ["missing-updates", "extra-updates", "missing-draws", "extra-draws",
                                 "missing-best", "missing-last", "exception"])
def test_training_failure_retains_evidence_and_never_reports_complete(
    collections, tmp_path, fake_environment, mode,
):
    backend = _backend(mode=mode)
    output = tmp_path / "failed-runs"
    with pytest.raises(RuntimeError):
        finetune.train_finetuning(**_inputs(collections), output=output, torch_module=hardware(),
                                 model_factory=backend.model_factory,
                                 trainer_factory=backend.trainer_factory)
    run = next(output.iterdir())
    report = json.loads((run / "run.json").read_text())
    assert report["status"] == "failed"
    assert report["sampling"]["planned_optimizer_updates"] == 6
    assert "RuntimeError" in report["error"]
    assert report["ended_at"]
    assert (run / "input-baseline.pt").read_bytes() == collections["checkpoint"].read_bytes()
    evidence = json.loads((run / "sampling-exposure.json").read_text())
    assert evidence["sampling"] == report["sampling"]
    assert sum(evidence["successful_update_image_draws"].values()) == report["sampling"]["observed_draws"]
    assert backend.validation == []


@pytest.mark.parametrize("which", ["synthetic_55", "validation"])
def test_changed_review_records_during_training_prevent_completion(
    collections, tmp_path, fake_environment, which,
):
    backend = _backend()
    review_file = collections[which].parent / "reviews.csv"
    frozen_reviews = review_file.read_bytes()

    class ChangedReviewModel(backend.model_factory):
        def train(self, **arguments):
            super().train(**arguments)
            review_file.write_bytes(frozen_reviews.replace(b"Sarah", b"Nora"))

    output = tmp_path / "changed-review-run"
    try:
        with pytest.raises(DatasetError, match="review records changed during training"):
            finetune.train_finetuning(
                **_inputs(collections), output=output, torch_module=hardware(),
                model_factory=ChangedReviewModel, trainer_factory=backend.trainer_factory,
            )
        run = next(output.iterdir())
        report = json.loads((run / "run.json").read_text())
        assert report["status"] == "failed" and "completed_at" not in report
        assert report["sampling"]["observed_optimizer_updates"] == 6
        assert report["sampling"]["observed_draws"] == 48
        assert (run / "sampling-exposure.json").is_file()
        assert (run / "train/weights/best.pt").is_file()
        assert (run / "validation.json").is_file()
    finally:
        review_file.write_bytes(frozen_reviews)


@pytest.mark.parametrize("command", ["plan", "train"])
@pytest.mark.parametrize("size", [55, 100])
def test_cli_dispatches_plan_and_train_with_fake_backend(
    collections, tmp_path, monkeypatch, fake_environment, capsys, command, size,
):
    backend = _backend()
    original_train = finetune.train_finetuning

    def injected_train(**arguments):
        return original_train(**arguments, torch_module=hardware(),
                              model_factory=backend.model_factory,
                              trainer_factory=backend.trainer_factory)

    monkeypatch.setattr(finetune, "train_finetuning", injected_train)
    arguments = [command, "--collection-size", str(size)]
    for key, value in _inputs(collections, size).items():
        if key != "collection_size":
            arguments.extend([f"--{key.replace('_', '-')}", str(value)])
    if command == "train":
        arguments.extend(["--output", str(tmp_path / "cli-runs"), "--device", "cpu"])
    assert finetune.main(arguments) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["collection_size"] == size
    assert result["status"] == ("planned" if command == "plan" else "complete")
    assert len(backend.training) == (1 if command == "train" else 0)


def test_cli_returns_failure_for_unaudited_inputs_without_model_loading(collections, tmp_path, capsys):
    wrong = tmp_path / "untrusted.pt"
    wrong.write_bytes(b"wrong model")
    assert finetune.main([
        "plan", "--collection-size", "55", "--synthetic-55", str(collections["synthetic_55"]),
        "--validation", str(collections["validation"]), "--checkpoint", str(wrong),
    ]) == 1
    captured = capsys.readouterr()
    assert captured.out == "" and "saved baseline-20261006 SHA-256" in captured.err
