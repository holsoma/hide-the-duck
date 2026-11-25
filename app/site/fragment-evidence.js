(() => {
  "use strict";

  const resultsURL = new URL("assets/fragment-loss.json", document.currentScript.src);

  function showShelfColour(host, check) {
    if (!check?.rows?.length) return;
    const baseline = check.rows.find(row => row.model === "B1");
    const models = check.rows.filter(row => row.model !== "B1");
    if (!baseline || !models.length) return;
    function range(colour) {
      const values = models.map(model => model[colour].confidence);
      return Math.min(...values).toFixed(3) + " to " + Math.max(...values).toFixed(3);
    }
    const paragraph = host.querySelector("[data-shelf-colour]");
    paragraph.textContent = `After training, we checked the original yellow duck and the blue edit on one shelf photograph, keeping the scene and label fixed. B1 scored the yellow duck ${baseline.yellow.confidence.toFixed(3)} and the blue duck ${baseline.blue.confidence.toFixed(3)}. Across the ${models.length} fine-tuned models, scores ranged from ${range("yellow")} for yellow and ${range("blue")} for blue.`;
    paragraph.hidden = false;
  }

  function showMeasurements(host, study) {
    const selector = host.querySelector("select");
    const table = host.querySelector("table");
    const seeds = [...new Set(study.rows.map(row => row.seed))].sort((a, b) => a - b);
    for (const seed of seeds) selector.add(new Option(String(seed), String(seed)));

    function selectPair() {
      const pair = study.rows.filter(row => row.seed === Number(selector.value));
      const models = [study.baseline, ...["Standard", "Small-box weighted"].map(arm => pair.find(row => row.arm === arm))];
      const measures = [
        ["Bicycle cover score", model => model.bicycle.toFixed(3)],
        ["Between poles score", model => model.poles.toFixed(3)],
        ["Previously found hidden-head ducks retained", model => model.head_hits_retained + "/8"],
        ["Diagnostic ducks found", model => model.diag_found + "/75"],
        ["Diagnostic false boxes", model => model.diag_fp],
        ["Validation ducks found", model => model.val_found + "/44"],
        ["Validation false boxes", model => model.val_fp],
        ["Release checks", model => model === study.baseline ? "Reference" : (model.passes ? "Passed" : "Failed")]
      ];
      table.caption.textContent = "Recorded measurements for seed " + selector.value;
      const body = table.tBodies[0];
      body.replaceChildren();
      for (const [label, format] of measures) {
        const row = body.insertRow();
        const heading = document.createElement("th");
        heading.scope = "row";
        heading.textContent = label;
        row.append(heading);
        for (const model of models) row.insertCell().textContent = format(model);
      }
    }
    selectPair();
    selector.addEventListener("change", selectPair);
  }

  async function mount(host) {
    host.innerHTML = `<h3>Does weighting small boxes help B1 detect the labelled fragments?</h3>
      <p>B1 placed boxes over both labelled fragments, but their scores fell below the detection threshold of 0.25. At detector input, the fragment behind the bicycle cover measured about 50 × 24 pixels and the one between the poles measured 34 × 66. The annotation notes flag both identities as uncertain. Only 1 of 21 labelled synthetic ducks met our cut-off of 2,304 square pixels, compared with 40 of 117 real training ducks before augmentation.</p>
      <p>For each of three random seeds, two copies of B1 trained for two passes over the same 125 real and 40 synthetic images. The first used the usual training loss. The second doubled the classification error contribution for predictions matched to small labelled ducks.</p>
      <p>A 50 × 24 pixel training box covers 1,200 square pixels. If a matched prediction contributed 0.30 to the classification loss, it contributed 0.60 under the new rule. An 80 × 60 box covers 4,800 square pixels, so its contribution stayed at 0.30 for the same error. The area was measured after resizing and augmentation. Small, fully visible ducks could qualify too.</p>
      <p>The multiplier changed how strongly those examples influenced a training update. Both versions used the usual penalties for box position and background predictions, and both still required a score of 0.25 to report a duck. The bicycle and poles photos were used to evaluate the result.</p>
      <div class="fragment-decision" aria-live="polite"><strong>Training decision</strong>
        <p data-decision>Loading the paired training results…</p><p data-next></p></div>
      <figure class="fragment-cases" hidden>
        <a target="_blank" rel="noopener"><img alt="The retrained model detected the labelled bicycle fragment that original B1 missed. Original B1 detected the blue duck on the shelf, which the retrained model missed."></a>
        <figcaption>Original B1 and B1 trained on real and synthetic images with the standard loss, using the first registered seed (17). Both detectors use the same 0.25 threshold. The duck in the shelf photo was digitally recoloured blue in diagnostic v2. Select the image to enlarge it.</figcaption>
      </figure>
      <p data-shelf-colour hidden></p>
      <details hidden><summary>Compare the three paired runs</summary>
        <p>Each pair used the same random seed. To take a training method forward, all three runs had to detect at least one target fragment, keep the other eight hidden-head detections, find at least 72 diagnostic ducks with at most 16 false boxes, and find at least 40 validation ducks with at most six false boxes.</p>
        <label>Training seed <select></select></label>
        <table><caption></caption><thead><tr><th scope="col">Measure</th><th scope="col">Original B1</th><th scope="col">Standard loss</th><th scope="col">Weighted loss</th></tr></thead><tbody></tbody></table>
      </details>
      <p class="fragment-source">We reused the diagnostic and validation photos during development. Testing on independent capture setups would show whether the result carries over. <a>Open the experiment data (JSON)</a></p>`;
    host.querySelector(".fragment-source a").href = resultsURL.href;
    try {
      const response = await fetch(resultsURL);
      if (!response.ok) throw Error("Missing experiment data");
      const study = await response.json();
      showMeasurements(host, study);
      showShelfColour(host, study.exploratory_shelf_colour);
      host.querySelector("[data-decision]").textContent = study.decision;
      host.querySelector("[data-next]").textContent = study.next_step;
      host.querySelector("details").hidden = false;
      const cases = host.querySelector(".fragment-cases");
      const image = cases.querySelector("img");
      image.addEventListener("load", () => { cases.hidden = false; }, {once:true});
      image.src = new URL("fragment-cases.jpg", resultsURL).href;
      cases.querySelector("a").href = image.src;
    } catch {
      host.querySelector("[data-decision]").textContent = "The recorded experiment could not be loaded. Open the data link below or reload the page.";
    }
  }

  window.FragmentEvidence = {mount};
  const section = document.getElementById("fragment-loss");
  if (section) mount(section);
})();
