"""Summarise all six registered runs and apply their recipe-level decision rule."""

import argparse
import json
import math
from pathlib import Path

from hide_duck.detection.diagnostic import SETTINGS

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ARMS = {"standard": "Standard", "weighted": "Small-box weighted"}
LIBRARY_SHELF = "ab5933de1f8453c924c6937f3fa1eddcbc4c31e16508b4a0915660af51990ccd"


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def check(condition, message):
    if not condition:
        raise ValueError(message)


def inspect_scores(run, name, result, plan, original_hits, reference_objects):
    """Reconcile aggregate results with each photo and the two registered target IDs."""
    per_image = read(run / f"{name}-per-image.json")
    row = {"checkpoint_sha256": result["weights"]}
    for split, short in [("diagnostic", "diag"), ("validation", "val")]:
        records = per_image[split]
        reference = reference_objects[split]
        by_id = {r["image_id"]: r for r in records}
        check(len(records) == len(by_id), f"Duplicate {split} image in {name}.")
        objects = {ident: r["objects"] for ident, r in by_id.items()}
        check(objects == reference, f"{split} image IDs or label counts differ for {name}.")
        head_hits = {
            ident
            for ident, r in by_id.items()
            if r["primary_category"] == "head-occluded" and r["tp"]
        }
        found = sum(r["tp"] for r in records)
        false_boxes = sum(r["fp"] for r in records)
        summary = result[split]
        check(
            (found, false_boxes) == (summary["found"], summary["false_boxes"]),
            f"Totals differ for {name} {split}.",
        )
        check(
            head_hits == set(summary["head_hits"]),
            f"Hidden-head detections differ for {name} {split}.",
        )
        row.update({f"{short}_found": found, f"{short}_fp": false_boxes})
        if split == "diagnostic":
            row["head_hits_retained"] = len(original_hits & head_hits)
            row["previous_head_hits_lost"] = sorted(original_hits - head_hits)
            row["recovered"] = []
            for key, ident in plan["target_ids"].items():
                score = summary["target_scores"][key]
                check(
                    math.isfinite(score) and 0 <= score <= 1,
                    f"Invalid target score for {name} {key}.",
                )
                recovered = score >= SETTINGS["confidence"]
                check(
                    by_id[ident]["objects"] == 1 and by_id[ident]["tp"] == int(recovered),
                    f"Target score and match disagree for {name} {key}.",
                )
                row[key] = score
                if recovered:
                    row["recovered"].append(key)
    row["passes"] = (
        bool(row["recovered"])
        and row["head_hits_retained"] == len(original_hits)
        and row["diag_found"] >= 72
        and row["diag_fp"] <= 16
        and row["val_found"] >= 40
        and row["val_fp"] <= 6
    )
    check(
        set(row["recovered"]) == set(result["recovered"]) and row["passes"] == result["passes"],
        f"Release decision differs for {name}.",
    )
    return row


def recipe_decision(pairs):
    passed = {arm: sum(pair[arm]["passes"] for pair in pairs) for arm in ARMS}
    eligible = [arm for arm in ARMS if passed[arm] == len(pairs)]
    weighted_wins = sum(
        len(p["weighted"]["recovered"]) > len(p["standard"]["recovered"]) for p in pairs
    )
    if len(eligible) == 2:
        winner = "weighted" if weighted_wins > len(pairs) / 2 else "standard"
    else:
        winner = next(iter(eligible), None)
    if winner:
        decision = f"Advance the {ARMS[winner].lower()} loss to an independent-scene test."
        next_step = (
            "Freeze the recipe and the release rule. Compare the candidate and B1 on newly "
            "collected capture groups with reviewed labels before deciding on deployment."
        )
    else:
        rows = [row for pair in pairs for row in pair.values()]
        decision = (
            "Keep B1 in use. Neither training method met the release rule across all three seeds."
        )
        if all(
            row["recovered"] == ["bicycle"] and LIBRARY_SHELF in row["previous_head_hits_lost"]
            for row in rows
        ):
            decision = (
                "All six models detected the labelled bicycle fragment, missed the poles fragment "
                "and lost the duck B1 had found behind a library shelf. Keep B1 in use."
            )
        if all(p["weighted"]["val_fp"] > p["standard"]["val_fp"] for p in pairs):
            decision += " The weighted loss produced more validation false boxes than the standard loss in every pair."
        next_step = (
            "Have a second reviewer check the bicycle and poles labels against the other photos "
            "in each series. Both labels mark uncertain fragments. For the next standard-loss "
            "comparison, replace eight large synthetic duck images with four small ducks "
            "behind narrow obstructions and four partly visible bodies behind shelf-like edges. "
            "Build them from training scenes. Keep the real photos, duck-free images, seeds and "
            "training budget fixed, and check whether the shelf and bicycle detections coexist."
        )
    return {
        "decision": decision,
        "next_step": next_step,
        "recipe_pass_counts": {ARMS[k]: n for k, n in passed.items()},
        "weighted_pairs_with_more_targets": weighted_wins,
        "recipe_for_independent_test": ARMS[winner] if winner else None,
    }


def summarise(run):
    registration = read(run / "registration.json")
    plan = registration["plan"]
    check(plan == read(HERE / "protocol.json"), "Registration differs from the protocol.")
    comparison = read(run / "comparison.json")
    seeds = plan["seeds"]
    check(
        set(comparison) == {"B1", *(f"{arm}-{seed}" for seed in seeds for arm in ARMS)},
        "Expected B1 and all six completed runs.",
    )
    b1 = comparison["B1"]
    check(b1["weights"] == plan["baseline_sha256"], "Unexpected B1 checkpoint.")
    original_hits = set(b1["diagnostic"]["head_hits"])
    check(len(original_hits) == 8, "Expected eight original hidden-head detections.")
    records = read(run / "B1-per-image.json")
    objects = {
        split: {r["image_id"]: r["objects"] for r in records[split]}
        for split in ("diagnostic", "validation")
    }
    sizes = {
        split: {"photos": len(counts), "ducks": sum(counts.values())}
        for split, counts in objects.items()
    }
    check(
        sizes
        == {"diagnostic": {"photos": 80, "ducks": 75}, "validation": {"photos": 50, "ducks": 44}},
        "Unexpected evaluation sets.",
    )
    baseline = inspect_scores(run, "B1", b1, plan, original_hits, objects)
    pairs = []
    rows = []
    for seed in seeds:
        pair = {}
        for arm, label in ARMS.items():
            name = f"{arm}-{seed}"
            receipt = read(run / f"{name}-training.json")
            result = comparison[name]
            check(
                (receipt["weights"], receipt["seed"], receipt["multiplier"])
                == (result["weights"], seed, plan["arms"][arm]),
                f"Training receipt differs for {name}.",
            )
            epochs = plan["epochs"]
            images = plan["training_images_per_epoch"]
            batches = epochs * math.ceil(images / plan["batch_size"])
            check(
                (receipt["batches"], receipt["optimiser_updates"], receipt["sample_draws"])
                == (batches, batches, epochs * images),
                f"Training budget differs for {name}.",
            )
            terms = receipt.get("weighted_positive_terms", 0)
            all_terms = receipt.get("all_positive_terms")
            if arm == "weighted":
                check(0 < terms < all_terms, f"Missing weighted positive terms for {name}.")
            row = inspect_scores(run, name, result, plan, original_hits, objects)
            row.update(
                seed=seed,
                arm=label,
                multiplier=receipt["multiplier"],
                batches=batches,
                optimiser_updates=receipt["optimiser_updates"],
                sample_draws=receipt["sample_draws"],
                weighted_positive_terms=terms,
                all_positive_terms=all_terms,
                augmented_inputs_sha256=receipt["augmented_inputs_sha256"],
            )
            pair[arm] = row
            rows.append(row)
        check(
            pair["standard"]["augmented_inputs_sha256"]
            == pair["weighted"]["augmented_inputs_sha256"],
            f"Unmatched training inputs for seed {seed}.",
        )
        pairs.append(pair)
    return {
        "question": plan["question"],
        **recipe_decision(pairs),
        "rows": rows,
        "baseline": baseline,
        "evaluation": {**SETTINGS, **sizes, "baseline_head_hit_ids": sorted(original_hits)},
        "training_images": {"real": 125, "synthetic": 40},
        "protocol": plan,
        "provenance": {k: v for k, v in registration.items() if k != "plan"},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=ROOT / "outputs/b1-visible-fragment-paired")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--colour-check", type=Path, help="Optional subsequent study of the shelf photo"
    )
    args = parser.parse_args()
    summary = summarise(args.run)
    if args.colour_check:
        colour = read(args.colour_check)
        archived = read(args.run / "comparison.json")
        check(
            {r["model"]: r["checkpoint_sha256"] for r in colour["rows"]}
            == {name: r["weights"] for name, r in archived.items()}
            and colour["photo"]["diagnostic_png_sha256"] == LIBRARY_SHELF
            and colour["settings"] == SETTINGS,
            "The shelf check must use the same checkpoints, photo and scoring settings.",
        )
        summary["exploratory_shelf_colour"] = colour
        if summary["recipe_for_independent_test"] is None and all(
            r["yellow"]["found"] and r["blue"]["found"] == (r["model"] == "B1")
            for r in colour["rows"]
        ):
            summary["next_step"] = (
                "First, have a second reviewer check the provisional bicycle and poles labels "
                "against the other photos in each series. Then test colour with the standard loss. "
                "Create two 40-image synthetic batches with 32 images in common. In the other eight "
                "training scenes, use yellow or blue versions of partly hidden ducks at the poles and shelf sizes. "
                "Keep their positions, obstructions, backgrounds and training settings identical. "
                "Check whether the model keeps the bicycle and shelf detections together, then "
                "test the result on independent scenes."
            )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
