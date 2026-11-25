"""Publish a public, aggregate-only W&B comparison from the saved B1 evaluation."""

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from hide_duck.config import load_environment

ROOT = Path(__file__).resolve().parents[2]
RECEIPT = Path(__file__).with_name("report-reference.json")
PROJECT = "hide-the-duck-b1-synthetic-comparison"
TITLE = "B1 before and after synthetic fine-tuning"
LABELS = {"B1": "Original B1", "revised-40": "B1 fine-tuned on 40 synthetic images"}
SPLITS = {"diagnostic": "Diagnostic", "validation": "Validation"}


def verified_comparison():
    record = json.loads((ROOT / "app/site/assets/demo-run.json").read_bytes())
    trial = ROOT / "outputs/b1-eight-replacements-review/trial/comparison.json"
    raw = json.loads(trial.read_bytes())
    evidence = {}
    for role in LABELS:
        registered = record["models"][role]
        model = raw[role]
        if model["checkpoint_sha256"] != registered["weights_sha256"]:
            raise ValueError(f"Checkpoint mismatch for {role}")
        head_hits = sum(row["hit"] for row in model["diagnostic"]["target_instances"].values())
        if head_hits != registered["head_occluded_found"]:
            raise ValueError(f"Head-obscured result mismatch for {role}")
        metrics = {"hidden_heads_found": head_hits}
        for split in SPLITS:
            results = model[split]
            expected = registered[split]
            rows = results["per_image"]
            if (
                any(results["counts"][k] != v for k, v in expected.items())
                or len({r["id"] for r in rows}) != expected["images"]
                or any(sum(r[k] for r in rows) != expected[k] for k in ("tp", "fp", "fn"))
            ):
                raise ValueError(f"Saved counts disagree for {role} on {split}")
            tp, fp, fn = expected["tp"], expected["fp"], expected["fn"]
            metrics.update(
                {
                    f"{split}_false_boxes": fp,
                    f"{split}_ducks_found": tp,
                    f"{split}_precision_pct": 100 * tp / (tp + fp),
                    f"{split}_recall_pct": 100 * tp / (tp + fn),
                }
            )
        evidence[role] = metrics
    paired = {}
    for split in SPLITS:
        before, after = [{r["id"]: r for r in raw[role][split]["per_image"]} for role in LABELS]
        if before.keys() != after.keys():
            raise ValueError("The two checkpoints must score identical images.")
        changes = [after[i]["fp"] - before[i]["fp"] for i in before]
        paired[split] = (sum(delta < 0 for delta in changes), sum(delta > 0 for delta in changes))
    return record, evidence, paired


def report_blocks(wr, entity, record, evidence, paired):
    runset = wr.Runset(
        entity=entity,
        project=PROJECT,
        name="Same images and operating threshold",
        filters=f"Config('comparison') == '{record['run_id']}'",
    )
    panels = []
    for i, (title, metrics, axis, maximum) in enumerate(
        (
            (
                "False boxes",
                ["diagnostic_false_boxes", "validation_false_boxes"],
                "False boxes",
                20,
            ),
            (
                "Ducks found",
                ["diagnostic_ducks_found", "validation_ducks_found"],
                "Ducks found",
                80,
            ),
            (
                "Diagnostic precision and recall",
                ["diagnostic_precision_pct", "diagnostic_recall_pct"],
                "Percent",
                100,
            ),
            (
                "Validation precision and recall",
                ["validation_precision_pct", "validation_recall_pct"],
                "Percent",
                100,
            ),
        )
    ):
        panels.append(
            wr.BarPlot(
                title=title,
                metrics=metrics,
                orientation="h",
                title_x=axis,
                range_x=(0, maximum),
                aggregate=False,
                layout=wr.Layout(x=(i % 2) * 12, y=(i // 2) * 6, w=12, h=6),
            )
        )
    body = [
        "| Evaluation | Model | Ducks found | False boxes | Precision | Recall |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for split, label in SPLITS.items():
        for role, name in LABELS.items():
            m = evidence[role]
            objects = record["models"][role][split]["objects"]
            body.append(
                f"| {label} | {name} | {m[split + '_ducks_found']}/{objects} | "
                f"{m[split + '_false_boxes']} | {m[split + '_precision_pct']:.1f}% | "
                f"{m[split + '_recall_pct']:.1f}% |"
            )
    fewer, more = paired["validation"]
    return [
        wr.MarkdownBlock(
            text="The copy of B1 fine-tuned on 40 synthetic images produced "
            "**12 false boxes**, compared with **16 for the original B1**, on the "
            "same 80 diagnostic photos. Both found **71 of 75 ducks**. The smaller "
            "false-box count warrants checking on new scenes."
        ),
        wr.PanelGrid(runsets=[runset], panels=panels),
        wr.MarkdownBlock(
            text="## Evaluation at confidence 0.25\n\n"
            + "\n".join(body)
            + "\n\nBoth detectors used 640-pixel input, NMS IoU 0.70 and a "
            "one-to-one box match at IoU 0.50. Precision measures the share of "
            "reported boxes that matched a labelled duck. Recall measures the "
            "share of labelled ducks found."
        ),
        wr.MarkdownBlock(
            text="## What changed from photo to photo?\n\n"
            f"{paired['diagnostic'][0]} diagnostic photos had fewer false boxes "
            f"and {paired['diagnostic'][1]} had more. Both checkpoints detected "
            "eight of ten head-obscured ducks. Both missed the bicycle and poles "
            "examples. Three of ten duck-free diagnostic photos triggered each "
            f"checkpoint. On validation, {fewer} photo had fewer false boxes and "
            f"{more} had more. Each model produced six in total."
        ),
        wr.MarkdownBlock(
            text="## What the comparison supports\n\nThe baseline used real "
            "training photos. Its fine-tuned copy used 40 synthetic training "
            "images, including one replacement made with a naturally obscured "
            "fragment from a real training photo and a FLUX-edited background. "
            "Both checkpoints scored the same 80 diagnostic and 50 validation "
            "photos. Seven diagnostic photos contain digitally recoloured ducks. "
            "The synthetic labels and diagnostic annotations await independent "
            "review. These measurements come from development data. A separate "
            "rehearsal produced 13 diagnostic false boxes. The sealed test remains "
            "unused. The release rule required recovering a missed head-obscured "
            "duck, so the project retained original B1."
        ),
    ]


def publish():
    import wandb_workspaces.reports.v2 as wr

    import wandb

    record, evidence, paired = verified_comparison()
    load_environment()
    entity = os.environ["WANDB_ENTITY"]
    api = wandb.Api(timeout=30)
    execute = api._service_api.execute_graphql
    project_args = {"entity": entity, "name": PROJECT}
    project = execute(
        "query($entity:String!, $name:String!) {project(entityName:$entity,name:$name){id access}}",
        project_args,
    )["project"]
    if project is None:
        execute(
            """mutation($input:UpsertModelInput!) {upsertModel(input:$input){project{id access}}}""",
            {
                "input": {
                    "name": PROJECT,
                    "entityName": entity,
                    "access": "USER_READ",
                    "description": "Public aggregate results for the B1 synthetic-image comparison.",
                }
            },
        )
    elif project["access"] != "USER_READ":
        raise ValueError(
            "An existing project has different permissions. Its visibility was preserved."
        )

    # Write only whitelisted aggregate values. These are imports of completed evaluations.
    # No experiment host, image files, environment, runtime logs or training code are uploaded.
    for role, label in LABELS.items():
        model = record["models"][role]
        key = model["weights_sha256"][:12]
        attrs = execute(
            """query($entity:String!, $name:String!, $key:String!) {
              project(entityName:$entity,name:$name){run(name:$key){state summaryMetrics}}}""",
            {**project_args, "key": key},
        )["project"]["run"]
        if attrs and attrs["state"] == "finished":
            stored = json.loads(attrs["summaryMetrics"])
            if any(stored.get(k) != v for k, v in evidence[role].items()):
                raise ValueError("The published run differs from the saved evaluation.")
            continue
        config = {
            "comparison": record["run_id"],
            "model": label,
            "weights_sha256": model["weights_sha256"],
            "synthetic_training_images": 0 if role == "B1" else 40,
        }
        settings = wandb.Settings(
            console="off",
            disable_git=True,
            disable_code=True,
            save_code=False,
            x_disable_meta=True,
            x_disable_stats=True,
            x_disable_machine_info=True,
            x_save_requirements=False,
            host="aggregate-evaluation",
            program="import-saved-metrics",
        )
        with wandb.init(
            entity=entity,
            project=PROJECT,
            id=key,
            resume="allow",
            name=label,
            job_type="recorded-evaluation",
            config=config,
            mode="online",
            dir=str(ROOT / "outputs"),
            settings=settings,
        ) as run:
            run.log(evidence[role])
    existing = json.loads(RECEIPT.read_bytes()) if RECEIPT.exists() else None
    if existing and (existing["entity"], existing["project"]) != (entity, PROJECT):
        raise ValueError("The report receipt belongs to a different destination.")
    if existing:
        report = wr.Report.from_url(existing["report_url"])
    else:
        prior = [r for r in api.reports(entity + "/" + PROJECT) if r.display_name == TITLE]
        if len(prior) > 1:
            raise ValueError("More than one report has this title. Restore the desired receipt.")
        report = (
            wr.Report.from_url(prior[0].url)
            if prior
            else wr.Report(entity=entity, project=PROJECT, title=TITLE)
        )
    report.description = "Original B1 and B1 fine-tuned on 40 synthetic images, evaluated on the same diagnostic and validation photos."
    report.width = "fluid"
    report.blocks = report_blocks(wr, entity, record, evidence, paired)
    report.save()
    url = report.url.replace("\\", "/")
    receipt = {
        "status": "published",
        "entity": entity,
        "project": PROJECT,
        "report_id": report.id,
        "title": TITLE,
        "report_url": url,
        "embed_url": url + "?view=embed",
        "published": existing["published"] if existing else datetime.now(timezone.utc).isoformat(),
        "comparison": record["run_id"],
        "checkpoint_sha256": {role: record["models"][role]["weights_sha256"] for role in LABELS},
    }
    RECEIPT.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf8")
    print(url)


if __name__ == "__main__":
    publish()
