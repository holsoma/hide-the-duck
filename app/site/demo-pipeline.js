/* Two views of the same retraining workflow. Keep the boxes and their order fixed. */
(() => {
  "use strict";

  const assets = new URL("assets/demo-platforms/", document.currentScript.src);
  const steps = [
    {
      key: "input", title: "Working images",
      project: {owner: "Recorded input", text: "80 fixed diagnostic photos stand in for newly arrived field images."},
      industry: {owner: "Human + automation", text: "Collect working images continually. Reviewers label a sample. Freeze that diagnostic batch with a version ID for each comparison."}
    },
    {
      key: "diagnose", title: "Failure diagnosis",
      project: {owner: "Human + automation", text: "B1 scores the batch. We inspect the misses and choose small, partly hidden ducks for investigation.", tool: "coreweave"},
      industry: {owner: "Human + automation", text: "Log experiment runs and reports. Analysts inspect recurring errors and choose which cases to target.", tool: "coreweave"}
    },
    {
      key: "generate", title: "Synthetic generation",
      project: {owner: "Automated", text: "FLUX produces tens of images. Eight proposed replacements target the missed fragments for a 40-image training batch."},
      industry: {owner: "Automated", text: "Generate hundreds or thousands of examples of the selected failures across parallel batches. Record the source images, prompts and seeds."}
    },
    {
      key: "review", title: "Image and box review",
      project: {owner: "Human + automation", text: "One person selects images and corrects B1’s proposed boxes. Another approves, returns or withholds them in the replay."},
      industry: {owner: "Human + automation", text: "A dedicated team filters images and corrects proposed boxes. Independent reviewers audit labels and return disputed cases before training."}
    },
    {
      key: "train", title: "Candidate training",
      project: {owner: "Automated", text: "Fine-tune B1 on the revised 40. A follow-up compares standard and weighted loss across three paired seeds."},
      industry: {owner: "Automated", text: "Train batches and seeds in parallel from one checkpoint. For each ablation, change one factor, such as including occluded ducks.", tool: "sagemaker"}
    },
    {
      key: "evaluate", title: "Candidate evaluation",
      project: {owner: "Automated", text: "Retest the two target fragments, earlier hits and false boxes on the 80 photos. Check all candidates on the same 50 validation photos."},
      industry: {owner: "Automated", text: "Retest known failures and earlier hits on the frozen batch. Rank passing models on separate validation data and compare ablations."}
    },
    {
      key: "release", title: "Release decision",
      project: {owner: "Human decision", text: "Keep original B1. The revised 40 missed both targets. The independent final test stayed sealed."},
      industry: {owner: "Human + automation", text: "Score the selected model once on the untouched holdout. A release owner reviews the evidence and approves or rejects deployment."}
    },
    {
      key: "operate", title: "Serving and feedback",
      project: {owner: "Local service", text: "The laptop serves B1. Repeating the study on new scenes requires another collection of field photographs."},
      industry: {owner: "Automated", text: "Deploy approved weights, or keep the current version. Monitor incoming images and sampled errors to start the next diagnostic batch."}
    }
  ];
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
    for (const [index, step] of steps.entries()) {
      const node = make("li", "pipeline-node");
      node.dataset.stage = step.key;
      node.style.gridArea = step.key;
      const heading = make("h3", "pipeline-node-title");
      const number = make("span", "pipeline-node-number", String(index + 1));
      number.setAttribute("aria-hidden", "true");
      heading.append(number, document.createTextNode(step.title));
      const variants = make("div", "pipeline-variants");
      for (const mode of modes) variants.append(stageBody(step[mode], mode));
      node.append(heading, variants);
      diagram.append(node);
    }
    const loop = make("p", "pipeline-return");
    const loopIcon = make("span", "", "↺");
    loopIcon.setAttribute("aria-hidden", "true");
    const loopText = make("span");
    loop.append(loopIcon, loopText);
    section.append(controls, diagram, loop);
    container.replaceChildren(section);

    function select(mode) {
      section.dataset.mode = mode;
      diagram.setAttribute("aria-label", titles[mode] + " in sequence");
      buttons.forEach((button, index) => button.setAttribute("aria-pressed", String(modes[index] === mode)));
      for (const view of section.querySelectorAll(".pipeline-view")) {
        const inactive = view.dataset.mode !== mode;
        view.setAttribute("aria-hidden", String(inactive));
        view.inert = inactive;
      }
      loopText.textContent = mode === "project" ? "Next cycle requires fresh photos" : "New working images feed the next cycle";
    }
    select("project");
  }
  window.DemoPipeline = {mount};
})();
