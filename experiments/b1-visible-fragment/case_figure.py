"""Render the bicycle gain and library-shelf loss from the frozen diagnostic images."""

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from hide_duck.detection import baseline, compare, diagnostic

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = ROOT / "data/diagnostic/v2"
ASSETS = ROOT / "app/site/assets"
RUN = ROOT / "outputs/b1-visible-fragment-paired"
CASES = (
    (
        "Bicycle cover (provisional label)",
        "c4f74fa66e53657c96fe19aaef7cf8a71fb4ec2de00c7dd6770bda570a16b9ae",
    ),
    (
        "Library shelf (digitally recoloured)",
        "ab5933de1f8453c924c6937f3fa1eddcbc4c31e16508b4a0915660af51990ccd",
    ),
)

# Coordinates are scaled identically for both models within each row.
PANEL_W, PANEL_H = 456, 240
PANEL_X = (16, 488)
PAPER, INK = "#f2f2e8", "#182a25"
LABEL, MODEL = "#61e3e3", "#ffa844"


def load_proposals(run, device, records):
    protocol = json.loads((HERE / "protocol.json").read_bytes())
    training = json.loads((run / "standard-17-training.json").read_bytes())
    if training["seed"] != 17 or training["multiplier"] != 1:
        raise ValueError("The case comparison requires seed 17 and the standard loss.")
    checkpoints = (
        ("B1", ROOT / "checkpoints/b1.pt", protocol["baseline_sha256"], (0, 1)),
        ("standard-17", run / "standard-17/weights/last.pt", training["weights"], (1, 0)),
    )
    models = []
    factory = baseline._model_factory(run)
    for name, weights, digest, expected_hits in checkpoints:
        if baseline._hash_file(weights) != digest:
            raise ValueError(f"Wrong checkpoint for {name}")
        predictions = compare._predictions(
            factory(str(weights)),
            {"dataset_root": str(DATA), "records": records},
            diagnostic.SETTINGS,
            device,
            skip_degenerate=True,
        )
        stats = compare.fixed_metrics(records, predictions, diagnostic.SETTINGS["confidence"])
        saved = json.loads((run / f"{name}-per-image.json").read_bytes())["diagnostic"]
        saved_by_id = {row["image_id"]: row for row in saved}
        proposals = []
        for rec, row, prediction, hits in zip(
            records, stats["per_image"], predictions, expected_hits, strict=True
        ):
            if row != saved_by_id[rec["id"]] or row["tp"] != hits or len(rec["boxes"]) != 1:
                raise ValueError(
                    f"Outcome differs from the recorded {name} result on {rec['originalName']}"
                )
            eligible = [
                p
                for p in prediction["detections"]
                if compare._iou(rec["boxes"][0], p["box"]) >= diagnostic.SETTINGS["match_iou"]
            ]
            # Include below-threshold proposals for the labelled duck, exactly as in run.score.
            best = max(eligible, key=lambda p: p["confidence"])
            if (best["confidence"] >= diagnostic.SETTINGS["confidence"]) != bool(hits):
                raise ValueError("Proposal confidence disagrees with the fixed-threshold result.")
            proposals.append(best)
            print(name, rec["originalName"], json.dumps(best))
        models.append(proposals)
    return models


def outline(draw, box, *, label):
    x1, y1, x2, y2 = box
    if label:
        # Dashes stay visible over a close-fitting solid model box.
        for width, colour in ((5, "#202724"), (3, LABEL)):
            for x in range(x1, x2, 18):
                for y in (y1, y2):
                    draw.line((x, y, min(x + 10, x2), y), fill=colour, width=width)
            for y in range(y1, y2, 18):
                for x in (x1, x2):
                    draw.line((x, y, x, min(y + 10, y2)), fill=colour, width=width)
    else:
        draw.rectangle((x1 - 1, y1 - 1, x2 + 1, y2 + 1), outline="#202724", width=7)
        draw.rectangle(box, outline=MODEL, width=4)


def render(records, models, output):
    heading = ImageFont.truetype(str(ASSETS / "fonts/BarlowCondensed-Bold.ttf"), 44)
    caption = ImageFont.truetype(str(ASSETS / "fonts/DMSans.ttf"), 32)
    key = ImageFont.truetype(str(ASSETS / "fonts/DMSans.ttf"), 30)
    figure = Image.new("RGB", (960, 830), PAPER)
    draw = ImageDraw.Draw(figure)
    for x, name in zip(PANEL_X, ("Original B1", "B1 + mixed training"), strict=True):
        draw.text((x, 6), name, font=heading, fill=INK, anchor="lt")
    for index, ((title, _), rec) in enumerate(zip(CASES, records, strict=True)):
        top = 64 + index * 356
        draw.line((16, top, 944, top), fill="#909988", width=2)
        draw.text((16, top + 12), title, font=caption, fill=INK, anchor="lt")
        x1, y1, x2, y2 = rec["boxes"][0]
        crop_w = round(max((x2 - x1) * 2.3, (y2 - y1) * 1.8 * PANEL_W / PANEL_H))
        crop_h = round(crop_w * PANEL_H / PANEL_W)
        left = max(0, min(rec["width"] - crop_w, (x1 + x2 - crop_w) // 2))
        upper = max(0, min(rec["height"] - crop_h, (y1 + y2 - crop_h) // 2))
        with Image.open(DATA / rec["imagePath"]) as photo:
            crop = photo.convert("RGB").crop((left, upper, left + crop_w, upper + crop_h))
            crop = crop.resize((PANEL_W, PANEL_H), Image.Resampling.LANCZOS)
        for x, proposals in zip(PANEL_X, models, strict=True):
            proposal = proposals[index]
            panel = crop.copy()
            panel_draw = ImageDraw.Draw(panel)
            for box, label in ((proposal["box"], False), (rec["boxes"][0], True)):
                mapped = (
                    round((box[0] - left) * PANEL_W / crop_w),
                    round((box[1] - upper) * PANEL_H / crop_h),
                    round((box[2] - left) * PANEL_W / crop_w),
                    round((box[3] - upper) * PANEL_H / crop_h),
                )
                outline(panel_draw, mapped, label=label)
            figure.paste(panel, (x, top + 58))
            score = proposal["confidence"]
            result = "Accepted" if score >= diagnostic.SETTINGS["confidence"] else "Below threshold"
            draw.text(
                (x, top + 310), f"{score:.3f}   {result}", font=caption, fill=INK, anchor="lt"
            )
    draw.line((16, 776, 944, 776), fill="#909988", width=2)
    outline(draw, (18, 791, 62, 817), label=True)
    draw.text((75, 789), "Label", font=key, fill=INK, anchor="lt")
    outline(draw, (224, 791, 268, 817), label=False)
    draw.text((281, 789), "Model proposal", font=key, fill=INK, anchor="lt")
    draw.text((944, 789), "Confidence threshold 0.25", font=key, fill=INK, anchor="rt")
    figure.save(output, quality=92, optimize=True, subsampling=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=RUN)
    parser.add_argument("--device", default="auto")
    parser.add_argument("--out", type=Path, default=ASSETS / "fragment-cases.jpg")
    args = parser.parse_args()
    manifest = json.loads((DATA / "dataset-manifest.json").read_bytes())
    protocol = json.loads((HERE / "protocol.json").read_bytes())
    if manifest["dataset_fingerprint"] != protocol["diagnostic_dataset"]:
        raise ValueError("Expected diagnostic v2")
    by_id = {r["id"]: r for r in manifest["records"]}
    records = [by_id[ident] for _, ident in CASES]
    for rec in records:
        if (
            baseline._hash_file(DATA / rec["imagePath"]) != rec["id"]
            or baseline._hash_file(DATA / rec["labelPath"]) != rec["label_sha256"]
        ):
            raise ValueError("The case image or label differs from the release")
    models = load_proposals(args.run.resolve(), baseline.select_device(args.device), records)
    render(records, models, args.out)


if __name__ == "__main__":
    main()
