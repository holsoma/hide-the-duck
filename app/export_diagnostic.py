"""Export completed diagnostic evidence to the existing GitHub Pages website."""

from __future__ import annotations

import argparse
import json
import shutil
from html import escape
from pathlib import Path

from hide_duck.tracking.diagnostic_report import load_results

ROOT = Path(__file__).resolve().parents[1]
RELEASE = "https://github.com/holsoma/hide-the-duck/releases/tag/diagnostic-80-v1"


def export(results: list[Path], report_url: str | None = None) -> Path:
    records = load_results(results)
    site = ROOT / "app/site"
    directory = site / "assets/diagnostic"
    directory.mkdir(parents=True, exist_ok=True)
    current = (site / "index.html").read_text("utf-8")
    header = current[current.index('    <header'):current.index('</header>')+9]
    header = header.replace(' aria-current="page"', '')
    header = header.replace('href="diagnostic.html"', 'href="diagnostic.html" aria-current="page"')
    rows, gallery, models = [], [], {}
    for source, result in zip(results, records):
        role = result["role"]
        models[role] = {k: result[k] for k in ("checkpoint_sha256", "ap", "fixed", "errors",
                                             "prediction_sha256", "completed_at", "provisional")}
        target = directory / role.lower()
        target.mkdir(exist_ok=True)
        for category, m in result["fixed"]["by_category"].items():
            if not m["images"]:
                continue
            recall = f"{m['recall']:.0%}" if m["recall"] is not None else "n/a"
            rows.append(f'<tr><th scope="row">{role} / {escape(category)}</th><td>{m["images"]}</td>'
                        f'<td>{m["objects"]}</td><td>{m["tp"]}</td><td>{m["fn"]}</td>'
                        f'<td>{m["fp"]}</td><td>{recall}</td></tr>')
        for example in result["examples"]:
            filename = Path(example["path"]).name
            shutil.copyfile(source.parent / example["path"], target / filename)
            category = example["primary_category"]
            label = f"{role} · {category} · shot {example['shot']}"
            misses, false = example["missed_objects"], example["false_boxes"]
            gallery.append(f'<figure data-category="{escape(category)}" data-misses="{misses}" '
                           f'data-false="{false}"><a href="assets/diagnostic/{role.lower()}/{filename}">'
                           f'<img src="assets/diagnostic/{role.lower()}/{filename}" loading="lazy" '
                           f'width="960" height="720" alt="{escape(label)}: {misses} missed, {false} false boxes">'
                           f'</a><figcaption><strong>{escape(label)}</strong><span>{misses} missed · '
                           f'{false} false boxes</span><small>{example["image_id"][:16]} / '
                           f'{escape(example["capture_group"][-8:])}</small></figcaption></figure>')
    first = records[0]
    summary = {"dataset_fingerprint": first["dataset_fingerprint"], "counts": first["counts"],
               "settings": first["settings"], "review_counts": first["review_counts"],
               "annotator_review": first["inventory"].get("annotator_review"), "models": models,
               "report_url": report_url, "release_url": RELEASE,
               "limitations": first["inventory"]["limitations"]}
    (directory / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", "utf-8")
    b0 = models.get("B0", models[next(iter(models))])
    m = b0["fixed"]["overall"]
    categories = sorted({e["primary_category"] for r in records for e in r["examples"]})
    options = ''.join(f'<option value="{escape(c)}">{escape(c)}</option>' for c in categories)
    links = f'<a class="text-link" href="{RELEASE}">Download images and annotations ↗</a>'
    if report_url:
        links += f'<a class="text-link" href="{escape(report_url)}">CoreWeave W&amp;B report ↗</a>'
    html = f'''<!doctype html><html lang="en-GB" data-theme="dark"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#13221c"><title>Hide the Duck | Diagnostic results</title>
<meta name="description" content="Measured B0 diagnostic failures on 80 real photographs: category counts and every prediction overlay.">
<link rel="icon" href="assets/favicon.svg"><link rel="stylesheet" href="styles.css"><link rel="stylesheet" href="workflow.css">
<link rel="stylesheet" href="diagnostic.css"><link rel="stylesheet" href="nav.css"><script src="site-shell.js" defer></script>
<script src="diagnostic.js" defer></script></head><body><a class="skip-link" href="#main">Skip to content</a>{header}
<main id="main" class="wrap"><section class="diagnostic-intro"><p class="section-tag">Diagnostic v1 / 16 November 2026</p>
<h1>B0 finds ordinary ducks.<br>Small and hidden ducks are harder.</h1>
<p class="diagnostic-lead">80 photographs. Ten recorded groups. The first measured error record for the saved baseline.</p>
<div class="diagnostic-metrics"><div><strong>{m['tp']}/{m['objects']}</strong><span>labelled instances detected</span></div>
<div><strong>{m['fn']}</strong><span>missed instances</span></div><div><strong>{m['false_positive_negative_images']}/{m['negative_images']}</strong>
<span>negative images with false boxes</span></div><div><strong>{b0['ap']['map50']:.1%}</strong><span>AP50 across confidence levels</span></div></div>
<p>Fixed counts use confidence 0.25 and overlap (IoU) of at least 0.50. AP50-95 is {b0['ap']['map50_95']:.1%}. These are diagnostic development results; the sealed final test has not been used.</p>
<div class="workflow-links">{links}<a class="text-link" href="assets/diagnostic/summary.json">Download results JSON ↗</a></div></section>
<section class="diagnostic-section" aria-labelledby="category-results"><h2 id="category-results">Where B0 misses ducks</h2>
<p>Each photograph has one primary category. Lighting, size, blur and visibility can still vary together. The table describes observed differences, not isolated causes.</p>
<div class="comparison-table-container"><table class="comparison-table"><caption class="visually-hidden">Diagnostic results by primary photo category</caption>
<thead><tr><th scope="col">Model / category</th><th scope="col">Images</th><th scope="col">Instances</th><th scope="col">Detected</th><th scope="col">Missed</th><th scope="col">False boxes</th><th scope="col">Recall</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div></section>
<section class="diagnostic-section"><h2>What these results establish</h2>
<p>Amos confirmed checking all 80 annotations. Independent review remains pending. The original notes document uncertain shapes, shared café setups across groups and one deliberately labelled mirror reflection. Ten recorded group IDs do not establish ten independent physical setups.</p>
<p>The collection has 75 labelled instances, including the reflection exception. Ordinary scenes achieved 19/20 detections. Small targets and hidden heads are candidates for further investigation after B1 is trained, not yet a reason to claim synthetic training will help.</p>
<p><strong>{'B1 has been evaluated on this same diagnostic version.' if 'B1' in models else 'B1 has not been trained or evaluated yet.'}</strong> The Mac runner checks 165 real training images and 50 real validation images, selects B1 using real validation, then evaluates B0 and B1 on the same diagnostic version and updates the report.</p></section>
<section class="diagnostic-section" aria-labelledby="image-evidence"><h2 id="image-evidence">Inspect every image</h2>
<p><span class="annotation-key">Cyan: annotation</span> · <span class="prediction-key">Orange: prediction at confidence 0.25 or above</span>. Select a photograph to open a larger overlay. Successes and failures are both retained.</p>
<div class="diagnostic-filters"><label>Category <select id="diagnostic-category"><option value="all">All categories</option>{options}</select></label>
<label>Outcome <select id="diagnostic-outcome"><option value="all">All images</option><option value="misses">Missed ducks</option><option value="false">False detections</option><option value="success">No matching errors</option></select></label>
<p id="diagnostic-count" role="status" aria-live="polite">{len(gallery)} images shown</p></div>
<div class="diagnostic-gallery">{''.join(gallery)}</div></section></main>
<footer class="wrap site-footer"><a class="wordmark" href="index.html">HIDE THE DUCK</a><a class="text-link" href="collection-plan.html#team-progress">Team progress ↗</a></footer></body></html>'''
    path = site / "diagnostic.html"
    path.write_text(html, "utf-8")
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", nargs="+", type=Path, required=True)
    parser.add_argument("--report-url")
    args = parser.parse_args()
    print(export(args.results, args.report_url))
