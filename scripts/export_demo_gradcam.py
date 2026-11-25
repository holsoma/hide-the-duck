"""Export the four B1 Grad-CAM crops used in the static presenter workflow."""

import argparse
import json
from pathlib import Path

import cv2
import numpy as np
import torch
from PIL import Image
from ultralytics import YOLO
from ultralytics.data.augment import LetterBox
from ultralytics.utils.metrics import box_iou
from ultralytics.utils.nms import non_max_suppression
from ultralytics.utils.patches import imread

from hide_duck.detection import baseline, compare, diagnostic

ROOT = Path(__file__).resolve().parents[1]
CASES = [("bicycle", 4), ("poles", 7), ("pipe", 3), ("leaves", 6)]


def read(path):
    return json.loads(path.read_bytes())


def matching_prediction(record, predictions):
    (truth,) = record["boxes"]
    matches = (
        p
        for p in predictions[record["id"]]
        if compare._iou(truth, p["box"]) >= diagnostic.SETTINGS["match_iou"]
    )
    return max(matches, key=lambda p: p["confidence"])


def gradcam(model, rgb, box, saved_score, device):
    settings = diagnostic.SETTINGS
    size = settings["image_size"]
    h, w = rgb.shape[:2]
    gain = size / max(w, h)
    sx, sy = round(w * gain), round(h * gain)
    left, top = round((size - sx) / 2 - 0.1), round((size - sy) / 2 - 0.1)
    padded = LetterBox(size, auto=False)(image=rgb)
    tensor = torch.from_numpy(np.ascontiguousarray(padded.transpose(2, 0, 1))).to(device)
    decoded, raw = model(tensor[None].float().div(255).requires_grad_())
    truth = torch.tensor([box], device=device) * gain + torch.tensor(
        [left, top, left, top], device=device
    )
    detections, indices = non_max_suppression(
        decoded.detach().clone(),
        conf_thres=settings["confidence_floor"],
        iou_thres=settings["nms_iou"],
        max_det=settings["max_detections"],
        return_idxs=True,
    )
    matches = torch.where(box_iou(truth, detections[0][:, :4])[0] >= settings["match_iou"])[0]
    selected = matches[detections[0][matches, 4].argmax()]
    if abs(float(detections[0][selected, 4]) - saved_score) > 0.003:
        raise ValueError("The selected Grad-CAM target differs from the recorded B1 proposal.")
    anchor = int(indices[0].flatten()[selected])
    offset = 0
    for feature in raw["feats"]:
        offset += feature.shape[-2] * feature.shape[-1]
        if anchor < offset:
            break
    gradient = torch.autograd.grad(raw["scores"][0, 0, anchor], feature)[0]
    activation = (gradient.mean(dim=(2, 3), keepdim=True) * feature).sum(1).relu()[0]
    heat = cv2.resize(activation.detach().cpu().numpy(), (size, size))[
        top : top + sy, left : left + sx
    ]
    if heat.max() <= 0:
        raise ValueError("The selected target has no positive class activation.")
    return Image.fromarray(
        cv2.applyColorMap(np.uint8(heat / heat.max() * 255), cv2.COLORMAP_INFERNO)[:, :, ::-1]
    )


def export_case(key, group, model, device, args, photos, records, predictions, fixed):
    target = records[photos[group, 4]]
    clear = records[photos[group, 1]]
    source = args.data / target["imagePath"]
    if baseline._hash_file(source) != target["id"]:
        raise ValueError(f"Unexpected diagnostic image for {key}.")
    rgb = imread(str(source))[:, :, ::-1]
    height, width = rgb.shape[:2]
    if (width, height) != (target["width"], target["height"]):
        raise ValueError(f"Orientation differs from the {key} annotation.")
    (truth,) = target["boxes"]
    matched = matching_prediction(target, predictions)
    score = matched["confidence"]
    detected = score >= diagnostic.SETTINGS["confidence"]
    if fixed[target["id"]]["tp"] != int(detected):
        raise ValueError(f"The {key} detection status differs from the original report.")

    heat = gradcam(model, rgb, truth, score, device)
    x, y, right, bottom = truth
    cx, cy = (x + right) / 2, (y + bottom) / 2
    side = min(width, height, round(2.3 * max(right - x, bottom - y)))
    left, top = (
        min(max(0, round(cx - side / 2)), width - side),
        min(max(0, round(cy - side / 2)), height - side),
    )
    crop = [left, top, left + side, top + side]
    raw = Image.fromarray(rgb).resize((448, 448), Image.Resampling.LANCZOS, box=tuple(crop))
    heat_box = tuple(
        v * factor for v, factor in zip(crop, [heat.width / width, heat.height / height] * 2)
    )
    colour = heat.resize(raw.size, Image.Resampling.BILINEAR, box=heat_box)
    raw.save(args.output / f"{key}-fragment.jpg", quality=91)
    Image.blend(raw, colour, 0.55).save(args.output / f"{key}-gradcam.jpg", quality=91)
    # The UI projects both boxes from the original pixel coordinates into this same crop.
    return {
        "case": key,
        "group": group,
        "image_id": target["id"],
        "crop": crop,
        "annotation": truth,
        "reported_match": matched["box"] if detected else None,
        "score": score,
        "clear_score": matching_prediction(clear, predictions)["confidence"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--predictions", type=Path, required=True, help="Original B1 diagnostic predictions.json"
    )
    parser.add_argument("--weights", type=Path, default=ROOT / "checkpoints/b1.pt")
    parser.add_argument("--data", type=Path, default=ROOT / "data/diagnostic/v2")
    assets = ROOT / "app/site/assets"
    parser.add_argument("--output", type=Path, default=assets / "demo-diagnostic")
    args = parser.parse_args()
    index = read(assets / "demo-diagnostic/index.json")
    report = read(assets / "diagnostic/summary.json")
    b1 = report["models"]["B1"]
    manifest, preds = read(args.data / "dataset-manifest.json"), read(args.predictions)
    if not (
        b1["checkpoint_sha256"] == baseline._hash_file(args.weights) == preds["checkpoint_sha256"]
        and b1["prediction_sha256"] == baseline._hash_file(args.predictions)
        and manifest["dataset_fingerprint"]
        == index["dataset_fingerprint"]
        == preds["dataset_fingerprint"]
        == report["dataset_fingerprint"]
        and preds["settings"] == report["settings"] == diagnostic.SETTINGS
    ):
        raise ValueError(
            "Use the checkpoint, images and predictions from the published B1 diagnostic run."
        )
    device = "cuda:0" if torch.cuda.is_available() else "cpu"
    model = YOLO(str(args.weights)).model.to(device).float().eval().fuse(verbose=False)
    model.requires_grad_(False)
    photos = {(r["group"], r["shot"]): r["id"] for r in index["photos"]}
    records = {r["id"]: r for r in manifest["records"]}
    predictions = {r["image_id"]: r["detections"] for r in preds["images"]}
    fixed = {r["image_id"]: r for r in b1["fixed"]["per_image"]}
    args.output.mkdir(parents=True, exist_ok=True)
    cases = [
        export_case(key, group, model, device, args, photos, records, predictions, fixed)
        for key, group in CASES
    ]
    evidence = {
        "checkpoint_sha256": b1["checkpoint_sha256"],
        "threshold": report["settings"]["confidence"],
        "match_iou": report["settings"]["match_iou"],
        "cases": cases,
    }
    (args.output / "gradcam.json").write_text(
        json.dumps(evidence, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    main()
