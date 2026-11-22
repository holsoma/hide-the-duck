"""Audit and package the first diagnostic collection without changing its labels."""

from __future__ import annotations

import copy
import csv
import io
import json
import re
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from hide_duck.data.dataset import DatasetError, _sha, prepare_dataset, validate_dataset
from hide_duck.detection import baseline, compare

DEFAULT_DATA = baseline.ROOT / "data/diagnostic/v2/data.yaml"
LIBRARY_GROUP = "capture-b998c5d4-e6bb-449c-b37e-b72d624e034d"


def strip_jpeg_metadata(data: bytes) -> bytes:
    """Remove JPEG application metadata, keeping only orientation and JFIF/ICC.

    Compressed image data is copied exactly. Minimal orientation metadata keeps
    the annotated coordinate system without retaining GPS, time or camera fields.
    """
    from PIL import Image
    with Image.open(io.BytesIO(data)) as image:
        orientation = image.getexif().get(274, 1)
    if data[:2] != b"\xff\xd8":
        raise ValueError("Diagnostic release images must be JPEGs.")
    exif = Image.Exif()
    exif[274] = orientation
    payload = exif.tobytes()
    chunks = [data[:2], b"\xff\xe1" + (len(payload)+2).to_bytes(2, "big") + payload]
    offset = 2
    while offset < len(data):
        if data[offset] != 255 or offset + 4 > len(data):
            raise ValueError("Invalid JPEG segment.")
        marker = data[offset+1]
        if marker in (0xDA, 0xD9):
            end = data.rfind(b"\xff\xd9") + 2
            if end <= offset:
                raise ValueError("JPEG has no end-of-image marker.")
            chunks.append(data[offset:end])
            return b"".join(chunks)
        length = int.from_bytes(data[offset+2:offset+4], "big")
        end = offset + 2 + length
        if length < 2 or end > len(data):
            raise ValueError("Truncated JPEG segment.")
        # Preserve only the JFIF header and ICC colour profile from APP segments.
        segment = data[offset+4:end]
        allowed_app = ((marker == 0xE0 and segment.startswith(b"JFIF\x00")) or
                       (marker == 0xE2 and segment.startswith(b"ICC_PROFILE\x00")))
        if marker != 0xFE and (not 0xE0 <= marker <= 0xEF or allowed_app):
            chunks.append(data[offset:end])
        offset = end
    raise ValueError("JPEG has no image scan.")


def prepare_public(source_data: Path, export: Path, output: Path) -> dict:
    """Prepare metadata-clean copies with source hashes and unchanged decoded pixels."""
    from PIL import Image, ImageOps
    source = validate_dataset(source_data, require_review=False, required_splits=("diagnostic",))
    if export.exists() or output.exists():
        raise FileExistsError("Public export and prepared output must be new directories.")
    export.mkdir(parents=True)
    manifest = json.loads((Path(source["dataset_root"]) / "annotations.json").read_text("utf-8"))
    manifest = copy.deepcopy(manifest)
    for record in manifest["records"]:
        root = Path(source["dataset_root"])
        original = (root / record["imagePath"]).read_bytes()
        cleaned = strip_jpeg_metadata(original)
        with Image.open(io.BytesIO(original)) as a, Image.open(io.BytesIO(cleaned)) as b:
            if (ImageOps.exif_transpose(a).convert("RGB").tobytes() !=
                    ImageOps.exif_transpose(b).convert("RGB").tobytes()):
                raise ValueError("Metadata removal changed oriented pixels.")
            if set(b.getexif()) != {274}:
                raise ValueError("Unexpected EXIF retained in public image.")
        labels = (root / record["labelPath"]).read_bytes()
        record["sourceImageSha256"] = record["id"]
        record["id"] = _sha(cleaned)
        record["imagePath"] = f"images/diagnostic/duck_{record['id'][:16]}.jpg"
        record["labelPath"] = f"labels/diagnostic/duck_{record['id'][:16]}.txt"
        for key, content in (("imagePath", cleaned), ("labelPath", labels)):
            path = export / record[key]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
    baseline._write_json(export / "annotations.json", manifest)
    return prepare_dataset(export, output, required_splits=("diagnostic",))


def diagnostic_release_version(audit: dict) -> str:
    """Identify photographic v1 or its seven approved Library 1 edits."""
    edited = [r for r in audit["records"] if r.get("colourEdit")]
    if audit.get("source_kind", "real") == "mixed":
        if (len(edited) != 7 or {r["shotNumber"] for r in edited} != set(range(1, 8))
                or any(r["captureGroup"] != LIBRARY_GROUP or r["colourEdit"] != "yellow-to-blue"
                       for r in edited)):
            raise DatasetError("Diagnostic v2 requires the seven approved Library 1 colour edits.")
    elif edited or audit.get("source_kind", "real") != "real":
        raise DatasetError("Unexpected diagnostic image provenance.")
    return "v2" if edited else "v1"


def audit_diagnostic(data: Path, *, allow_pending: bool = False,
                     baseline_data: Path = compare.DEFAULT_BASELINE_DATA) -> dict:
    audit = validate_dataset(data, require_review=not allow_pending, require_real=False,
                             required_splits=("diagnostic",))
    audit["release_version"] = diagnostic_release_version(audit)
    if set(audit["split_paths"]) != {"diagnostic"}:
        raise DatasetError("Diagnostics must contain only the diagnostic role.")
    if audit["review_counts"].get("rejected", 0):
        raise DatasetError("Rejected annotations need a corrected dataset version before evaluation.")
    groups = defaultdict(list)
    for record in audit["records"]:
        groups[record["captureGroup"]].append(record)
    if len(audit["records"]) != 80 or len(groups) != 10:
        raise DatasetError("Diagnostics require exactly 80 images and ten recorded groups.")
    expected = {1: "ordinary", 2: "ordinary", 3: "low-light", 4: "head-occluded",
                5: "body-occluded", 6: "small-target", 8: "negative"}
    for group, records in groups.items():
        if sorted(r.get("shotNumber", 0) for r in records) != list(range(1, 9)):
            raise DatasetError(f"Group {group} must contain shots 1 to 8 exactly once.")
        for record in records:
            shot, category = record["shotNumber"], record.get("primaryCategory")
            if (shot in expected and category != expected[shot]) or (
                    shot == 7 and category not in {"clutter", "multiple-ducks"}):
                raise DatasetError(f"Shot/category mismatch in {record['id']}.")
    original = validate_dataset(baseline_data)
    if original["dataset_fingerprint"] != compare.BASELINE_DATA_FINGERPRINT:
        raise DatasetError("B0 source data differs from the saved baseline dataset.")
    compare._disjoint(audit, original, "B0 training and validation")
    if {r.get("sourceImageSha256", r["id"]) for r in audit["records"]} & {
            r["id"] for r in original["records"]}:
        raise DatasetError("A diagnostic source image overlaps B0 training or validation.")
    audit["baseline_isolation_verified"] = True
    attestation = baseline.ROOT / "experiments/diagnostic-v1/review-attestation.json"
    if attestation.is_file():
        review = json.loads(attestation.read_text("utf-8"))
        if review.get("dataset_fingerprint") == audit["dataset_fingerprint"]:
            audit["annotator_review"] = review
    return audit


def inventory(audit: dict) -> dict:
    groups = defaultdict(list)
    flags = []
    for record in audit["records"]:
        groups[record["captureGroup"]].append(record)
        notes = record.get("notes", "")
        reasons = []
        for name, pattern in (
            ("uncertain_identity", r"uncertain|provisional|not independently clear|prevent reliable"),
            ("group_setup", r"overlaps other groups|setup differs|different setup|scene differs"),
            ("category_recipe", r"does not fully|do not fully"),
            ("reflection_exception", r"user-requested exception"),
        ):
            if re.search(pattern, notes, re.IGNORECASE):
                reasons.append(name)
        if reasons:
            flags.append({"image_id": record["id"], "capture_group": record["captureGroup"],
                          "shot": record["shotNumber"], "reasons": reasons, "notes": notes})
    return {
        "format": "hide-the-duck-diagnostic-inventory", "version": 1,
        "dataset_fingerprint": audit["dataset_fingerprint"],
        "release_version": audit.get("release_version", "v1"),
        "colour_edited_images": [r["id"] for r in audit["records"] if r.get("colourEdit")],
        "counts": audit["counts"]["diagnostic"],
        "primary_categories": audit["primary_categories"]["diagnostic"],
        "conditions": audit["conditions"]["diagnostic"],
        "review_counts": audit["review_counts"],
        "annotator_review": audit.get("annotator_review"),
        "baseline_isolation_verified": audit["baseline_isolation_verified"],
        "groups": [{"capture_group": group, "images": len(records),
                    "shots": sorted(r["shotNumber"] for r in records)}
                   for group, records in sorted(groups.items())],
        "note_flag_counts": dict(Counter(reason for f in flags for reason in f["reasons"])),
        "annotation_flags": flags,
        "limitations": [
            "Ten recorded group IDs do not establish ten independent physical setups.",
            "Notes identify reused cafe setups, uncertain identities and one reflection exception.",
            "Conditions describe images, not individual ducks; categories are not isolated causes.",
            "Pending reviews remain pending. File validation is not human annotation approval.",
            "This is development data, not a sealed final test or deployment-frequency sample.",
        ],
    }


def package_release(audit: dict, output: Path) -> Path:
    """Include only audited inputs; omit model caches, raw imports and private run files."""
    output.mkdir(parents=True, exist_ok=True)
    version = audit["release_version"]
    archive = output / f"diagnostic-80-{version}.zip"
    if archive.exists():
        raise FileExistsError(f"Refusing to replace a release archive: {archive}")
    root = Path(audit["dataset_root"])
    names = {"data.yaml", "annotations.json", "dataset-manifest.json", "reviews.csv"}
    names.update(r[key] for r in audit["records"] for key in ("imagePath", "labelPath"))
    summary = inventory(audit)
    readme = (
        "# Hide the Duck diagnostic v1\n\n"
        "80 original photographs, 80 YOLO label files, 75 labelled instances, ten negatives "
        "and ten recorded groups of eight. One labelled instance is a requested mirror "
        "reflection exception. The manifest retains original filenames, hashes, groups, "
        "categories, notes and pixel boxes. JPEG metadata is removed except orientation, "
        "JFIF and ICC; decoded pixels and label bytes are unchanged. sourceImageSha256 "
        "maps each release image back to its original file.\n\n"
        f"Independent review counts: {json.dumps(audit['review_counts'], sort_keys=True)}. "
        "The original annotator confirmed checking all 80 annotations on 16 November 2026. "
        "This is an annotator-checked release, not independently approved ground truth. "
        "See diagnostic-inventory.json for the documented uncertainties.\n\n"
        "Extract into data/diagnostic so v1/data.yaml is available. Keep this collection "
        "out of training, checkpoint selection and the sealed final test. "
        "Changed annotations require a new dataset version and a fresh B0/B1 comparison.\n\n"
        f"Dataset fingerprint: {audit['dataset_fingerprint']}\n"
    )
    if version == "v2":
        readme = (
            "# Hide the Duck diagnostic v2\n\n"
            "The collection contains 80 images, 75 labelled ducks, ten negatives and ten capture groups. "
            "Library 1 shots 1 to 7 use the approved blue-duck edits. The PNGs retain the preview "
            "pixels and dimensions. Shot 8 and all 72 images in the other groups retain their v1 bytes. "
            "All label files retain their v1 bytes. The annotations identify each edited image, "
            "its v1 parent and its original source hash. Independent annotation review is pending.\n\n"
            f"Extract into data/diagnostic and use v2/data.yaml. Dataset fingerprint: {audit['dataset_fingerprint']}\n"
        )
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED) as target:
        for name in sorted(names):
            target.write(root / name, f"{version}/" + name)
        target.writestr("README.md", readme)
        target.writestr("diagnostic-inventory.json", json.dumps(summary, indent=2) + "\n")
        if audit.get("annotator_review"):
            target.writestr("review-attestation.json", json.dumps(audit["annotator_review"], indent=2) + "\n")
    # Verify every archived source byte, not just the ZIP CRC.
    with zipfile.ZipFile(archive) as source:
        if source.testzip() is not None:
            raise ValueError("Release ZIP failed its CRC check.")
        for name in names:
            if source.read(f"{version}/" + name) != (root / name).read_bytes():
                raise ValueError(f"Release member changed: {name}")
    baseline._write_json(output / "diagnostic-inventory.json", summary)
    (output / "SHA256SUMS.txt").write_text(
        f"{baseline._hash_file(archive)}  {archive.name}\n", "utf-8")
    with (output / "annotation-review-flags.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=["image_id", "capture_group", "shot",
                                                   "reasons", "notes"])
        writer.writeheader()
        writer.writerows({**flag, "reasons": ";".join(flag["reasons"])}
                         for flag in summary["annotation_flags"])
    return archive
