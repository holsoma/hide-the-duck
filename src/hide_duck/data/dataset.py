"""Import browser annotations and audit a grouped, reviewed duck detection dataset."""

from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import io
import json
import math
import re
import stat
import sys
import tempfile
import time
import warnings
import zipfile
from collections import Counter
from collections.abc import Sequence
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

import yaml

SPLITS = ("train", "val", "test", "diagnostic")
MAX_RECORDS = 2000
MAX_IMAGE_BYTES = 16 * 1024 * 1024
MAX_MANIFEST_BYTES = 8 * 1024 * 1024
MAX_LABEL_BYTES = 64 * 1024
MAX_TOTAL_BYTES = 1024 * 1024 * 1024
MAX_PIXELS = 24_000_000
EXPORT_DOCUMENTS = {"annotations.json", "data.yaml", "README.txt", "SPLITS_REQUIRED.txt"}
PREPARED_DOCUMENTS = {"dataset-manifest.json", "reviews.csv"}
# Native training/validation/test may create these caches. Audits never read them
# and always verify the original images and labels against the frozen manifest.
GENERATED_CACHES = {f"labels/{split}.cache" for split in SPLITS}
CONDITIONS = {"unassigned", "unobscured", "partial-occlusion", "heavy-occlusion", "no-duck"}
TAGS = {"clutter", "small-target", "unusual-viewpoint", "distractors",
        "ordinary", "low-light", "head-occluded", "body-occluded", "multiple-ducks"}
CATEGORIES = ("unassigned", "ordinary", "low-light", "head-occluded", "body-occluded",
              "small-target", "clutter", "multiple-ducks", "negative")


def _collection_metadata(record: dict[str, Any]) -> None:
    """Validate optional collection fields without rewriting historical manifests."""
    category = record.get("primaryCategory", "unassigned")
    shot = record.get("shotNumber")
    plan = record.get("collectionPlan", "none")
    if (not isinstance(category, str) or category not in CATEGORIES
            or (shot is not None and (type(shot) is not int or not 1 <= shot <= 8))
            or not isinstance(plan, str) or plan not in {"none", "first-cycle-real"}):
        raise DatasetError("Invalid photo category, shot number or collection plan.")
    if category == "unassigned":
        return
    negative = record["annotationStatus"] == "negative"
    if negative != (category == "negative"):
        raise DatasetError("The primary photo category disagrees with the no-duck annotation.")
    if category == "ordinary" and record["condition"] != "unobscured":
        raise DatasetError("An ordinary photo must be unobscured.")
    if (category in {"head-occluded", "body-occluded"}
            and record["condition"] not in {"partial-occlusion", "heavy-occlusion"}):
        raise DatasetError("An obscured photo category needs partial or heavy occlusion.")
    if category == "multiple-ducks" and len(record["boxes"]) < 2:
        raise DatasetError("A multiple-duck photo needs at least two duck boxes.")


class DatasetError(ValueError):
    """An import or dataset audit failed without starting training."""


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical_hash(value: Any) -> str:
    return _sha(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
                .encode("utf-8"))


def _json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise DatasetError(f"Duplicate JSON field: {key}")
        result[key] = value
    return result


def _load_json(data: bytes, name: str) -> dict[str, Any]:
    try:
        result = json.loads(data.decode("utf-8"), object_pairs_hook=_json_object)
    except (UnicodeError, json.JSONDecodeError) as error:
        raise DatasetError(f"Invalid UTF-8 JSON in {name}: {error}") from error
    if not isinstance(result, dict):
        raise DatasetError(f"{name} must contain a JSON object.")
    return result


def _safe_name(name: str) -> str:
    parts = PurePosixPath(name).parts
    if (not name or "\\" in name or ":" in name or name.startswith("/")
            or not parts or any(part in {"", ".", ".."} for part in name.split("/"))):
        raise DatasetError(f"Unsafe dataset path: {name!r}")
    if str(PurePosixPath(name)) != name:
        raise DatasetError(f"Non-canonical dataset path: {name!r}")
    return name


def _size_limit(name: str) -> int:
    if name.startswith("images/diagnostic/") and name.endswith(".png"):
        return 32 * 1024 * 1024
    if name.endswith((".jpg", ".png")):
        return MAX_IMAGE_BYTES
    if name.startswith("labels/"):
        return MAX_LABEL_BYTES
    return MAX_MANIFEST_BYTES


class _ExportSource:
    """Inventory an export before reading payloads; never use ZipFile.extract."""

    def __init__(self, source: Path, *, prepared: bool = False) -> None:
        self.source = source.resolve()
        self.archive: zipfile.ZipFile | None = None
        self.paths: dict[str, Path | zipfile.ZipInfo] = {}
        if source.is_symlink():
            raise DatasetError("The source itself must not be a symbolic link.")
        if self.source.is_file():
            try:
                self.archive = zipfile.ZipFile(self.source)
            except (OSError, zipfile.BadZipFile) as error:
                raise DatasetError("Choose a browser annotation ZIP or exported directory.") from error
            try:
                for entry in self.archive.infolist():
                    name = _safe_name(entry.filename.rstrip("/") if entry.is_dir()
                                      else entry.filename)
                    mode = entry.external_attr >> 16
                    kind = stat.S_IFMT(mode)
                    if kind not in {0, stat.S_IFREG, stat.S_IFDIR}:
                        raise DatasetError(f"ZIP links and special files are forbidden: {name}")
                    if entry.flag_bits & 1:
                        raise DatasetError("Encrypted ZIP entries are unsupported.")
                    if entry.is_dir():
                        if name not in {"images", "labels", *[f"images/{s}" for s in SPLITS],
                                        *[f"labels/{s}" for s in SPLITS],
                                        "images/unassigned", "labels/unassigned"}:
                            raise DatasetError(f"Unexpected ZIP directory: {name}")
                        continue
                    if name in self.paths:
                        raise DatasetError(f"Duplicate ZIP entry: {name}")
                    if (entry.file_size > 1024 * 1024
                            and entry.file_size > max(1, entry.compress_size) * 200):
                        raise DatasetError(f"ZIP compression ratio is too large: {name}")
                    self.paths[name] = entry
                self._check_limits(prepared)
            except Exception:
                self.archive.close()
                raise
        elif self.source.is_dir():
            for path in self.source.rglob("*"):
                resolved = path.resolve()
                if path.is_symlink() or not resolved.is_relative_to(self.source):
                    raise DatasetError(f"Links outside the dataset are forbidden: {path.name}")
                if path.is_file():
                    name = _safe_name(path.relative_to(self.source).as_posix())
                    self.paths[name] = path
                elif not path.is_dir():
                    raise DatasetError(f"Special files are forbidden: {path.name}")
            self._check_limits(prepared)
        else:
            raise DatasetError(f"Source does not exist: {self.source}")

    def _check_limits(self, prepared: bool) -> None:
        total = 0
        if len(self.paths) > MAX_RECORDS * 2 + 6:
            raise DatasetError("The export contains too many files.")
        for name, path in self.paths.items():
            is_payload = re.fullmatch(
                r"(?:images/(?:train|val|test|diagnostic|unassigned)/duck_[a-f0-9]{16}\.(?:jpg|png)"
                r"|labels/(?:train|val|test|diagnostic|unassigned)/duck_[a-f0-9]{16}\.txt)", name)
            documents = EXPORT_DOCUMENTS | (
                PREPARED_DOCUMENTS | GENERATED_CACHES if prepared else set())
            if name not in documents and not is_payload:
                raise DatasetError(f"Unexpected file in dataset: {name}")
            size = path.file_size if isinstance(path, zipfile.ZipInfo) else path.stat().st_size
            if size > _size_limit(name):
                raise DatasetError(f"Dataset file exceeds its size limit: {name}")
            total += size
        if total > MAX_TOTAL_BYTES:
            raise DatasetError("The export exceeds the 1 GiB import limit. Use a smaller batch.")

    def read(self, name: str) -> bytes:
        if name not in self.paths:
            raise DatasetError(f"Missing dataset file: {name}")
        path = self.paths[name]
        limit = _size_limit(name)
        try:
            if isinstance(path, zipfile.ZipInfo):
                assert self.archive is not None
                with self.archive.open(path) as stream:
                    data = stream.read(limit + 1)
            else:
                with path.open("rb") as stream:
                    data = stream.read(limit + 1)
        except (OSError, zipfile.BadZipFile, RuntimeError) as error:
            raise DatasetError(f"Could not read dataset file: {name}") from error
        if len(data) > limit:
            raise DatasetError(f"Dataset file exceeds its size limit: {name}")
        return data

    def close(self) -> None:
        if self.archive is not None:
            self.archive.close()

    def __enter__(self) -> _ExportSource:  # noqa: PYI034 - Self requires Python 3.11.
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


def _normalise_required_splits(required_splits: tuple[str, ...]) -> tuple[str, ...]:
    if (not isinstance(required_splits, tuple) or not required_splits
            or any(not isinstance(split, str) or split not in SPLITS
                   for split in required_splits)
            or len(set(required_splits)) != len(required_splits)):
        raise DatasetError("required_splits must be a non-empty tuple of distinct "
                           "train/val/test/diagnostic names.")
    return tuple(split for split in SPLITS if split in required_splits)


def _records(annotations: dict[str, Any], *, require_coverage: bool = True,
             required_splits: tuple[str, ...] = ("train", "val")) -> list[dict[str, Any]]:
    if (annotations.get("format") != "hide-the-duck-annotations"
            or type(annotations.get("version")) is not int or annotations.get("version") != 1
            or annotations.get("classes") != {"0": "duck"}
            or annotations.get("boxRule") != "visible-extent"
            or annotations.get("coordinateFormat") != "pixel-xyxy"
            or annotations.get("imagesIncluded") is not True):
        raise DatasetError("Choose an image-inclusive version 1 Hide the Duck annotation export.")
    records = annotations.get("records")
    if not isinstance(records, list) or not records or len(records) > MAX_RECORDS:
        raise DatasetError(f"The export must contain between 1 and {MAX_RECORDS} annotated images.")
    seen_ids: set[str] = set()
    seen_paths: set[str] = set()
    groups: dict[str, str] = {}
    group_plans: dict[str, str] = {}
    for record in records:
        if not isinstance(record, dict):
            raise DatasetError("Each annotation record must be an object.")
        image_id = record.get("id")
        if not isinstance(image_id, str) or not re.fullmatch(r"[a-f0-9]{64}", image_id):
            raise DatasetError("Each image identifier must be its complete SHA-256 hash.")
        if image_id in seen_ids:
            raise DatasetError(f"Duplicate image SHA-256, potentially across splits: {image_id}")
        seen_ids.add(image_id)
        for key in ("originalName", "captureGroup", "annotator", "notes"):
            if not isinstance(record.get(key), str) or len(record[key]) > 2000:
                raise DatasetError(f"Invalid {key} for image {image_id[:16]}.")
        if not record["annotator"].strip():
            raise DatasetError("Set the annotator's name on every image in the website before "
                               "exporting. It is needed to identify an independent reviewer.")
        group, split = record["captureGroup"].strip(), record.get("split")
        if not group or split not in SPLITS:
            raise DatasetError("Assign every complete capture group to train, val or test before "
                               "exporting. Unassigned images cannot train the baseline.")
        if group in groups and groups[group] != split:
            raise DatasetError(f"Capture group occurs in more than one split: {group}")
        groups[group] = split
        for key in ("width", "height"):
            if type(record.get(key)) is not int or record[key] < 1:
                raise DatasetError(f"Invalid image {key} for {image_id[:16]}.")
        if record["width"] * record["height"] > MAX_PIXELS:
            raise DatasetError("Images must contain at most 24 million pixels.")
        if record.get("mime") not in {"image/jpeg", "image/png"}:
            raise DatasetError("Only JPEG and PNG images are supported.")
        boxes = record.get("boxes")
        if not isinstance(boxes, list) or len(boxes) > 100:
            raise DatasetError("Each image must have at most 100 duck boxes.")
        for box in boxes:
            if (not isinstance(box, list) or len(box) != 4
                    or any(type(value) is not int for value in box)
                    or not (0 <= box[0] < box[2] <= record["width"])
                    or not (0 <= box[1] < box[3] <= record["height"])):
                raise DatasetError(f"A box is outside the image or has no area: {image_id[:16]}")
        if len({tuple(box) for box in boxes}) != len(boxes):
            raise DatasetError(f"Duplicate duck boxes in image {image_id[:16]}.")
        status = record.get("annotationStatus")
        condition = record.get("condition")
        if (not isinstance(condition, str) or condition not in CONDITIONS
                or not isinstance(status, str) or status not in {"labelled", "negative"}
                or (status == "labelled" and (not boxes or condition == "no-duck"))
                or (status == "negative" and (boxes or condition != "no-duck"))):
            raise DatasetError(f"Invalid completed annotation or negative: {image_id[:16]}")
        if condition == "unassigned":
            raise DatasetError("Set a visibility condition on every image in the website before "
                               "exporting: unobscured, partial occlusion, heavy occlusion or no duck.")
        if (not isinstance(record.get("tags"), list)
                or any(not isinstance(tag, str) or tag not in TAGS for tag in record["tags"])):
            raise DatasetError(f"Invalid difficulty tags for {image_id[:16]}.")
        _collection_metadata(record)
        plan = record.get("collectionPlan", "none")
        if group in group_plans and group_plans[group] != plan:
            raise DatasetError(f"Capture group has different collection plans: {group}")
        group_plans[group] = plan
        extension = "png" if record["mime"] == "image/png" else "jpg"
        image_path = f"images/{split}/duck_{image_id[:16]}.{extension}"
        label_path = f"labels/{split}/duck_{image_id[:16]}.txt"
        if record.get("imagePath") != image_path or record.get("labelPath") != label_path:
            raise DatasetError(f"Image or label path does not match its identifier and split: "
                               f"{image_id[:16]}")
        if image_path in seen_paths or label_path in seen_paths:
            raise DatasetError("Image identifier prefixes conflict in exported filenames.")
        seen_paths.update({image_path, label_path})
    if require_coverage:
        for split in required_splits:
            members = [record for record in records if record["split"] == split]
            if not members or not any(record["boxes"] for record in members):
                raise DatasetError(f"The {split} split needs images and at least one labelled duck.")
    return records


def _check_inventory(source: _ExportSource, records: list[dict[str, Any]]) -> None:
    expected = {record[key] for record in records for key in ("imagePath", "labelPath")}
    actual = set(source.paths) - EXPORT_DOCUMENTS - PREPARED_DOCUMENTS - GENERATED_CACHES
    missing, extra = sorted(expected - actual), sorted(actual - expected)
    if missing:
        raise DatasetError(f"Missing image or matching label: {missing[0]}")
    if extra:
        raise DatasetError(f"Image or label is absent from annotations.json: {extra[0]}")


def _check_image(data: bytes, record: dict[str, Any]) -> None:
    try:
        from PIL import Image, ImageOps
    except ImportError as error:
        raise DatasetError("Install the detection dependencies: pip install -e '.[detection]'") \
            from error
    if _sha(data) != record["id"]:
        raise DatasetError(f"Image bytes do not match their SHA-256 identifier: "
                           f"{record['imagePath']}")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as image:
                if image.width * image.height > MAX_PIXELS:
                    raise DatasetError("An image exceeds the 24 million pixel limit.")
                expected_format = "PNG" if record["mime"] == "image/png" else "JPEG"
                if image.format != expected_format:
                    raise DatasetError(f"Image MIME type does not match decoded format: "
                                       f"{record['imagePath']}")
                if getattr(image, "n_frames", 1) != 1:
                    raise DatasetError("Animated images are unsupported.")
                image.verify()
            with Image.open(io.BytesIO(data)) as image:
                image.load()
                oriented = ImageOps.exif_transpose(image)
                if oriented.size != (record["width"], record["height"]):
                    raise DatasetError(f"Decoded, oriented image dimensions do not match "
                                       f"annotations: {record['imagePath']}")
    except DatasetError:
        raise
    except (OSError, ValueError, Image.DecompressionBombError,
            Image.DecompressionBombWarning) as error:
        raise DatasetError(f"Image cannot be safely decoded: {record['imagePath']}") from error


def _check_labels(data: bytes, record: dict[str, Any]) -> None:
    try:
        lines = data.decode("utf-8").splitlines()
    except UnicodeError as error:
        raise DatasetError(f"Label must be UTF-8 text: {record['labelPath']}") from error
    lines = [line for line in lines if line.strip()]
    if len(lines) != len(record["boxes"]):
        raise DatasetError(f"Label object count differs from annotations: {record['labelPath']}")
    for line, box in zip(lines, record["boxes"]):
        fields = line.split()
        if len(fields) != 5 or fields[0] != "0":
            raise DatasetError(f"Expected class 0 and four YOLO coordinates: {record['labelPath']}")
        try:
            x, y, width, height = [float(field) for field in fields[1:]]
        except ValueError as error:
            raise DatasetError(f"Invalid YOLO coordinates: {record['labelPath']}") from error
        if (not all(math.isfinite(value) for value in (x, y, width, height))
                or not all(0 <= value <= 1 for value in (x, y, width, height))
                or width <= 0 or height <= 0
                or x - width / 2 < -1e-6 or x + width / 2 > 1 + 1e-6
                or y - height / 2 < -1e-6 or y + height / 2 > 1 + 1e-6):
            raise DatasetError(f"A normalised YOLO box is outside the image: {record['labelPath']}")
        expected = ((box[0] + box[2]) / (2 * record["width"]),
                    (box[1] + box[3]) / (2 * record["height"]),
                    (box[2] - box[0]) / record["width"],
                    (box[3] - box[1]) / record["height"])
        if any(abs(actual - target) > 1e-6 for actual, target in
               zip((x, y, width, height), expected)):
            raise DatasetError(f"YOLO labels differ from the recorded pixel boxes: "
                               f"{record['labelPath']}")


def _audit_payloads(source: _ExportSource, records: list[dict[str, Any]],
                    staging: Path | None = None) -> list[dict[str, Any]]:
    result = []
    for record in sorted(records, key=lambda item: item["id"]):
        image_data, label_data = source.read(record["imagePath"]), source.read(record["labelPath"])
        _check_image(image_data, record)
        _check_labels(label_data, record)
        if staging is not None:
            for key, data in (("imagePath", image_data), ("labelPath", label_data)):
                path = staging / record[key]
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
        result.append({**record, "reviewStatus": "pending", "image_sha256": _sha(image_data),
                       "label_sha256": _sha(label_data)})
    return result


def _dataset_fingerprint(records: list[dict[str, Any]], source_kind: str) -> str:
    return _canonical_hash({"box_rule": "visible-extent", "source_kind": source_kind,
                            "records": records})


def _write_reviews(path: Path, records: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["image_id", "reviewer", "status", "notes"])
        writer.writeheader()
        writer.writerows({"image_id": record["id"], "reviewer": "", "status": "pending",
                          "notes": ""} for record in records)


def _rename_prepared_directory(staging: Path, output: Path) -> None:
    """Retry short Windows file locks while retaining the atomic directory rename."""
    for attempt in range(4):
        try:
            staging.rename(output)
            return
        except PermissionError as error:
            if (sys.platform != "win32" or getattr(error, "winerror", None) not in {5, 32}
                    or attempt == 3):
                raise
            time.sleep(0.05 * (attempt + 1))


def prepare_dataset(source: Path | Sequence[Path], output: Path,
                    source_kind: str = "real", *,
                    required_splits: tuple[str, ...] = ("train", "val")) -> dict[str, Any]:
    """Merge website exports and create a portable dataset with pending reviews.

    Importing does not imply human approval. Use ``reviews.csv`` to record independent
    checks, then call ``validate_dataset`` before training. Input images retain their bytes.
    ``required_splits`` sets minimum coverage; all other supplied splits remain audited.
    """
    required_splits = _normalise_required_splits(required_splits)
    if source_kind not in {"real", "synthetic", "mixed"}:
        raise DatasetError("Unknown dataset source kind.")
    sources = ([Path(source).expanduser()] if isinstance(source, (str, Path))
               else [Path(item).expanduser() for item in source])
    if not sources:
        raise DatasetError("Choose at least one annotation ZIP or exported directory.")
    output = Path(output).expanduser()
    if output.is_symlink():
        raise DatasetError("The output directory must not be a symbolic link.")
    output = output.resolve()
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise DatasetError(f"Refusing to overwrite a nonempty output: {output}")
    for item in sources:
        if item.resolve() == output or output.is_relative_to(item.resolve()):
            raise DatasetError("The output must be separate from each source export.")
    with ExitStack() as stack:
        imports: list[tuple[_ExportSource, list[dict[str, Any]]]] = []
        records = []
        source_exports = []
        total_bytes = 0
        for item in sources:
            export = stack.enter_context(_ExportSource(item))
            original_manifest = export.read("annotations.json")
            annotations = _load_json(original_manifest, "annotations.json")
            batch_records = _records(annotations, require_coverage=False)
            _check_inventory(export, batch_records)
            records.extend(batch_records)
            imports.append((export, batch_records))
            source_exports.append({"name": item.name, "images": len(batch_records),
                                   "annotations_sha256": _sha(original_manifest)})
            total_bytes += sum(path.file_size if isinstance(path, zipfile.ZipInfo)
                               else path.stat().st_size for path in export.paths.values())
        if total_bytes > MAX_TOTAL_BYTES:
            raise DatasetError("The combined export exceeds the 1 GiB import limit.")
        if len(imports) == 1:
            raw_manifest = original_manifest
        else:
            annotations = {"format": "hide-the-duck-annotations", "version": 1,
                           "classes": {"0": "duck"}, "boxRule": "visible-extent",
                           "coordinateFormat": "pixel-xyxy", "imagesIncluded": True,
                           "reviewStatus": "pending", "source_exports": source_exports,
                           "records": records}
            raw_manifest = (json.dumps(annotations, ensure_ascii=False, indent=2) + "\n").encode(
                "utf-8")
        # Coverage, duplicate image hashes and capture-group conflicts apply to the merged set.
        records = _records(annotations, required_splits=required_splits)
        if len(raw_manifest) > MAX_MANIFEST_BYTES:
            raise DatasetError("The combined annotation manifest exceeds its size limit.")
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".hide-duck-prepare-", dir=output.parent) as temporary:
            staging = Path(temporary) / "dataset"
            staging.mkdir()
            audited = []
            for export, batch_records in imports:
                audited.extend(_audit_payloads(export, batch_records, staging))
            audited.sort(key=lambda record: record["id"])
            (staging / "annotations.json").write_bytes(raw_manifest)
            config = {"path": "."}
            for split in SPLITS:
                if any(record["split"] == split for record in records):
                    config[split] = f"images/{split}"
            config["names"] = {0: "duck"}
            (staging / "data.yaml").write_text(yaml.safe_dump(config, sort_keys=False),
                                               encoding="utf-8")
            manifest = {
                "format": "hide-the-duck-dataset", "version": 1,
                "created_at": datetime.now(timezone.utc).isoformat(), "source_kind": source_kind,
                "box_rule": "visible-extent", "input_manifest_sha256": _sha(raw_manifest),
                "dataset_fingerprint": _dataset_fingerprint(audited, source_kind),
                "records": audited, "source_exports": source_exports,
            }
            (staging / "dataset-manifest.json").write_text(
                json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            _write_reviews(staging / "reviews.csv", audited)
            # Recheck immediately before moving the prepared directory into place.
            if output.exists():
                if not output.is_dir() or any(output.iterdir()):
                    raise DatasetError(f"Refusing to overwrite a nonempty output: {output}")
                output.rmdir()
            _rename_prepared_directory(staging, output)
    return validate_dataset(output / "data.yaml", require_review=False, require_real=False,
                            required_splits=required_splits)


class _UniqueKeyLoader(yaml.SafeLoader):
    pass


def _yaml_mapping(loader: yaml.SafeLoader, node: yaml.MappingNode) -> dict[Any, Any]:
    result: dict[Any, Any] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node)
        try:
            hash(key)
        except TypeError as error:
            raise DatasetError("YAML mapping keys must be simple values.") from error
        if key in result:
            raise DatasetError(f"Duplicate YAML field: {key}")
        result[key] = loader.construct_object(value_node)
    return result


_UniqueKeyLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _yaml_mapping)


def _dataset_yaml(path: Path, required_splits: tuple[str, ...]) -> tuple[dict[str, Any], Path]:
    try:
        if path.stat().st_size > MAX_LABEL_BYTES:
            raise DatasetError("The dataset YAML is too large.")
        config = yaml.load(path.read_text(encoding="utf-8"), Loader=_UniqueKeyLoader)
    except (OSError, UnicodeError, yaml.YAMLError) as error:
        raise DatasetError(f"Could not read dataset YAML: {path}") from error
    names = config.get("names") if isinstance(config, dict) else None
    if (not isinstance(config, dict) or not isinstance(names, dict) or len(names) != 1
            or any(type(key) not in {int, str} for key in names)
            or names not in ({0: "duck"}, {"0": "duck"})):
        raise DatasetError("The baseline dataset YAML must define exactly class 0: duck.")
    if set(config) - {"path", *SPLITS, "names", "nc"}:
        raise DatasetError("The baseline YAML contains unsupported dataset settings.")
    if "nc" in config and (type(config["nc"]) is not int or config["nc"] != 1):
        raise DatasetError("The baseline dataset must have exactly one class.")
    root_value = config.get("path", ".")
    if not isinstance(root_value, str):
        raise DatasetError("The dataset root must be a filesystem path.")
    root = (path.parent / root_value).resolve()
    if root != path.parent:
        raise DatasetError("Keep data.yaml beside the prepared dataset and set path: .")
    for split in SPLITS:
        if ((split in required_splits or split in config)
                and config.get(split) != f"images/{split}"):
            raise DatasetError(f"Expected {split}: images/{split} in the prepared dataset YAML.")
    return config, root


def _reviews(path: Path, records: list[dict[str, Any]], require_review: bool) -> dict[str, Any]:
    if not path.is_file():
        if require_review:
            raise DatasetError(f"Missing independent review CSV: {path}")
        return {"review_manifest_sha256": None, "review_fingerprint": None,
                "review_counts": {"pending": len(records)}}
    if path.stat().st_size > MAX_MANIFEST_BYTES:
        raise DatasetError("The review CSV exceeds its size limit.")
    data = path.read_bytes()
    try:
        reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig")))
        if reader.fieldnames != ["image_id", "reviewer", "status", "notes"]:
            raise DatasetError("Review CSV columns must be image_id,reviewer,status,notes.")
        rows = list(reader)
    except (UnicodeError, csv.Error) as error:
        raise DatasetError("The review CSV must contain valid UTF-8 CSV.") from error
    by_id = {record["id"]: record for record in records}
    seen: set[str] = set()
    counts: Counter[str] = Counter()
    for row in rows:
        image_id = row.get("image_id", "")
        if image_id not in by_id or image_id in seen:
            raise DatasetError("The review CSV has an unknown or duplicate image identifier.")
        if set(row) != {"image_id", "reviewer", "status", "notes"} or None in row.values():
            raise DatasetError("A review CSV row has missing or extra columns.")
        seen.add(image_id)
        status = row["status"].strip()
        reviewer = row["reviewer"].strip()
        if status not in {"pending", "approved", "rejected"}:
            raise DatasetError("Review status must be pending, approved or rejected.")
        counts[status] += 1
        if status == "approved":
            annotator = by_id[image_id]["annotator"].strip()
            if not annotator:
                raise DatasetError("Approved reviews need the original annotator's name. Set "
                                   "annotator in the website, export again and prepare a new dataset.")
            if not reviewer or reviewer.casefold() == annotator.casefold():
                raise DatasetError("An approved review needs a named reviewer different from "
                                   "the original annotator.")
    if seen != set(by_id):
        raise DatasetError("The review CSV is missing one or more dataset images.")
    if require_review and counts["approved"] != len(records):
        raise DatasetError("Independent review is incomplete. A second person must check every "
                           "image, including negatives, and mark its reviews.csv row approved.")
    return {"review_manifest_sha256": _sha(data),
            "review_fingerprint": _canonical_hash(sorted(rows, key=lambda row: row["image_id"])),
            "review_counts": dict(counts)}


def validate_dataset(dataset_yaml: Path, reviews: Path | None = None,
                     require_review: bool = True, require_real: bool = True, *,
                     required_splits: tuple[str, ...] = ("train", "val")) -> dict[str, Any]:
    """Audit files, grouped splits, provenance and independent annotation reviews.

    ``require_review=False`` is for annotation auditing only. Baseline training keeps
    the default real-only and train/val requirements. Single-split comparison inputs
    require explicit options. Exact hashes cannot discover visually similar photographs.
    Returned records preserve manifest metadata; approval is verified from the review CSV.
    """
    required_splits = _normalise_required_splits(required_splits)
    data_yaml = Path(dataset_yaml).expanduser().resolve()
    config, root = _dataset_yaml(data_yaml, required_splits)
    with _ExportSource(root, prepared=True) as source:
        raw_annotations = source.read("annotations.json")
        records = _records(_load_json(raw_annotations, "annotations.json"),
                           required_splits=required_splits)
        _check_inventory(source, records)
        raw_manifest = source.read("dataset-manifest.json")
        manifest = _load_json(raw_manifest, "dataset-manifest.json")
        if (manifest.get("format") != "hide-the-duck-dataset"
                or type(manifest.get("version")) is not int or manifest.get("version") != 1
                or manifest.get("box_rule") != "visible-extent"
                or not isinstance(manifest.get("source_kind"), str)
                or manifest.get("source_kind") not in {"real", "synthetic", "mixed"}):
            raise DatasetError("Prepare the browser export before validating or training it.")
        source_kind = manifest["source_kind"]
        if require_real and source_kind != "real":
            raise DatasetError("The baseline requires real photographs. Synthetic data belongs "
                               "in a separate comparison experiment.")
        if manifest.get("input_manifest_sha256") != _sha(raw_annotations):
            raise DatasetError("annotations.json changed after preparation. Export and prepare "
                               "a new dataset, then review its labels.")
        audited = _audit_payloads(source, records)
        fingerprint = _dataset_fingerprint(audited, source_kind)
        if manifest.get("records") != audited or manifest.get("dataset_fingerprint") != fingerprint:
            raise DatasetError("Dataset files or metadata changed after preparation. Prepare "
                               "and review a new dataset before training.")
    for split in SPLITS:
        has_split = any(record["split"] == split for record in audited)
        if has_split != (split in config):
            raise DatasetError(f"The {split} split in data.yaml does not match the annotation manifest.")
    review_path = Path(reviews).expanduser().resolve() if reviews is not None else root / "reviews.csv"
    review_report = _reviews(review_path, audited, require_review)
    counts: dict[str, dict[str, int]] = {}
    conditions: dict[str, dict[str, int]] = {}
    categories: dict[str, dict[str, int]] = {}
    scene_tags: dict[str, dict[str, int]] = {}
    split_paths: dict[str, str] = {}
    for split in SPLITS:
        members = [record for record in audited if record["split"] == split]
        if split == "diagnostic" and not members:
            continue
        counts[split] = {"images": len(members), "objects": sum(len(r["boxes"]) for r in members),
                         "groups": len({r["captureGroup"].strip() for r in members}),
                         "negatives": sum(r["annotationStatus"] == "negative" for r in members)}
        conditions[split] = dict(Counter(record["condition"] for record in members))
        categories[split] = dict(Counter(r.get("primaryCategory", "unassigned") for r in members))
        scene_tags[split] = dict(Counter(tag for r in members for tag in set(r["tags"])))
        if members:
            split_paths[split] = str(root / "images" / split)
    audit_warnings = [("Exact hashes and capture groups cannot detect visual near-duplicates. "
                       "Keep neighbouring frames and repeated scenes in the same capture group.")]
    if not require_review and review_report["review_counts"].get("approved", 0) != len(audited):
        audit_warnings.append("Independent review is pending. This audit does not authorise training.")
    if any(not record["annotator"].strip() for record in audited):
        audit_warnings.append("Some annotator names are missing. Set them before independent review.")
    if any(record["condition"] == "unassigned" for record in audited):
        audit_warnings.append("Some visibility conditions are unassigned. Complete these tags for "
                              "the collection coverage report.")
    if any(counts[split]["groups"] < 2 for split in required_splits):
        audit_warnings.append("A required split has fewer than two capture groups. This is a "
                              "small pilot dataset, not strong evidence of generalisation.")
    return {"data_yaml": str(data_yaml), "dataset_root": str(root), "source_kind": source_kind,
            "dataset_fingerprint": fingerprint, "counts": counts, "conditions": conditions,
            "primary_categories": categories, "scene_tags": scene_tags,
            "required_splits": list(required_splits), "records": copy.deepcopy(audited),
            "split_paths": split_paths, "warnings": audit_warnings,
            "dataset_manifest_sha256": _sha(raw_manifest),
            "input_manifest_sha256": _sha(raw_annotations), "reviews": str(review_path),
            "review_required": require_review, **review_report}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare = commands.add_parser("prepare", help="Import a browser export and create pending reviews")
    prepare.add_argument("source", type=Path, nargs="+",
                         help="One or more annotation ZIPs or exported directories")
    prepare.add_argument("--output", type=Path, required=True, help="New or empty dataset directory")
    prepare.add_argument("--source-kind", choices=("real", "synthetic", "mixed"), default="real")
    prepare.add_argument("--required-splits", choices=SPLITS, nargs="+",
                         default=("train", "val"), help="Splits that need images and labelled ducks")
    validate = commands.add_parser("validate", help="Audit a prepared dataset before training")
    validate.add_argument("data_yaml", type=Path)
    validate.add_argument("--reviews", type=Path)
    validate.add_argument("--allow-pending-review", action="store_true",
                          help="Data audit only; cannot be used by the training command")
    validate.add_argument("--allow-synthetic", action="store_true",
                          help="Data audit only; the real-only baseline refuses synthetic data")
    validate.add_argument("--required-splits", choices=SPLITS, nargs="+",
                          default=("train", "val"), help="Splits that need images and labelled ducks")
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            report = prepare_dataset(args.source, args.output, args.source_kind,
                                      required_splits=tuple(args.required_splits))
        else:
            report = validate_dataset(args.data_yaml, args.reviews,
                                      require_review=not args.allow_pending_review,
                                      require_real=not args.allow_synthetic,
                                      required_splits=tuple(args.required_splits))
    except (DatasetError, OSError) as error:
        parser.exit(2, f"Dataset error: {error}\n")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
