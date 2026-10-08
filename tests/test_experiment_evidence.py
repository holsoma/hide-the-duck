"""Check uploaded-trial metadata and file boundaries without loading a generator."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[1] / "app" / "experiment_evidence.py"
SPEC = importlib.util.spec_from_file_location("experiment_evidence", SOURCE)
assert SPEC is not None and SPEC.loader is not None
experiments = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(experiments)
BATCH_ID = "llamagen-xl-stage2-512"


@pytest.fixture
def generator_repository(tmp_path):
    batch = tmp_path / "outputs" / "generator" / BATCH_ID
    batch.mkdir(parents=True)
    (batch / "candidate.png").write_bytes(b"public image fixture")
    (batch / "unlisted.png").write_bytes(b"unlisted image")
    manifest = {
        "generator": "FoundationVision/LlamaGen",
        "checkpoint": {
            "path": "/Users/private/.cache/model.pt",
            "filename": "model.pt",
            "sha256": "recorded-checksum",
            "repository": "owner/model",
        },
        "upstream_checkout": "/Users/private/.cache/source",
        "upstream_code_revision": {
            "commit": "abc123",
            "working_tree_dirty": True,
            "path": "/private",
        },
        "device_used": "mps",
        "prompt_file": "/Users/private/prompts.json",
        "prompt_file_sha256": "prompt-checksum",
        "settings": {
            "image_size": 512,
            "cfg_scale": 7.5,
            "top_k": 1000,
            "unknown_path": "/private",
        },
        "records": [
            {
                "id": "partial-occlusion",
                "hard_case": "partial occlusion",
                "prompt": "A toy behind a mug",
                "seed": 7,
                "generation_seconds": 19.4,
                "output_path": "/Users/private/source/candidate.png",
                "review_status": "accepted",
            },
            {"id": "missing", "prompt": "An absent candidate", "seed": 8, "file": "absent.png"},
        ],
        "run_finished_utc": "2026-09-24T06:59:44+00:00",
    }
    (batch / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return tmp_path


def test_foreign_absolute_output_maps_only_to_local_basename(generator_repository):
    batch = experiments.public_batch(generator_repository, BATCH_ID)
    assert batch["image_count"] == 1
    assert batch["record_count"] == 2
    assert batch["manifest_status"] == "not_recorded"
    record = batch["records"][0]
    assert record["available"] is True
    assert record["image_url"] == f"evidence/generation/{BATCH_ID}/candidate.png"
    assert record["review_status"] == "pending"
    assert batch["records"][1]["available"] is False
    assert (
        experiments.generation_image(generator_repository, BATCH_ID, "candidate.png").name
        == "candidate.png"
    )


def test_public_manifest_omits_private_paths(generator_repository):
    batch = experiments.public_batch(generator_repository, BATCH_ID)
    serialised = json.dumps(batch)
    assert "/Users/" not in serialised
    assert "private" not in serialised
    assert "output_path" not in serialised
    assert "upstream_checkout" not in serialised
    assert 'prompt_file"' not in serialised
    assert batch["metadata"]["checkpoint"] == "model.pt"
    assert batch["metadata"]["checkpoint_sha256"] == "recorded-checksum"
    assert batch["metadata"]["revisions"]["upstream"] == {
        "commit": "abc123",
        "working_tree_dirty": True,
    }
    assert batch["settings"] == {"image_size": 512, "cfg_scale": 7.5, "top_k": 1000}


def test_empty_recorded_running_attempt_is_not_replaced(tmp_path):
    batch_id = "sdxl-ip-adapter-feasibility"
    batch = tmp_path / "outputs" / "generator" / batch_id
    batch.mkdir(parents=True)
    (batch / "manifest.json").write_text(
        json.dumps(
            {"status": "running", "records": [], "settings": {"steps": 30, "ip_adapter_scale": 0.6}}
        ),
        encoding="utf-8",
    )
    public = experiments.public_batch(tmp_path, batch_id)
    assert public["manifest_status"] == "running"
    assert public["image_count"] == public["record_count"] == 0
    assert public["records"] == []
    assert public["settings"]["ip_adapter_scale"] == 0.6


def test_registry_includes_missing_batches_without_claiming_images(generator_repository):
    registry = experiments.experiment_registry(generator_repository)
    assert len(registry["batches"]) == 5
    missing = registry["batches"][1]
    assert missing["manifest_status"] == "missing"
    assert missing["image_count"] == missing["record_count"] == 0
    assert missing["records"] == []


@pytest.mark.parametrize("contents", ["not JSON", "[]", '{"records": {}}'])
def test_corrupt_manifest_is_reported_as_invalid(generator_repository, contents):
    source = generator_repository / "outputs" / "generator" / BATCH_ID / "manifest.json"
    source.write_text(contents, encoding="utf-8")
    batch = experiments.public_batch(generator_repository, BATCH_ID)
    assert batch["manifest_status"] == "invalid"
    assert batch["records"] == []
    assert experiments.generation_image(generator_repository, BATCH_ID, "candidate.png") is None


@pytest.mark.parametrize(
    "batch_id,name",
    [
        ("../private", "candidate.png"),
        (BATCH_ID, "../candidate.png"),
        (BATCH_ID, "unlisted.png"),
        (BATCH_ID, "manifest.json"),
        (BATCH_ID, ".env"),
        (BATCH_ID, "candidate.png/../.env"),
    ],
)
def test_generation_route_is_limited_to_named_batch_images(generator_repository, batch_id, name):
    assert experiments.generation_image(generator_repository, batch_id, name) is None


def test_manifest_file_cannot_traverse_out_of_batch(generator_repository):
    source = generator_repository / "outputs" / "generator" / BATCH_ID / "manifest.json"
    source.write_text(
        json.dumps({"records": [{"id": "bad", "file": "../candidate.png"}]}), encoding="utf-8"
    )
    record = experiments.public_batch(generator_repository, BATCH_ID)["records"][0]
    assert record["available"] is False
    assert record["image_url"] is None


def test_windows_checkpoint_paths_are_reduced_to_filename(generator_repository):
    metadata = experiments.public_metadata(
        {"checkpoint": "C:\\Users\\private\\weights\\duck.pt", "model": "C:\\Users\\private\\model"}
    )
    assert metadata["checkpoint"] == "duck.pt"
    assert metadata["model"] is None
    assert "private" not in json.dumps(metadata)


@pytest.fixture
def published_repository(tmp_path):
    directory = tmp_path / "app" / "site" / "evidence" / "generation" / BATCH_ID
    directory.mkdir(parents=True)
    (directory / "candidate.png").write_bytes(b"already-public image")
    (directory / "unlisted.png").write_bytes(b"not named by public summary")
    summary = {
        "id": BATCH_ID,
        "family": "llamagen512",
        "title": "LlamaGen 512 px / original prompts",
        "manifest_status": "not_recorded",
        "manifest_url": f"evidence/generation/{BATCH_ID}/manifest.json",
        "image_count": 1,
        "record_count": 1,
        "settings": {"image_size": 512},
        "metadata": {"checkpoint": "model.pt", "prompt_file_sha256": "recorded-hash"},
        "records": [
            {
                "id": "partial-occlusion",
                "hard_case": "partial occlusion",
                "prompt": "A toy behind a mug",
                "seed": 7,
                "generation_seconds": 19.4,
                "available": True,
                "image_url": f"evidence/generation/{BATCH_ID}/candidate.png",
                "review_status": "pending",
            }
        ],
    }
    (directory / "manifest.json").write_text(json.dumps(summary), encoding="utf-8")
    return tmp_path, summary


def test_clean_checkout_uses_the_recorded_public_snapshot(published_repository):
    root, summary = published_repository
    assert not (root / "outputs").exists()
    assert experiments.public_batch(root, BATCH_ID) == summary
    assert experiments.generation_image(root, BATCH_ID, "candidate.png").read_bytes() == (
        b"already-public image"
    )
    assert experiments.generation_image(root, BATCH_ID, "unlisted.png") is None
    assert experiments.generation_image(root, BATCH_ID, "../candidate.png") is None
    assert experiments.generation_image(root, "../private", "candidate.png") is None


@pytest.mark.parametrize(
    "contents,status",
    [
        ("not JSON", "invalid"),
        ('{"status":"running","records":[]}', "running"),
    ],
)
def test_public_snapshot_does_not_replace_local_recorded_state(
    published_repository, contents, status
):
    root, _ = published_repository
    local = root / "outputs" / "generator" / BATCH_ID
    local.mkdir(parents=True)
    (local / "manifest.json").write_text(contents, encoding="utf-8")
    public = experiments.public_batch(root, BATCH_ID)
    assert public["manifest_status"] == status
    assert public["image_count"] == 0
    assert public["records"] == []
    assert experiments.generation_image(root, BATCH_ID, "candidate.png") is None


def test_public_snapshot_rejects_noncanonical_record_urls(published_repository):
    root, summary = published_repository
    summary["records"][0]["image_url"] = f"evidence/generation/{BATCH_ID}/../private.png"
    source = root / "app" / "site" / summary["manifest_url"]
    source.write_text(json.dumps(summary), encoding="utf-8")
    assert experiments.read_public_batch(root, BATCH_ID) is None
    assert experiments.public_batch(root, BATCH_ID)["manifest_status"] == "missing"
    assert experiments.generation_image(root, BATCH_ID, "candidate.png") is None
