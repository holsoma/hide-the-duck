"""Run the pre-specified paired small-object loss ablation on the B1 development sets."""

import argparse
import csv
import gc
import hashlib
import json
import random
import shutil
from pathlib import Path

import numpy as np
import torch
import yaml

from hide_duck.data.dataset import validate_dataset
from hide_duck.detection import baseline, compare, diagnostic, finetune

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PROTOCOL = json.loads((HERE / "protocol.json").read_text("utf8"))
WEIGHTS = ROOT / "checkpoints/b1.pt"
REAL = ROOT / "data/b1-labelled-175-v1"
DIAG = ROOT / "data/diagnostic/v2"
SYNTH = ROOT / "outputs/b1-eight-replacements-review/b1-targeted-40-with-014/dataset"
CONFIG = ROOT / "configs/synthetic-finetune.yaml"


def audited(root, fingerprint, **options):
    audit = validate_dataset(root / "data.yaml", **options)
    if audit["dataset_fingerprint"] != fingerprint:
        raise ValueError(f"Unexpected data at {root}")
    return audit["records"]


def prepare(run, synth):
    real = audited(REAL, PROTOCOL["real_dataset"], require_real=True, require_review=True)
    synthetic = audited(
        synth,
        PROTOCOL["synthetic_dataset"],
        require_real=False,
        require_review=False,
        required_splits=("train",),
    )
    diag = audited(
        DIAG,
        PROTOCOL["diagnostic_dataset"],
        require_real=False,
        require_review=False,
        required_splits=("diagnostic",),
    )
    train = [r for r in real if r["split"] == "train"]
    val = [r for r in real if r["split"] == "val"]
    assert (len(train), len(synthetic), len(val), len(diag)) == (125, 40, 50, 80)
    assert all(r["split"] == "train" for r in synthetic)
    assert len({r["id"] for r in real + synthetic + diag}) == 295
    assert not (
        {r["captureGroup"] for r in train + synthetic} & {r["captureGroup"] for r in val + diag}
    )
    expected = set()
    for root, records in [(REAL, train + val), (synth, synthetic)]:
        for record in records:
            for field, digest in [("imagePath", "image_sha256"), ("labelPath", "label_sha256")]:
                dst = run / "dataset" / record[field]
                if dst in expected:
                    raise ValueError(f"Duplicate training or validation path: {dst}")
                expected.add(dst)
                dst.parent.mkdir(parents=True, exist_ok=True)
                if not dst.exists():
                    shutil.copyfile(root / record[field], dst)
                if baseline._hash_file(dst) != record[digest]:
                    raise ValueError(
                        f"Training or validation copy differs from release: {dst.name}"
                    )
    present = {p for p in (run / "dataset").rglob("*") if p.is_file() and p.suffix != ".cache"}
    if present != expected:
        raise ValueError("The staged training and validation folders contain unexpected files.")
    config = run / "data.yaml"
    config.write_text(
        yaml.safe_dump(
            {
                "path": str(run / "dataset"),
                "train": "images/train",
                "val": "images/val",
                "names": {0: "duck"},
            }
        ),
        "utf8",
    )
    return config, diag, val


def train_one(run, config, factory, device, seed, arm, multiplier):
    from fragment_loss import install_fragment_loss

    name = f"{arm}-{seed}"
    record_path = run / (name + "-training.json")
    last = run / name / "weights/last.pt"
    if record_path.is_file():
        record = json.loads(record_path.read_text("utf8"))
        if record["weights"] != baseline._hash_file(last):
            raise ValueError("Completed checkpoint identity changed.")
        return last, record
    if (run / name).exists():
        raise ValueError(f"Incomplete previous run at {run / name}; use a fresh output directory.")
    args = finetune._arguments(yaml.safe_load(CONFIG.read_text("utf8")), device)
    args.update(
        epochs=PROTOCOL["epochs"],
        seed=seed,
        lr0=PROTOCOL["learning_rate"],
        data=str(config),
        project=str(run),
        name=name,
        plots=False,
        val=False,
    )
    net = factory(str(WEIGHTS))
    start = {k: t.detach().cpu().clone() for k, t in net.model.state_dict().items()}
    order = hashlib.sha256()
    observed = {"batches": 0, "optimiser_updates": 0, "sample_draws": 0}
    cache = run / "paired-inputs" / str(seed)
    cache.mkdir(parents=True, exist_ok=True)

    def on_start(trainer):
        assert all(
            torch.equal(t.detach().cpu(), start[k]) for k, t in trainer.model.state_dict().items()
        )
        assert trainer.batch_size == PROTOCOL["batch_size"] and len(trainer.train_loader) == 21
        install_fragment_loss(trainer, multiplier=multiplier)
        original_preprocess = trainer.preprocess_batch

        def record_batch(batch):
            # Record the control's shuffled, augmented tensors. Feed these exact
            # bytes to its partner regardless of incidental loader RNG use.
            packet = cache / f"{observed['batches']:03d}.pt"
            if arm == "standard":
                batch = {k: batch[k] for k in ("img", "bboxes", "batch_idx", "cls", "im_file")}
                torch.save(batch, packet)
            else:
                batch = torch.load(packet, map_location="cpu", weights_only=True)
            for path in batch["im_file"]:
                order.update(Path(path).name.encode() + b"\n")
            for key in ("img", "bboxes", "batch_idx", "cls"):
                order.update(batch[key].detach().cpu().contiguous().numpy().tobytes())
            observed["sample_draws"] += len(batch["im_file"])
            observed["batches"] += 1
            return original_preprocess(batch)

        trainer.preprocess_batch = record_batch

        def after_update(optimizer, args, kwargs):
            observed["optimiser_updates"] += 1

        trainer.optimizer.register_step_post_hook(after_update)

    def seed_epoch(trainer):
        epoch_seed = seed + 1000 * trainer.epoch
        random.seed(epoch_seed)
        np.random.seed(epoch_seed)
        torch.manual_seed(epoch_seed)
        trainer.train_loader.generator.manual_seed(epoch_seed)
        trainer.train_loader.reset()

    def end_epoch(trainer):
        if arm == "weighted":
            loss = trainer.model.criterion
            observed["weighted_positive_terms"] = int(loss.weighted_terms.item())
            observed["all_positive_terms"] = int(loss.positive_terms.item())

    net.add_callback("on_train_start", on_start)
    net.add_callback("on_train_epoch_start", seed_epoch)
    net.add_callback("on_train_epoch_end", end_epoch)
    net.train(**args)
    assert (
        observed["batches"] == observed["optimiser_updates"] == 42
        and observed["sample_draws"] == 330
    )
    assert len(list(csv.DictReader((run / name / "results.csv").read_text().splitlines()))) == 2
    if arm == "weighted":
        assert 0 < observed["weighted_positive_terms"] < observed["all_positive_terms"]
    observed.update(
        seed=seed,
        multiplier=multiplier,
        weights=baseline._hash_file(last),
        augmented_inputs_sha256=order.hexdigest(),
    )
    baseline._write_json(record_path, observed)
    return last, observed


def score(factory, weights, folder, records, device):
    model = factory(str(weights))
    pred = compare._predictions(
        model,
        {"dataset_root": str(folder), "records": records},
        diagnostic.SETTINGS,
        device,
        skip_degenerate=True,
    )
    fixed = compare.fixed_metrics(records, pred, diagnostic.SETTINGS["confidence"])
    by_id = {r["image_id"]: r["detections"] for r in pred}
    target_scores = {}
    for name, ident in PROTOCOL["target_ids"].items():
        row = next((r for r in records if r["id"] == ident), None)
        if row is not None:
            assert len(row["boxes"]) == 1
            matching = [p for p in by_id[ident] if compare._iou(row["boxes"][0], p["box"]) >= 0.5]
            target_scores[name] = max((p["confidence"] for p in matching), default=0.0)
    counts = fixed["overall"]
    return {
        "found": counts["tp"],
        "false_boxes": counts["fp"],
        "target_scores": target_scores,
        "head_hits": [
            r["image_id"]
            for r in fixed["per_image"]
            if r["primary_category"] == "head-occluded" and r["tp"]
        ],
        "per_image": fixed["per_image"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "outputs/b1-visible-fragment-paired")
    parser.add_argument("--synthetic", type=Path, default=SYNTH)
    parser.add_argument("--device", default="auto")
    args = parser.parse_args()
    run = args.out.resolve()
    run.mkdir(exist_ok=True, parents=True)
    factory = baseline._model_factory(run)
    import ultralytics

    assert ultralytics.__version__ == finetune.ULTRALYTICS_VERSION
    assert baseline._hash_file(WEIGHTS) == PROTOCOL["baseline_sha256"]
    device = baseline.select_device(args.device)
    registry = {
        "plan": PROTOCOL,
        "device": device,
        "torch": str(torch.__version__),
        "ultralytics": ultralytics.__version__,
        "loss_code": baseline._hash_file(HERE / "fragment_loss.py"),
        "runner_code": baseline._hash_file(Path(__file__)),
        "training_config": baseline._hash_file(CONFIG),
    }
    if (run / "registration.json").exists() and json.loads(
        (run / "registration.json").read_text("utf8")
    ) != registry:
        raise ValueError("Run definition changed. Use a different output folder.")
    baseline._write_json(run / "registration.json", registry)
    config, diag, val = prepare(run, args.synthetic)
    checkpoints = {"B1": WEIGHTS}
    training = {}
    for seed in PROTOCOL["seeds"]:
        for arm, mult in PROTOCOL["arms"].items():
            tag = f"{arm}-{seed}"
            checkpoints[tag], training[tag] = train_one(
                run, config, factory, device, seed, arm, mult
            )
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        assert (
            training[f"standard-{seed}"]["augmented_inputs_sha256"]
            == training[f"weighted-{seed}"]["augmented_inputs_sha256"]
        )
    # All six checkpoints are frozen before this script opens the performance comparison.
    results = {}
    for tag, path in checkpoints.items():
        d = score(factory, path, DIAG, diag, device)
        v = score(factory, path, REAL, val, device)
        if tag == "B1":
            original_hits = set(d["head_hits"])
            assert (
                d["found"],
                d["false_boxes"],
                len(original_hits),
                v["found"],
                v["false_boxes"],
            ) == (71, 16, 8, 40, 6)
        recovered = [k for k, x in d["target_scores"].items() if x >= 0.25]
        passes = (
            bool(recovered)
            and original_hits.issubset(d["head_hits"])
            and d["found"] >= 72
            and d["false_boxes"] <= 16
            and v["found"] >= 40
            and v["false_boxes"] <= 6
        )
        paired = {k: r.pop("per_image") for k, r in [("diagnostic", d), ("validation", v)]}
        baseline._write_json(run / (tag + "-per-image.json"), paired)
        results[tag] = {
            "diagnostic": d,
            "validation": v,
            "recovered": recovered,
            "passes": passes,
            "weights": baseline._hash_file(path),
        }
        print(
            "RESULT",
            tag,
            d["target_scores"],
            d["found"],
            d["false_boxes"],
            v["found"],
            v["false_boxes"],
            passes,
            flush=True,
        )
    baseline._write_json(run / "comparison.json", results)


if __name__ == "__main__":
    main()
