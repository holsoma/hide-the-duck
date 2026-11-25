/* Both diagrams use the project's stage names and numbers. */
(() => {
  "use strict";

  const assets = new URL("assets/demo-platforms/", document.currentScript.src);
  const steps = [
    {
      key: "input", title: "Working images",
      project: {owner: "Recorded input", text: "80 fixed diagnostic photos stand in for newly arrived field images."},
      industry: {owner: "Human + automation", text: "Reviewers label incoming images. Freeze one diagnostic batch. All training runs share B1, the real training photos, seeds and update budget."}
    },
    {
      key: "diagnose", title: "Failure diagnosis",
      project: {owner: "Human + automation", text: "B1 scores the batch. We inspect the misses and choose small, partly hidden ducks for investigation.", tool: "coreweave"},
      industry: {owner: "Human + automation", text: "Analysts select occlusion and colour. Send the same scene plans and seeds to three parallel FLUX batches of hundreds of images each.", tool: "coreweave"}
    },
    {
      key: "generate", title: "Synthetic generation",
      project: {owner: "Automated", text: "FLUX produces tens of images. Eight proposed replacements target the missed fragments for a 40-image training batch."}
    },
    {
      key: "review", title: "Image and box review",
      project: {owner: "Human + automation", text: "One person selects images and corrects B1’s proposed boxes. Another approves, returns or withholds them in the replay."}
    },
    {
      key: "train", title: "Candidate training",
      project: {owner: "Automated", text: "Fine-tune B1 on the revised 40. A follow-up compares standard and weighted loss across three paired seeds."}
    },
    {
      key: "evaluate", title: "Candidate evaluation",
      project: {owner: "Automated", text: "Retest the two target fragments, earlier hits and false boxes on the 80 photos. Check all candidates on the same 50 validation photos."},
      industry: {owner: "Automated", text: "Retest B1 and all candidates on the same failures and separate validation set. Compare A with B for occlusion and B with C for colour."}
    },
    {
      key: "release", title: "Release decision",
      project: {owner: "Human decision", text: "Keep original B1. The revised 40 missed both targets. The independent final test stayed sealed."},
      industry: {owner: "Human approval", text: "Test the selected candidate once on an untouched holdout. The release owner reviews misses and false alarms, then approves or rejects deployment."}
    },
    {
      key: "operate", title: "Serving and feedback",
      project: {owner: "Local service", text: "The laptop serves B1. Repeating the study on new scenes requires another collection of field photographs."},
      industry: {owner: "Automated", text: "Deploy approved weights. If no candidate passes, keep the current detector. Monitor incoming images for the next batch."}
    }
  ];
  const batches = [
    {key:"control", letter:"A", name:"Visible yellow ducks",
      generate:"Generate the reference scenes with the small yellow duck fully visible.",
      review:"Check toy identity and scale. A second reviewer signs off the boxes."},
    {key:"occlusion", letter:"B", name:"Partly hidden yellow ducks",
      generate:"Keep the yellow duck in its planned position. Add the specified obstruction.",
      review:"Check the overlap and visible extent. A second reviewer signs off the boxes."},
    {key:"colour", letter:"C", name:"Partly hidden blue ducks",
      generate:"Use the same position and obstruction as batch B, with a blue duck.",
      review:"Check the colour edit and visible extent. A second reviewer signs off the boxes."}
  ];
  const byKey = new Map(steps.map((step, index) => [step.key, {...step, number:index + 1}]));
  const modes = ["project", "industry"];
  const titles = {project: "Project workflow", industry: "Industrial example"};
  const tools = {coreweave: "W&B", sagemaker: "Amazon SageMaker AI"};

  function make(tag, name, text) {
    const node = document.createElement(tag);
    if (name) node.className = name;
    if (text) node.textContent = text;
    return node;
  }

  function stageBody(item, mode) {
    const body = make("div", "pipeline-view");
    body.dataset.mode = mode;
    const owner = make("span", "pipeline-owner", item.owner);
    if (item.owner.startsWith("Human")) owner.dataset.human = "true";
    body.append(owner, make("p", "pipeline-copy", item.text));
    if (item.tool) {
      const platform = make("span", "pipeline-platform");
      platform.dataset.tool = item.tool;
      const logo = make("img");
      logo.src = new URL(item.tool + ".svg", assets).href;
      logo.alt = item.tool === "coreweave" ? "CoreWeave" : "";
      platform.append(logo, make("span", "", tools[item.tool]));
      body.append(platform);
    }
    return body;
  }

  function stageBox(key, mode, item, tag = "div") {
    const step = byKey.get(key);
    const node = make(tag, "pipeline-node");
    node.dataset.stage = key;
    const heading = make("h3", "pipeline-node-title");
    const number = make("span", "pipeline-node-number", String(step.number));
    number.setAttribute("aria-hidden", "true");
    heading.append(number, document.createTextNode(step.title));
    node.append(heading);
    if (item.lane) node.append(make("strong", "industry-lane-name", item.lane));
    node.append(stageBody(item, mode));
    return node;
  }

  function industrialMap() {
    const map = make("div", "pipeline-industry");
    map.setAttribute("role", "group");
    map.setAttribute("aria-label", "Industrial example. Failure diagnosis splits into three parallel FLUX batches. Each approved batch trains its own candidate. All candidates meet at evaluation before human release approval.");
    const shared = (name, keys) => {
      const group = make("div", name);
      for (const key of keys) group.append(stageBox(key, "industry", byKey.get(key).industry));
      return group;
    };
    const connector = name => {
      const wire = make("div", name);
      wire.setAttribute("aria-hidden", "true");
      return wire;
    };
    const lanes = make("div", "industry-lanes");
    for (const batch of batches) {
      const lane = make("section", "industry-lane");
      const label = "FLUX batch " + batch.letter + " · " + batch.name;
      lane.dataset.lane = batch.key;
      lane.setAttribute("aria-label", label);
      lane.append(
        stageBox("generate", "industry", {lane:label, owner:"Automated", text:batch.generate}),
        stageBox("review", "industry", {owner:"Human review", text:batch.review}),
        stageBox("train", "industry", {owner:"Automated", text:"Fine-tune B1 on approved batch " + batch.letter + ". Save candidate " + batch.letter + " for evaluation.", tool:batch.key === "control" ? "sagemaker" : undefined})
      );
      lanes.append(lane);
    }
    map.append(shared("industry-intake", ["input", "diagnose"]), connector("industry-fork"), lanes,
      connector("industry-join"), shared("industry-decisions", ["evaluate", "release", "operate"]));
    return map;
  }

  function mount(container) {
    const section = make("section", "demo-pipeline");
    section.setAttribute("aria-label", "Project and industrial workflow diagrams");
    const controls = make("div", "pipeline-switch");
    controls.setAttribute("role", "group");
    controls.setAttribute("aria-label", "Workflow slides");
    const buttons = modes.map((mode, index) => {
      const button = make("button", "pipeline-slide-button");
      button.type = "button";
      button.setAttribute("aria-label", "Slide " + (index + 1) + " of 2. " + titles[mode]);
      const number = make("span", "pipeline-slide-number", String(index + 1).padStart(2, "0"));
      number.setAttribute("aria-hidden", "true");
      button.append(number, document.createTextNode(titles[mode]));
      controls.append(button);
      button.addEventListener("click", () => select(mode));
      return button;
    });

    const diagram = make("ol", "pipeline-map");
    diagram.setAttribute("role", "list");
    diagram.setAttribute("aria-label", "Project workflow in sequence");
    for (const step of steps) {
      const node = stageBox(step.key, "project", step.project, "li");
      node.style.gridArea = step.key;
      diagram.append(node);
    }
    const industrial = industrialMap();
    const loop = make("p", "pipeline-return");
    const loopIcon = make("span", "", "↺");
    loopIcon.setAttribute("aria-hidden", "true");
    const loopText = make("span");
    loop.append(loopIcon, loopText);
    section.append(controls, diagram, industrial, loop);
    container.replaceChildren(section);

    function select(mode) {
      section.dataset.mode = mode;
      buttons.forEach((button, index) => button.setAttribute("aria-pressed", String(modes[index] === mode)));
      diagram.hidden = mode !== "project";
      industrial.hidden = mode !== "industry";
      loopText.textContent = mode === "project" ? "Next cycle requires fresh photos" : "New working images feed the next cycle";
    }
    select("project");
  }
  window.DemoPipeline = {mount};
})();
