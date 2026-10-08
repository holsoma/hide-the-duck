"""Publish selected reviewed training photographs without camera or annotation metadata."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
from collections import Counter
from pathlib import Path, PurePosixPath

import yaml
from PIL import Image, ImageOps

from hide_duck.data.dataset import validate_dataset

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "app" / "site" / "assets"
RUN_URL = (
    "https://wandb.ai/monkeyyey-singapore-institute-of-technology/"
    "hide-the-duck/runs/y9c7q3bn"
)
# Keep the first nine IDs stable for existing detector preset links. The expanded
# selection was visually checked against all 45 reviewed training photographs.
SELECTIONS = (
    ("b236b49c", "clear-view", "Unobscured", "A clear view of the duck on a grey shelf."),
    ("39edbd03", "leaf-occlusion", "Partial occlusion", "Leaves cover part of the duck."),
    ("d02f189f", "fabric-occlusion", "Partial occlusion", "Dark fabric covers part of the duck."),
    ("a9e0b86b", "partition-occlusion", "Heavy occlusion", "A partition hides most of the duck."),
    ("c50ea577", "dense-leaves", "Heavy occlusion", "Dense leaves hide most of the duck."),
    ("b9b352d6", "arcade-clutter", "Clutter and distractors", "The duck sits beside an arcade control and colourful graphics."),
    ("aba3c0f6", "small-target", "Small target", "The duck occupies a small part of an arcade scene."),
    ("aead06c8", "rear-view", "Unusual viewpoint", "The duck is photographed from behind."),
    ("b7b07a7f", "outdoor-clear-view", "Unobscured", "The duck sits on a red fire hydrant outdoors."),
    ("008626c7", "stone-floor", "Unusual viewpoint", "The duck is seen from above on a stone floor."),
    ("0fc8a783", "display-shelf", "Unobscured", "The duck sits on a round wooden shelf inside a dark display."),
    ("2cf7ff71", "payment-terminal", "Unusual viewpoint", "The duck is seen from above beside a payment terminal."),
    ("2e1c0166", "hanging-tags", "Clutter and distractors", "The duck sits among hanging wooden tags."),
    ("345f0de7", "yellow-warning-strip", "Unusual viewpoint", "The duck is seen from above on a yellow warning strip."),
    ("4ca1bdc4", "payment-screen", "Unobscured", "The duck sits above a payment screen."),
    ("59ccd7d9", "laptop-occlusion", "Partial occlusion", "The edge of a laptop screen hides part of the duck."),
    ("612a7f3d", "blue-recess", "Small target", "A small duck sits inside a blue recessed shelf."),
    ("7817a897", "caution-sign", "Clutter and distractors", "The duck sits in the handle opening of a yellow caution sign."),
    ("86ff1b6d", "cartoon-toys", "Clutter and distractors", "The duck sits among brightly coloured cartoon toys."),
    ("8bd19dd8", "garden-leaves", "Partial occlusion", "Green leaves cover part of the duck in a garden bed."),
    ("a0ba5bcd", "yellow-cylinder", "Unusual viewpoint", "The duck is seen from above on a round yellow surface."),
    ("a4cbd210", "red-dustpan", "Clutter and distractors", "The duck sits beside a red dustpan and dark bags."),
    ("a50ab4b9", "overhead-light", "Unusual viewpoint", "The duck sits above a bright light between dark panels."),
    ("a72180b1", "arcade-lane", "Unobscured", "The duck sits at the end of an arcade lane against a blue wall."),
    ("ab0b748d", "shelf-gap", "Partial occlusion", "A shelf edge hides part of a close view of the duck."),
    ("b2a307c6", "blue-game-panel", "Unusual viewpoint", "The duck is seen from above beside yellow strips on a blue game panel."),
    ("b4ebb9bf", "coin-changer", "Unobscured", "The duck sits beside the opening of a blue coin-changing machine."),
    ("c2080d2e", "desk-frame", "Partial occlusion", "A white desk frame hides part of the duck."),
    ("cbe4f76d", "glass-cylinder", "Clutter and distractors", "The duck is seen through a clear glass cylinder."),
    ("d2ba11fa", "toy-display", "Small target", "The duck occupies a small part of a crowded toy display."),
    ("d4db4e55", "hanging-display", "Small target", "A small duck sits below a display of hanging tags."),
    ("d75f4951", "leaves-from-above", "Partial occlusion", "Leaves partly cover the duck in a close view from above."),
    ("de83c034", "folded-fabric", "Partial occlusion", "Folded dark fabric covers the upper part of the duck."),
    ("e2240244", "menu-board", "Unusual viewpoint", "The duck is seen from above against a printed food menu."),
    ("ea3955ca", "arcade-ledge", "Unobscured", "The duck sits on a narrow ledge above an arcade game."),
    ("fa1c72bc", "knitted-hat", "Unusual viewpoint", "The duck sits on a knitted yellow hat among cartoon toys."),
)
MATRIX = (
    ("Unobscured", "The target is fully visible.", "unobscured", False),
    ("Partial occlusion", "An object covers part of a recognisable duck.", "partial-occlusion", False),
    ("Heavy occlusion", "Most of the duck is covered, but its identity remains clear.", "heavy-occlusion", False),
    ("No duck / negative", "An independently reviewed photograph has no approved target.", "no-duck", False),
    ("Clutter / distractors", "An additional scene tag; may overlap visibility conditions.", "clutter", True),
    ("Small target", "An additional size tag recorded during annotation.", "small-target", True),
    ("Unusual viewpoint", "An additional viewpoint tag recorded during annotation.", "unusual-viewpoint", True),
)


def read_json(path: Path) -> dict:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise TypeError(f"Expected a JSON object: {path.name}")
    return value


def image_path(folder: Path, relative: str) -> Path:
    if (not isinstance(relative, str) or "\\" in relative or ":" in relative
            or relative.startswith("/")
            or any(part in {"", ".", ".."} for part in relative.split("/"))):
        raise ValueError("An image path must remain inside its annotation export.")
    path = (folder / PurePosixPath(relative)).resolve()
    if not path.is_relative_to(folder.resolve()) or not path.is_file():
        raise ValueError("A selected image is missing or resolves outside its annotation export.")
    return path


def baseline_metadata(manifest: dict, audit: dict, config: dict) -> dict:
    """Keep verified dataset coverage separate from the selected run's missing results."""
    counts = {split: audit["counts"][split] for split in ("train", "val")}
    training = config["training"]
    return {
        "schema_version": 1,
        "title": "First real-image baseline",
        "dataset": {
            "images": sum(counts[split]["images"] for split in counts),
            "annotation_imports": len(manifest["source_exports"]),
            "source_import_images": [item["images"] for item in manifest["source_exports"]],
            "counts": counts,
            "conditions": {split: audit["conditions"][split] for split in counts},
            "review_status": "approved",
            "dataset_fingerprint": audit["dataset_fingerprint"],
        },
        "model": {
            "architecture": "YOLO11n",
            "starting_checkpoint": "yolo11n.pt",
            "class_names": {"0": "duck"},
            "description": "A pretrained Ultralytics YOLO11n detector is fine-tuned to locate one class: rubber duck.",
            "evidence": "Repository configuration and detector source; selected run settings await export.",
            "stages": [
                {"name": "Image input", "description": "Resize and pad the photograph to the configured input size."},
                {"name": "Feature extraction", "description": "Convolution and C3k2 blocks learn visual features. SPPF pooling and C2PSA attention combine context."},
                {"name": "Feature combination", "description": "Upsampling and concatenation combine fine and coarse image features."},
                {"name": "Duck detection", "description": "Three detection scales, at strides 8, 16 and 32, predict duck boxes and confidence scores. Overlapping predictions are filtered."},
            ],
        },
        "configured_training": {
            "epochs": training["epochs"], "patience": training["patience"],
            "batch_size": training["batch_size"], "image_size": config["model"]["image_size"],
            "optimiser": training["optimiser"], "learning_rate": training["learning_rate"],
            "seed": config["experiment"]["seed"],
            "settings_verified_for_published_run": False,
        },
        "run": {
            "id": "y9c7q3bn", "url": RUN_URL, "metrics_status": "awaiting_export",
            "report_embed_url": "",
            "note": "Measured settings and results await export from the selected run. Repository defaults do not confirm completed epochs.",
        },
    }


def export_collection(
    labels: Path, dataset: Path, output: Path = DEFAULT_OUTPUT, *,
    config: Path = ROOT / "configs" / "baseline.yaml", selections: tuple = SELECTIONS,
    max_edge: int = 1200,
) -> Path:
    """Validate provenance and review, then write only curated image derivatives and facts."""
    labels, dataset, output = labels.resolve(), dataset.resolve(), output.resolve()
    if not isinstance(max_edge, int) or isinstance(max_edge, bool) or max_edge < 64:
        raise ValueError("The maximum image edge must be an integer of at least 64 pixels.")
    if output.is_relative_to(labels) or output.is_relative_to(dataset):
        raise ValueError("Public assets must be separate from the input directories.")
    audit = validate_dataset(dataset / "data.yaml", require_review=True, require_real=True)
    prepared = read_json(dataset / "dataset-manifest.json")
    by_id = {record["id"]: record for record in prepared["records"]}
    sources = {}
    for manifest_path in sorted(labels.glob("*/annotations.json")):
        if not manifest_path.resolve().is_relative_to(labels):
            raise ValueError("An annotation export resolves outside the source directory.")
        original = read_json(manifest_path)
        if original.get("format") != "hide-the-duck-annotations":
            raise ValueError("Only browser annotation exports can supply gallery photographs.")
        for record in original["records"]:
            if record["id"] in sources:
                raise ValueError("The source exports contain a duplicate image.")
            sources[record["id"]] = (manifest_path.parent, record)
    if set(sources) != set(by_id):
        raise ValueError("The annotation exports do not match the reviewed dataset.")
    settings = yaml.safe_load(config.read_text(encoding="utf-8"))
    if settings["model"]["architecture"] != "yolo11n":
        raise ValueError("This baseline description requires the configured YOLO11n detector.")
    gallery, copies, filenames = [], [], set()
    for index, (prefix, filename, condition, description) in enumerate(selections, 1):
        public_names = {filename + ".jpg", filename + "-thumb.jpg"}
        if (not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", filename)
                or public_names.intersection(filenames)):
            raise ValueError("Every public image needs a unique plain filename.")
        filenames.update(public_names)
        matches = [image_id for image_id in by_id if image_id.startswith(prefix)]
        if len(matches) != 1:
            raise ValueError("Every gallery selection must identify exactly one reviewed image.")
        record = by_id[matches[0]]
        if record["split"] != "train":
            raise ValueError("The training gallery may publish only training photographs.")
        folder, original = sources[record["id"]]
        source = image_path(folder, original["imagePath"])
        payload = source.read_bytes()
        if hashlib.sha256(payload).hexdigest() != record["image_sha256"]:
            raise ValueError("A source photograph differs from the reviewed image.")
        with Image.open(io.BytesIO(payload)) as raw:
            photograph = ImageOps.exif_transpose(raw).convert("RGB")
            photograph.thumbnail((max_edge, max_edge), Image.Resampling.LANCZOS)
            # A fresh image drops EXIF, GPS, comments, XMP and colour-profile metadata.
            clean = Image.new("RGB", photograph.size)
            clean.paste(photograph)
            encoded = io.BytesIO()
            clean.save(encoded, format="JPEG", quality=86, optimize=True, progressive=True)
            thumbnail = clean.copy()
            thumbnail.thumbnail((480, 480), Image.Resampling.LANCZOS)
            preview = io.BytesIO()
            thumbnail.save(preview, format="JPEG", quality=80, optimize=True, progressive=True)
        width, height = clean.size
        boxes = [[round(box[0] * width / record["width"], 2),
                  round(box[1] * height / record["height"], 2),
                  round(box[2] * width / record["width"], 2),
                  round(box[3] * height / record["height"], 2)] for box in record["boxes"]]
        gallery.append({
            "id": f"real-{index:02}", "condition": condition, "description": description,
            "image": f"assets/gallery/{filename}.jpg", "split": "train",
            "thumbnail": f"assets/gallery/{filename}-thumb.jpg",
            "reviewStatus": "approved", "width": width, "height": height, "boxes": boxes,
            "label": f"{condition} / training photograph",
        })
        copies.append((filename + ".jpg", encoded.getvalue()))
        copies.append((filename + "-thumb.jpg", preview.getvalue()))
    matrix = []
    for title, rule, key, tagged in MATRIX:
        counts = {}
        for public_split, split in (("train", "train"), ("validation", "val")):
            if tagged:
                tags = {"clutter", "distractors"} if key == "clutter" else {key}
                counts[public_split] = sum(
                    record["split"] == split and bool(tags.intersection(record["tags"]))
                    for record in by_id.values()
                )
            else:
                conditions = Counter(record["condition"] for record in by_id.values()
                                     if record["split"] == split)
                counts[public_split] = conditions.get(key, 0)
        counts["test"] = None
        matrix.append({"condition": title, "rule": rule, "counts": counts})
    collection = {
        "schema_version": 1, "status": "reviewed_pilot", "gallery": gallery, "matrix": matrix,
        "dataset": {"images": len(by_id), "annotation_imports": len(prepared["source_exports"]),
                    "train": audit["counts"]["train"]["images"],
                    "validation": audit["counts"]["val"]["images"], "review_status": "approved"},
        "preset_note": "These presets are known training images. They demonstrate inference and do not measure performance on unseen photographs.",
    }
    baseline = baseline_metadata(prepared, audit, settings)
    # Validate and encode everything before updating existing public assets.
    targets = [output / "gallery" / filename for filename, _ in copies]
    targets += [output / "collection.json", output / "training" / "baseline.json"]
    if any(not target.resolve().is_relative_to(output) for target in targets):
        raise ValueError("A public output path resolves outside the asset directory.")
    for target, (_, payload) in zip(targets, copies):
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
    for filename, value in (("collection.json", collection), ("training/baseline.json", baseline)):
        target = output / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return output / "collection.json"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--labels", type=Path, default=ROOT / "labels")
    parser.add_argument("--dataset", type=Path, default=ROOT / "data" / "real-pilot-55")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--config", type=Path, default=ROOT / "configs" / "baseline.yaml")
    args = parser.parse_args()
    try:
        result = export_collection(args.labels, args.dataset, args.output, config=args.config)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(2, f"Cannot export the training gallery: {error}\n")
    print(f"Public training gallery: {result}")


if __name__ == "__main__":
    main()
