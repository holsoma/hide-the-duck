"""Expose a fixed set of uploaded generator trials without their private paths."""

from __future__ import annotations

import json
import math
import re
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

BATCHES = {
    "llamagen-xl-stage2-512": ("llamagen512", "LlamaGen 512 px / original prompts"),
    "llamagen-xl-stage2-512-prompt-v2": ("llamagen512", "LlamaGen 512 px / prompt revision 2"),
    "sdxl-ip-adapter-feasibility": ("sdxl", "SDXL / original recorded attempt"),
    "sdxl-ip-adapter-feasibility-retry1": ("sdxl", "SDXL / retry 1"),
    "sdxl-ip-adapter-feasibility-retry2": ("sdxl", "SDXL / retry 2"),
}
SETTING_FIELDS = (
    "image_size",
    "downsample_size",
    "latent_size",
    "gpt_block_size",
    "generated_image_tokens",
    "vq_decoder_shape_per_image",
    "vq_codebook_size",
    "vq_codebook_embed_dim",
    "vq_model",
    "gpt_model",
    "gpt_type",
    "class_token_num",
    "text_encoder_max_length",
    "cfg_scale",
    "temperature",
    "top_k",
    "top_p",
    "sample_logits",
    "left_padding",
    "precision_policy",
    "precision",
    "width",
    "height",
    "steps",
    "guidance_scale",
    "ip_adapter_scale",
    "dtype",
    "batch_size",
)
METADATA_FIELDS = (
    "generator",
    "model",
    "device_requested",
    "device_used",
    "prompt_file_sha256",
    "reference_source_id",
    "reference_sha256",
    "adapter",
    "adapter_weight_sha256",
    "python",
    "platform",
    "torch_version",
    "torchvision_version",
    "transformers_version",
    "huggingface_hub_version",
    "accelerate_version",
    "sentencepiece_version",
    "run_started_utc",
    "run_finished_utc",
    "started_utc",
    "ended_utc",
)
HARD_CASES = {
    "partial-occlusion": "partial occlusion",
    "small-clutter": "small target in clutter",
    "distant-target": "small distant target",
    "unusual-viewpoint": "unusual viewpoint",
    "duck-like-distractor": "duck-like distractor",
}
IMAGE_FILENAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\.png\Z", re.ASCII)


def public_value(value: Any) -> Any:
    """Keep simple recorded values; omit absolute paths and unsupported objects."""
    if isinstance(value, str):
        if PurePosixPath(value).is_absolute() or PureWindowsPath(value).is_absolute():
            return None
        if value.startswith("\\"):
            return None
        return value
    if value is None or isinstance(value, (bool, int)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, list):
        return [public_value(item) for item in value]
    return None


def filename(value: Any) -> str | None:
    if not isinstance(value, str) or not value:
        return None
    return PureWindowsPath(value).name or None


def batch_file(root: Path, batch_id: str, name: str) -> Path | None:
    """Resolve files only within a fixed batch, rejecting traversal and symlinks out."""
    if batch_id not in BATCHES:
        return None
    if name != "manifest.json" and not IMAGE_FILENAME.fullmatch(name):
        return None
    root = root.resolve()
    try:
        generator_root = (root / "outputs" / "generator").resolve()
        generator_root.relative_to(root)
        batch_root = (generator_root / batch_id).resolve()
        batch_root.relative_to(generator_root)
        candidate = (batch_root / name).resolve()
        candidate.relative_to(batch_root)
    except (OSError, RuntimeError, ValueError):
        return None
    return candidate if candidate.is_file() else None


def read_manifest(root: Path, batch_id: str) -> tuple[dict[str, Any] | None, str]:
    source = batch_file(root, batch_id, "manifest.json")
    if source is None:
        return None, "missing"
    try:
        value = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None, "invalid"
    if not isinstance(value, dict) or not isinstance(value.get("records"), list):
        return None, "invalid"
    return value, "available"


def published_batch_file(root: Path, batch_id: str, name: str) -> Path | None:
    """Resolve only fixed public batch summaries and filename-safe PNG assets."""
    if batch_id not in BATCHES:
        return None
    if name != "manifest.json" and not IMAGE_FILENAME.fullmatch(name):
        return None
    root = root.resolve()
    try:
        site = (root / "app" / "site").resolve()
        site.relative_to(root)
        batch_root = (site / "evidence" / "generation" / batch_id).resolve()
        batch_root.relative_to(site)
        candidate = (batch_root / name).resolve()
        candidate.relative_to(batch_root)
    except (OSError, RuntimeError, ValueError):
        return None
    return candidate if candidate.is_file() else None


def read_public_batch(root: Path, batch_id: str) -> dict[str, Any] | None:
    """Read the tracked, already-sanitised public snapshot for a known batch."""
    source = published_batch_file(root, batch_id, "manifest.json")
    if source is None:
        return None
    try:
        value = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    if (
        not isinstance(value, dict)
        or value.get("id") != batch_id
        or value.get("manifest_url") != f"evidence/generation/{batch_id}/manifest.json"
        or not isinstance(value.get("records"), list)
    ):
        return None
    records = []
    images = set()
    for record in value["records"]:
        if not isinstance(record, dict):
            return None
        record = record.copy()
        url = record.get("image_url")
        if url is not None:
            if not isinstance(url, str):
                return None
            name = url.rsplit("/", 1)[-1]
            if (
                not IMAGE_FILENAME.fullmatch(name)
                or url != f"evidence/generation/{batch_id}/{name}"
            ):
                return None
            record["available"] = bool(
                record.get("available") and published_batch_file(root, batch_id, name)
            )
            if record["available"]:
                images.add(name)
        else:
            record["available"] = False
        records.append(record)
    value["records"] = records
    value["image_count"] = len(images)
    value["record_count"] = len(records)
    return value


def public_metadata(manifest: dict[str, Any]) -> dict[str, Any]:
    metadata = {key: public_value(manifest[key]) for key in METADATA_FIELDS if key in manifest}
    checkpoint = manifest.get("checkpoint")
    if isinstance(checkpoint, dict):
        metadata["checkpoint"] = filename(checkpoint.get("filename") or checkpoint.get("path"))
        for source_key in ("repository", "sha256"):
            if source_key in checkpoint:
                metadata[f"checkpoint_{source_key}"] = public_value(checkpoint[source_key])
    elif checkpoint is not None:
        metadata["checkpoint"] = filename(checkpoint)
    tokenizer = manifest.get("tokenizer_checkpoint")
    if isinstance(tokenizer, dict):
        metadata["tokenizer_checkpoint"] = filename(
            tokenizer.get("filename") or tokenizer.get("path")
        )
    encoder = manifest.get("text_encoder")
    if isinstance(encoder, dict):
        metadata["text_encoder"] = public_value(encoder.get("repository"))
    elif encoder is not None:
        metadata["text_encoder"] = public_value(encoder)
    if "adapter_weight" in manifest:
        metadata["adapter_weight"] = filename(manifest["adapter_weight"])
    revisions = {
        name: public_value(manifest[key])
        for name, key in (("model", "model_revision"), ("adapter", "adapter_revision"))
        if key in manifest
    }
    upstream = manifest.get("upstream_code_revision")
    if isinstance(upstream, dict):
        revisions["upstream"] = {
            key: public_value(upstream[key])
            for key in ("commit", "working_tree_dirty")
            if key in upstream
        }
    if revisions:
        metadata["revisions"] = revisions
    versions = manifest.get("versions")
    if isinstance(versions, dict):
        metadata["versions"] = {
            key: public_value(versions[key])
            for key in ("torch", "diffusers", "transformers", "huggingface-hub", "Pillow")
            if key in versions
        }
    return metadata


def record_filename(record: dict[str, Any]) -> str | None:
    if "file" in record:
        name = record["file"]
        return name if isinstance(name, str) and IMAGE_FILENAME.fullmatch(name) else None
    # Foreign absolute output paths identify a basename in this uploaded batch only.
    name = filename(record.get("output_path"))
    return name if name and IMAGE_FILENAME.fullmatch(name) else None


def public_batch(root: Path, batch_id: str) -> dict[str, Any] | None:
    if batch_id not in BATCHES:
        return None
    family, title = BATCHES[batch_id]
    manifest, availability = read_manifest(root, batch_id)
    if availability == "missing":
        published = read_public_batch(root, batch_id)
        if published is not None:
            return published
    manifest = manifest or {}
    status = public_value(manifest.get("status")) if availability == "available" else availability
    status = status if isinstance(status, str) else "not_recorded"
    source_records = manifest.get("records", [])
    records = []
    available_images = set()
    for index, record in enumerate(source_records):
        if not isinstance(record, dict):
            continue
        name = record_filename(record)
        available = bool(name and batch_file(root, batch_id, name))
        if available:
            available_images.add(name)
        record_id = public_value(record.get("id"))
        record_id = (
            record_id if isinstance(record_id, str) and record_id else f"candidate-{index:02d}"
        )
        records.append(
            {
                "id": record_id,
                "hard_case": public_value(record.get("hard_case")) or HARD_CASES.get(record_id),
                "prompt": public_value(record.get("prompt")),
                "seed": public_value(record.get("seed")),
                "generation_seconds": public_value(record.get("generation_seconds")),
                "available": available,
                "image_url": f"evidence/generation/{batch_id}/{name}" if name else None,
                "review_status": "pending",
            }
        )
    settings = manifest.get("settings")
    settings = settings if isinstance(settings, dict) else {}
    return {
        "id": batch_id,
        "family": family,
        "title": title,
        "manifest_status": status or "not_recorded",
        "manifest_url": f"evidence/generation/{batch_id}/manifest.json",
        "image_count": len(available_images),
        "record_count": len(source_records),
        "settings": {key: public_value(settings[key]) for key in SETTING_FIELDS if key in settings},
        "metadata": public_metadata(manifest),
        "records": records,
    }


def experiment_registry(root: Path) -> dict[str, Any]:
    return {"batches": [public_batch(root, batch_id) for batch_id in BATCHES]}


def generation_image(root: Path, batch_id: str, name: str) -> Path | None:
    """Serve only images named by a valid manifest in an allowlisted batch."""
    if batch_id not in BATCHES or not IMAGE_FILENAME.fullmatch(name):
        return None
    manifest, availability = read_manifest(root, batch_id)
    if manifest is None:
        if availability == "missing":
            published = read_public_batch(root, batch_id)
            if published is not None and any(
                record["available"]
                and record.get("image_url") == f"evidence/generation/{batch_id}/{name}"
                for record in published["records"]
            ):
                return published_batch_file(root, batch_id, name)
        return None
    if not any(
        isinstance(record, dict) and record_filename(record) == name
        for record in manifest["records"]
    ):
        return None
    return batch_file(root, batch_id, name)
