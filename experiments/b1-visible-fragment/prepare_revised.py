"""Rebuild the revised training set from the first annotated release and replacement 014."""

import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from hide_duck.data.dataset import prepare_dataset, validate_dataset

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ORIGINAL = ROOT / "outputs/b1-targeted-40-annotated/b1-targeted-40-annotated.zip"
DESTINATION = ROOT / "outputs/b1-eight-replacements-review/b1-targeted-40-with-014/dataset"
REPLACEMENT = ROOT / "app/site/assets/walkthrough/replacement-014.png"
ORIGINAL_ZIP_SHA = "fd126d2db7078aa7551b5e9978610df0e5436db11459b63f137c0b273d68c8ce"
# Slot 014 replaced image-014.png using the real training reference
# 219baad4ef5a5889eaf78009cb639549203f83e115509fe10a409a2120c32b01 from cg19-stairs_brian.
REPLACED_SHA = "792cbd55dda98da1858391c973f3b3859a6ddd5d6922dea9bd080a5414c90ea4"
REPLACEMENT_SHA = "d515f584a8ff30022955ef1c142c2bce58fa08102924b7d307158492b9c9c5fe"
ANNOTATIONS_SHA = "b4006183a8b83c864b455e2b8f4457df5ba65e721ef2d8222c86513fdd9dff48"


def rebuild(archive: Path, output: Path) -> str:
    fingerprint = json.loads((HERE / "protocol.json").read_bytes())["synthetic_dataset"]
    options = {"require_review": False, "require_real": False, "required_splits": ("train",)}
    if output.exists():
        audit = validate_dataset(output / "data.yaml", **options)
        if audit["dataset_fingerprint"] != fingerprint:
            raise ValueError(f"Existing dataset differs from the experiment: {output}")
        return fingerprint

    if hashlib.sha256(archive.read_bytes()).hexdigest() != ORIGINAL_ZIP_SHA:
        raise ValueError(f"Unexpected original release ZIP: {archive}")
    image = REPLACEMENT.read_bytes()
    if hashlib.sha256(image).hexdigest() != REPLACEMENT_SHA:
        raise ValueError(f"Unexpected replacement image: {REPLACEMENT}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as directory, ZipFile(archive) as original:
        temporary = Path(directory)
        raw = temporary / "raw"
        raw.mkdir()
        annotations = json.loads(original.read("dataset/annotations.json"))
        for index, record in enumerate(annotations["records"]):
            if record["id"] == REPLACED_SHA:
                # Retain the first-pass annotation, including its pending independent review.
                record = {
                    "id": REPLACEMENT_SHA,
                    "originalName": REPLACEMENT.name,
                    "mime": "image/png",
                    "width": 768,
                    "height": 768,
                    "boxes": [[473, 520, 526, 557]],
                    "split": "train",
                    "condition": "heavy-occlusion",
                    "tags": ["small-target", "head-occluded"],
                    "primaryCategory": "head-occluded",
                    "captureGroup": "cg19-stairs_brian",
                    "annotationStatus": "labelled",
                    "reviewStatus": "pending",
                    "annotator": "Codex",
                    "notes": "The wing and lower body show under a taped card. "
                    "The card, upright and floor meet plausibly.",
                    "imagePath": f"images/train/duck_{REPLACEMENT_SHA[:16]}.png",
                    "labelPath": f"labels/train/duck_{REPLACEMENT_SHA[:16]}.txt",
                }
                annotations["records"][index] = record
                image_bytes = image
                label_bytes = b"0 0.650390625 0.701171875 0.069010417 0.048177083\n"
            else:
                image_bytes = original.read("dataset/" + record["imagePath"])
                label_bytes = original.read("dataset/" + record["labelPath"])
            for field, payload in [("imagePath", image_bytes), ("labelPath", label_bytes)]:
                destination = raw / record[field]
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(payload)

        encoded = (json.dumps(annotations, ensure_ascii=False, indent=2) + "\n").encode("utf8")
        if hashlib.sha256(encoded).hexdigest() != ANNOTATIONS_SHA:
            raise ValueError("Rebuilt annotations differ from the retained first-pass annotations.")
        (raw / "annotations.json").write_bytes(encoded)
        staged = temporary / "dataset"
        audit = prepare_dataset(raw, staged, "synthetic", required_splits=("train",))
        if audit["dataset_fingerprint"] != fingerprint:
            raise ValueError("Rebuilt image bytes, labels or metadata differ from the experiment.")
        staged.rename(output)
    return fingerprint


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=ORIGINAL, help="Original annotated ZIP")
    parser.add_argument("--out", type=Path, default=DESTINATION, help="Destination dataset folder")
    args = parser.parse_args()
    print(f"Verified revised 40 at {args.out}\nSHA-256 {rebuild(args.archive, args.out)}")


if __name__ == "__main__":
    main()
