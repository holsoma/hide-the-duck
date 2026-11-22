"""Local, read-only batch evaluation for the presenter dashboard."""

import hashlib
import json
import logging
import math
import threading
import uuid
from pathlib import Path

STAGES = {"diagnostic": ("B1",), "validation": ("B1", "candidate")}
CATEGORIES = {"ordinary", "low-light", "head-occluded", "body-occluded", "small-target", "clutter", "multiple-ducks"}
COUNTS = {"diagnostic": 80, "validation": 50}


def _digest(value):
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


class DemoRuns:
    def __init__(self, config_file, device="auto"):
        path = Path(config_file).resolve()
        self.config = json.loads(path.read_text("utf-8"))
        self.root = path.parent
        self.device = device
        self.lock = threading.Lock()
        self.job = None
        if not isinstance(self.config, dict):
            raise ValueError("Register the run as a JSON object")
        for key, filename in (("B1", "checkpoint"), ("candidate", "checkpoint"), ("diagnostic", "data"), ("validation", "data")):
            spec = self.config.get(key, {})
            if not isinstance(spec, dict) or not isinstance(spec.get(filename, ""), str):
                raise ValueError(f"Invalid registration for {key}")
        self.run_id = self.config["run_id"]
        self.confidence = self.config["confidence"]
        self.target = self.config["target_category"]
        if not isinstance(self.run_id, str) or not self.run_id.strip() or len(self.run_id) > 120:
            raise ValueError("Supply a run ID of up to 120 characters")
        if self.target not in CATEGORIES or type(self.confidence) not in (float, int) or not math.isfinite(self.confidence) or not 0 < self.confidence <= 1:
            raise ValueError("Supply a diagnostic condition and a confidence threshold in (0, 1]")

    def _ready(self, stage):
        dataset = self.config.get(stage, {})
        if not _digest(dataset.get("fingerprint")) or not (self.root / dataset.get("data", "")).is_file():
            return False
        for role in STAGES[stage]:
            model = self.config.get(role, {})
            if not _digest(model.get("sha256")) or not (self.root / model.get("checkpoint", "")).is_file():
                return False
        return stage == "diagnostic" or _digest(self.config.get("approved_batch_sha256"))

    def status(self):
        with self.lock:
            return {"run_id": self.run_id, "target_category": self.target, "confidence": self.confidence,
                    "identities": {"b1_sha256": self.config.get("B1", {}).get("sha256"),
                                   "candidate_sha256": self.config.get("candidate", {}).get("sha256"),
                                   "approved_batch_sha256": self.config.get("approved_batch_sha256"),
                                   "diagnostic": self.config.get("diagnostic", {}).get("fingerprint"),
                                   "validation": self.config.get("validation", {}).get("fingerprint")},
                    "available": {stage: self._ready(stage) for stage in STAGES},
                    "job": dict(self.job) if self.job else None}

    def start(self, stage):
        if stage not in STAGES or not self._ready(stage):
            raise ValueError("The registered models or data for this stage are unavailable.")
        with self.lock:
            if self.job and self.job["state"] == "running":
                raise RuntimeError("A scoring job is already running.")
            self.job = {"id": uuid.uuid4().hex, "stage": stage, "state": "running", "completed": 0,
                        "total": COUNTS[stage] * len(STAGES[stage])}
            job = dict(self.job)
        threading.Thread(target=self._work, args=(stage,), daemon=True).start()
        return job

    def _audit(self, stage):
        import yaml
        from hide_duck.data.dataset import validate_dataset
        from hide_duck.data.diagnostic import diagnostic_release_version
        spec = self.config[stage]
        path = self.root / spec["data"]
        split = "val" if stage == "validation" else "diagnostic"
        declared = yaml.safe_load(path.read_text("utf-8"))
        roles = set(declared) & {"train", "val", "diagnostic", "test"}
        allowed = ({"val"}, {"train", "val"}) if split == "val" else ({"diagnostic"},)
        if roles not in allowed:
            raise ValueError("Dataset roles do not match the selected scoring stage.")
        audit = validate_dataset(path, required_splits=(split,), require_real=split == "val",
                                 require_review=split == "val")
        if split == "diagnostic":
            diagnostic_release_version(audit)
        if audit["dataset_fingerprint"] != spec["fingerprint"]:
            raise ValueError("The dataset differs from the registered version.")
        records = [r for r in audit["records"] if r["split"] == split]
        if len(records) != COUNTS[stage]:
            raise ValueError("The registered split has an unexpected image count.")
        return audit, records

    def _work(self, stage):
        try:
            from hide_duck.detection import compare
            from hide_duck.detection.diagnostic import SETTINGS
            from hide_duck.detection.predict import _load_model, select_device
            audit, records = self._audit(stage)
            scores = {}
            device = select_device(self.device)
            for role in STAGES[stage]:
                spec = self.config[role]
                path = self.root / spec["checkpoint"]
                if hashlib.sha256(path.read_bytes()).hexdigest() != spec["sha256"]:
                    raise ValueError("Checkpoint identity differs from the registered version.")
                model = _load_model(path)
                if model.task != "detect" or model.names != {0: "duck"}:
                    raise ValueError("Expected the registered single-class duck detector.")
                predictions = []
                for record in records:
                    subset = {"dataset_root": audit["dataset_root"], "records": [record]}
                    predictions.extend(compare._predictions(model, subset, SETTINGS, device, skip_degenerate=True))
                    with self.lock:
                        self.job["completed"] += 1
                metrics = compare.fixed_metrics(records, predictions, self.confidence)
                categories = {category: {k: counts[k] for k in ("fn", "objects", "groups")}
                              for category, counts in metrics["by_category"].items() if counts["images"]}
                for category, counts in categories.items():
                    counts["groups_with_misses"] = len({row["capture_group"] for row in metrics["per_image"]
                                                        if row["primary_category"] == category and row["fn"]})
                ordinary = metrics["by_category"]["ordinary"]
                scores[role] = {"checkpoint_sha256": spec["sha256"], "categories": categories,
                                "target_misses": metrics["by_category"][self.target]["fn"],
                                "ordinary_detected": ordinary["tp"], "ordinary_objects": ordinary["objects"],
                                "false_boxes_on_negatives": sum(r["fp"] for r in metrics["per_image"] if not r["objects"])}
            with self.lock:
                self.job.update(state="complete", results=scores, dataset_fingerprint=audit["dataset_fingerprint"],
                                approved_batch_sha256=self.config.get("approved_batch_sha256"))
        except Exception:
            logging.exception("Presenter scoring failed")
            with self.lock:
                self.job.update(state="failed", message="Scoring failed. Check the dataset, checkpoint and local server log.")
