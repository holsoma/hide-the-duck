"""Compare the camera-original shelf duck with the registered blue recolour."""

import argparse
import json
from importlib.metadata import version
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageOps

from hide_duck.detection import baseline, compare, diagnostic

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BLUE_ID = "ab5933de1f8453c924c6937f3fa1eddcbc4c31e16508b4a0915660af51990ccd"
CAMERA_ID = "77e5c70c88c3fc1dc170cd1126a68b555c37105b43d5e037221cf7b3c9b06549"


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def edit_bounds(camera, blue, record):
    if (baseline._hash_file(camera), baseline._hash_file(blue)) != (CAMERA_ID, BLUE_ID):
        raise ValueError("Camera JPEG or diagnostic PNG differs from the registered photo.")
    with Image.open(camera) as yellow_image, Image.open(blue) as blue_image:
        yellow_rgb = ImageOps.exif_transpose(yellow_image).convert("RGB")
        blue_rgb = ImageOps.exif_transpose(blue_image).convert("RGB")
    size = (record["width"], record["height"])
    if yellow_rgb.size != size or blue_rgb.size != size:
        raise ValueError("The photograph dimensions differ from the labelled image.")
    diff = ImageChops.difference(yellow_rgb, blue_rgb)
    bounds = diff.getbbox()
    if bounds != (1500, 2759, 2205, 3251):
        raise ValueError("The edited pixels differ from the audited edit rectangle.")
    changed = int(np.any(np.asarray(diff.crop(bounds)) != 0, axis=-1).sum())
    return {
        "width": size[0],
        "height": size[1],
        "changed_pixel_bounds_xyxy": bounds,
        "changed_rgb_pixels": changed,
        "identical_rgb_pixels": size[0] * size[1] - changed,
    }


def score_pair(run, camera, device):
    diagnostic_root = ROOT / "data/diagnostic/v2"
    manifest = read(diagnostic_root / "dataset-manifest.json")
    record = next(row for row in manifest["records"] if row["id"] == BLUE_ID)
    blue = diagnostic_root / record["imagePath"]
    if record["sourceImageSha256"] != CAMERA_ID or record["colourEdit"] != "yellow-to-blue":
        raise ValueError("The diagnostic manifest does not link the camera photo to the recolour.")
    if baseline._hash_file(diagnostic_root / record["labelPath"]) != record["label_sha256"]:
        raise ValueError("The diagnostic label differs from the registered label.")
    geometry = edit_bounds(camera, blue, record)
    (truth,) = record["boxes"]
    registration = read(run / "registration.json")
    plan = registration["plan"]
    if manifest["dataset_fingerprint"] != plan["diagnostic_dataset"]:
        raise ValueError("The diagnostic manifest differs from the registered dataset.")
    comparison = read(run / "comparison.json")
    checkpoints = {"B1": ROOT / "checkpoints/b1.pt"}
    for seed in plan["seeds"]:
        for arm in plan["arms"]:
            name = f"{arm}-{seed}"
            checkpoints[name] = run / name / "weights/last.pt"
    images = [
        {**record, "id": ident, "imagePath": str(path)}
        for ident, path in [(CAMERA_ID, camera), (BLUE_ID, blue)]
    ]
    models = baseline._model_factory(run)
    if version("ultralytics") != registration["ultralytics"]:
        raise ValueError("Install the registered Ultralytics version before scoring.")
    rows = []
    for name, weights in checkpoints.items():
        digest = baseline._hash_file(weights)
        if digest != comparison[name]["weights"]:
            raise ValueError(f"Unrecognised checkpoint for {name}.")
        predictions = compare._predictions(
            models(str(weights)),
            {"dataset_root": ".", "records": images},
            diagnostic.SETTINGS,
            device,
            skip_degenerate=True,
        )
        row = {"model": name, "checkpoint_sha256": digest}
        for photo, prediction in zip(("yellow", "blue"), predictions, strict=True):
            matched = [
                (p["confidence"], compare._iou(p["box"], truth)) for p in prediction["detections"]
            ]
            confidence, iou = max(
                (p for p in matched if p[1] >= diagnostic.SETTINGS["match_iou"]),
                default=(0.0, None),
            )
            row[photo] = {
                "confidence": round(confidence, 6),
                "iou": round(iou, 6) if iou is not None else None,
                "found": confidence >= diagnostic.SETTINGS["confidence"],
            }
        records = read(run / f"{name}-per-image.json")["diagnostic"]
        observed = next(r for r in records if r["image_id"] == BLUE_ID)
        if observed["objects"] != 1 or int(row["blue"]["found"]) != observed["tp"]:
            raise ValueError(f"Blue detection differs from the registered result for {name}.")
        rows.append(row)
        print(name, row["yellow"]["confidence"], row["blue"]["confidence"], flush=True)
    return {
        "question": "Does the same hidden-head duck cross the detection threshold in the original yellow photo and the blue diagnostic edit?",
        "scope": "Post-hoc comparison of one photo. The same visible-body label is used for both colours. This check does not change the registered release decision.",
        "measure": "Highest detection confidence among boxes with IoU of at least 0.50 against the visible-body label. Zero denotes no qualifying box above the inference floor.",
        "settings": diagnostic.SETTINGS,
        "ultralytics": version("ultralytics"),
        "torch": version("torch"),
        "device": device,
        "photo": {
            "original_name": record["originalName"],
            "camera_jpeg_sha256": CAMERA_ID,
            "diagnostic_png_sha256": BLUE_ID,
            "diagnostic_label_sha256": record["label_sha256"],
            "visible_box_xyxy": truth,
            **geometry,
        },
        "rows": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("camera", type=Path, help="Original IMG_20261110_143756.jpg")
    parser.add_argument("--run", type=Path, default=ROOT / "outputs/b1-visible-fragment-paired")
    parser.add_argument("--device", default="auto")
    parser.add_argument("--output", type=Path, default=HERE / "shelf-colour.json")
    args = parser.parse_args()
    result = score_pair(
        args.run.resolve(), args.camera.resolve(), baseline.select_device(args.device)
    )
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
