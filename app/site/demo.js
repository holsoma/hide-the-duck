"use strict";

(() => {
  const stages = [
    {id:"dataset", nav:"Diagnostic set", title:"Inspect the diagnostic set", kind:"Field data", detail:"Diagnostic v2", cue:"Browse 80 photographs from ten capture groups. Each group includes a duck-free scene and several views of the duck.", next:"Score 80 photos"},
    {id:"diagnosis", nav:"B1 report", title:"Find the recurring misses", kind:"Detector report", detail:"Checkpoint comparison", cue:"Compare false boxes and duck recall before and after synthetic fine-tuning. Open the original B1 results to inspect a failure by condition or photo.", next:"Inspect Grad-CAM"},
    {id:"interpret", nav:"Grad-CAM", title:"Which part of the duck mattered?", kind:"Interpretation", detail:"Heatmaps and masks", cue:"Inspect where B1 drew evidence for a predicted duck. Then cover the head or body in matched views and compare what happened to the detections.", next:"Generate replacements"},
    {id:"curate", nav:"FLUX batch", title:"Choose the training images", kind:"Human review", detail:"Eight FLUX replacements", cue:"Inspect each composite. Keep images with a small visible duck and a convincing join between the obstruction and its surroundings.", next:"Propose boxes with B1"},
    {id:"label", nav:"Box corrections", title:"Correct B1’s proposed boxes", kind:"Annotation", detail:"Original B1 proposals", cue:"The saved B1 predictions are the starting labels. Check every accepted image, remove duplicate boxes and draw any missed ducks.", next:"Sign and hand over"},
    {id:"review", nav:"Second review", title:"Pass the labels to a second person", kind:"Independent review", detail:"Classroom handoff", cue:"Pass the device to a reviewer. Check the submitted boxes against each visible duck, then approve, return them for correction or withhold the batch.", next:"Review decision"},
    {id:"results", nav:"Experiment result", title:"Four fewer false boxes after synthetic fine-tuning", kind:"Experiment result", detail:"Recorded comparison", cue:"Inspect the sticker that lost its false box. Both models still missed the same two hidden ducks. Compare the follow-up training runs to see whether changing the loss helped recover either duck.", next:"Discuss production scale"},
    {id:"scale", nav:"Production scale", title:"Would the improvement repeat?", kind:"Production practice", detail:"Audit and scale", cue:"Decide what evidence would justify moving this candidate beyond a classroom experiment.", next:""}
  ];
  const jobs = {
    score:{destination:"diagnosis", title:"Scoring the diagnostic set", details:["Load the fixed B1 checkpoint","Read 80 images across ten capture groups","Match detections against the duck labels"], photo:"demo-diagnostic/cg04-04.jpg", caption:"Diagnostic v2 · capture group 04", ms:2700},
    generate:{destination:"curate", title:"Generating the FLUX batch", details:["Load eight training references","Generate backgrounds for six hidden heads and two hidden bodies","Assemble the eight finished scene edits"], photo:"walkthrough/replacement-014.png", caption:"Recorded FLUX output · replacement 014", ms:3400},
    propose:{destination:"label", title:"Proposing visible-duck boxes", details:["Read the accepted images","Apply original B1 at confidence 0.25","Open the saved detections for correction"], photo:"demo-curation/014.jpg", caption:"Replacement 014 · from the recorded batch", ms:2400},
    train:{destination:"results", title:"Replaying fine-tuning and evaluation", details:["Load B1 and the recorded 40-image batch","Fine-tune the candidate checkpoint","Score both models on the diagnostic and validation photos"], photo:"walkthrough/b1-decide.jpg", caption:"Paired predictions from the recorded run", ms:3600}
  };
  const key = "hide-duck.presenter-replay.v1";
  const el = id => document.getElementById(id);
  const indexOf = id => stages.findIndex(stage => stage.id === id);
  const fresh = () => ({version:1,stage:"dataset",furthest:0,pending:null,operator:"",reviewer:"",approved:false,hold:"",curation:{}});
  function restore() {
    try {
      const s = JSON.parse(sessionStorage.getItem(key));
      if (s?.version===1 && indexOf(s.stage)>=0 && Number.isInteger(s.furthest) && s.furthest>=indexOf(s.stage)
          && s.furthest<stages.length && s.curation && typeof s.curation==="object" && (!s.pending || Object.hasOwn(jobs,s.pending))) return s;
    } catch { /* Storage is optional for the presentation. */ }
    return fresh();
  }
  let session = restore(), timer, rendering = 0, loaded = false;
  const save = () => {try {sessionStorage.setItem(key,JSON.stringify(session));} catch { /* The session still works in memory. */ }};
  const buttons = [el("advance-top"),el("advance")];
  const cur = () => stages[indexOf(session.stage)];
  const heldHere = () => Boolean(session.hold && session.heldAt === session.stage);
  const make = (tag,cls,text) => {
    const n=document.createElement(tag);
    if(cls)n.className=cls;
    if(text!=null)n.textContent=text;
    return n;
  };
  function rail() {
    const nav=el("stages"), select=el("stage-select");
    nav.replaceChildren();select.replaceChildren();
    const active=indexOf(session.stage);
    stages.forEach((stage,i)=>{
      const number=String(i+1).padStart(2,"0");
      const button=make("button","rail-step");
      button.type="button";button.disabled=!!session.pending || i>session.furthest;
      if (i===active) button.setAttribute("aria-current","step");
      button.append(make("span","rail-number",number),make("span","",stage.nav));
      if(i<session.furthest)button.classList.add("visited");
      button.addEventListener("click",()=>go(stage.id));
      nav.append(button);
      const option=new Option(number+"  "+stage.nav,stage.id);
      option.disabled=i>session.furthest;option.selected=i===active;select.add(option);
    });
    select.disabled=!!session.pending;
    el("rail-count").textContent=String(active+1).padStart(2,"0")+" / 08";
  }
  function moveTop() {
    el("stage-title").focus({preventScroll:true});
    document.querySelector(".replay-mast").scrollIntoView({block:"start",behavior:"instant"});
  }
  function go(id,unlock=false) {
    const i=indexOf(id);
    if(i<0 || (!unlock && i>session.furthest))return;
    if(unlock)session.furthest=Math.max(session.furthest,i);
    clearTimeout(timer);
    session.stage=id;session.pending=null;save();render();moveTop();
  }
  function controls() {
    const s=cur(), gate=s.id==="label"||s.id==="review", c=window.DemoCuration;
    const count=c?.summary(session), allHeld=s.id==="curate" && count?.withheld===8;
    const canAdvance=loaded && (!["curate","label","review"].includes(s.id) || (!!c && (c.ready(s.id,session)||allHeld)));
    for(const b of buttons){
      b.hidden=!!session.pending || heldHere() || (gate && b===el("advance")) || !s.next;
      b.disabled=!canAdvance;
      b.textContent=(allHeld ? "Withhold batch" : s.next)+" →";
    }
    el("stage-controls").hidden=!!session.pending;
    el("back").hidden=s.id==="dataset" || heldHere();
    el("decision-box").hidden=!gate || !!session.pending || heldHere() || !loaded;
    if (gate){
      const reviewing=s.id==="review";
      el("gate-title").textContent=reviewing?"Reviewer decision":"Hand over the labels";
      el("gate-copy").textContent=reviewing?"Submitted by "+session.operator+". A second person checks the visible extent on every accepted image.":"Confirm every accepted image above. Enter your name so the reviewer can identify your submission.";
      el("signer-label").textContent=reviewing?"Reviewer’s name":"Presenter’s name";
      el("gate-submit").textContent=reviewing?"Approve and replay training →":"Send for independent review →";
      el("gate-submit").disabled=!canAdvance;
      el("return-actions").hidden=!reviewing;
    }
  }
  function changed(kind) {
    if(kind==="selection"||kind==="annotation"){
      session.furthest=Math.min(session.furthest,indexOf(session.stage));
      session.approved=false;session.reviewer="";session.hold="";
      el("flow-message").textContent="";
    }
    save();rail();controls();
  }
  async function render() {
    const token=++rendering;
    const s=cur();
    loaded=false;rail();
    el("stage-title").textContent=s.title;
    el("phase-kind").textContent=s.kind;el("phase-detail").textContent=s.detail;el("stage-cue").textContent=s.cue;
    el("flow-message").textContent="";
    el("gate-form").reset();
    el("signer").setCustomValidity("");
    if(s.id==="label")el("signer").value=session.operator;
    controls();
    const host=el("stage-content"),panel=make("div","studio-panel");
    host.replaceChildren(panel);host.setAttribute("aria-busy","true");
    if(session.pending) {animateJob(session.pending);return;}
    if(heldHere()) {
      showHold(panel);host.setAttribute("aria-busy","false");return;
    }
    try {
      if(["dataset","diagnosis","interpret"].includes(s.id))await window.DemoDiagnostics.mount(panel,s.id);
      else if(["curate","label","review"].includes(s.id))await window.DemoCuration.mount(panel,s.id,session,changed);
      else await window.DemoOutcomes.mount(panel,s.id,window.DemoCuration.matchesRecorded(session));
      if(token!==rendering)return;
      if (s.id==="results" && session.approved) {
        const count=window.DemoCuration.summary(session).accepted;
        const receipt=make("details","review-receipt");
        const matches=window.DemoCuration.matchesRecorded(session);
        receipt.append(make("summary","",matches?"Your review matches the recorded batch":"Your review differs from the recorded batch"),
          make("p","",session.operator+" submitted "+count+" replacement "+(count===1?"image":"images")+". "+session.reviewer+" signed the classroom review. The results shown come from the saved run that retained 014."));
        receipt.open=!matches;
        panel.prepend(receipt);
      }
      loaded=true;
      controls();
    } catch {
      if(token!==rendering)return;
      panel.replaceChildren(make("p","","This stage could not load its saved evidence."));
      const retry=make("button","replay-secondary","Retry stage");retry.onclick=render;panel.append(retry);
    } finally {if(token===rendering)host.setAttribute("aria-busy","false");}
  }
  function showHold(panel){
    panel.append(make("h2","","Batch withheld"),make("p","",session.hold+" The replay stopped before fine-tuning."));
    const restart=make("button","replay-secondary","Reopen image selection");
    restart.type="button";restart.onclick=()=>{
      session.hold="";session.approved=false;session.reviewer="";session.furthest=indexOf("curate");go("curate");
    };
    panel.append(restart);
  }
  function animateJob(name) {
    const job=jobs[name], host=el("stage-content");
    const stage=cur();
    rail();controls();
    el("phase-kind").textContent="Job replay";el("phase-detail").textContent="Recorded experiment";
    el("stage-title").textContent=job.title;
    const mismatch=name==="train" && !window.DemoCuration.matchesRecorded(session);
    el("stage-cue").textContent=mismatch?"Your reviewed batch differs from the recorded trial. This animation opens the measured result for the historical batch. Your edits have no measured score.":"This short animation replays an earlier job. The next stage opens its saved output.";
    host.setAttribute("aria-busy","false");
    const frame=make("div","job-frame"),figure=make("figure","job-photo"),image=new Image();
    image.src="../assets/"+job.photo;image.alt=job.caption;figure.append(image,make("figcaption","",job.caption));
    const meta=make("div","job-readout"),label=make("p","job-label","Replay progress");
    const progress=document.createElement("progress");progress.max=100;progress.value=0;progress.setAttribute("aria-label",job.title+" replay progress");
    const note=make("p","job-substep");note.setAttribute("role","status");
    const skip=make("button","replay-secondary","Skip animation");skip.type="button";
    const number=make("strong","job-percent","0%");
    meta.append(label,number,progress,note,skip);frame.append(figure,meta);host.replaceChildren(frame);
    const finish=()=>{
      if(session.pending!==name || cur()!==stage)return;
      go(job.destination,true);
    };
    skip.onclick=finish;
    const start=performance.now();
    const reduced=matchMedia("(prefers-reduced-motion: reduce)").matches;
    function tick() {
      if(session.pending!==name)return;
      const fraction=Math.min(1,(performance.now()-start)/(reduced?500:job.ms));
      const n=Math.round(100*fraction);number.textContent=n+"%";progress.value=n;
      const detail=job.details[Math.min(2,Math.floor(fraction*3))];
      if(note.textContent!==detail)note.textContent=detail;
      if(fraction===1){finish();return;}
      timer=setTimeout(tick,100);
    }
    tick();
  }
  function job(name) {
    session.pending=name;save();render();moveTop();
  }
  function advance() {
    if(!loaded || session.pending)return;
    const id=session.stage;
    if(id==="curate" && window.DemoCuration.summary(session).withheld===8) {
      session.heldAt=id;session.hold="All eight generated images were withheld.";save();render();return;
    }
    if(id==="label" || id==="review") {el("signer").focus();return;}
    if(indexOf(id)<session.furthest) {go(stages[indexOf(id)+1].id);return;}
    if(id==="dataset")job("score");
    else if(id==="interpret")job("generate");
    else if(id==="curate" && window.DemoCuration.ready("curate",session))job("propose");
    else if(id==="diagnosis")go("interpret",true);
    else if(id==="results")go("scale",true);
  }
  function nameEntered() {
    const input=el("signer"),name=input.value.trim().replace(/\s+/g," ");
    input.value=name;
    input.setCustomValidity(!name?"Enter a name to sign this step.":"");
    if (name && session.stage==="review" && name.toLowerCase()===session.operator.toLowerCase())
      input.setCustomValidity("Ask a different person to sign the independent review.");
    return input.reportValidity()?name:"";
  }
  el("signer").oninput=()=>el("signer").setCustomValidity("");
  el("gate-form").onsubmit=event=>{
    event.preventDefault();
    if(session.pending || !loaded || !window.DemoCuration.ready(session.stage,session))return;
    const name=nameEntered();if(!name)return;
    if(session.stage==="label"){
      session.operator=name;session.reviewer="";session.approved=false;session.furthest=indexOf("review");go("review",true);
    } else if(session.stage==="review"){
      session.reviewer=name;session.approved=true;job("train");
    }
  };
  for(const [id,hold] of [["request-changes",false],["hold-batch",true]])el(id).onclick=()=>{
    if(session.stage!=="review" || session.pending)return;
    const name=nameEntered();if(!name)return;
    session.reviewer=name;session.approved=false;
    if(hold){
      session.heldAt="review";session.hold=name+" withheld the submitted batch.";session.furthest=indexOf("review");save();render();
    } else {
      session.curation.confirmed={};session.furthest=indexOf("label");go("label");
      el("flow-message").textContent=name+" returned the labels for correction. Confirm each box before resubmitting.";
    }
  };
  for(const b of buttons)b.onclick=advance;
  el("back").onclick=()=>go(stages[Math.max(0,indexOf(session.stage)-1)].id);
  el("stage-select").onchange=e=>go(e.target.value);
  el("restart").onclick=()=>el("restart-dialog").showModal();
  el("restart-dialog").onclose=()=>{
    if(el("restart-dialog").returnValue==="restart"){
      clearTimeout(timer);session=fresh();save();render();moveTop();
    }
    el("restart-dialog").returnValue="";
  };
  render();
})();
