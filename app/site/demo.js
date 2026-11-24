"use strict";
const element = id => document.getElementById(id);
const controls = [...document.querySelectorAll("[data-score]")];
const statusLine = element("demo-status");
let replay, service, endpoint, timer, connection = 0;
const waiting = {
  diagnostic:"Diagnostic results placeholder.",
  generation:"Generation brief and candidate placeholder.",
  review:"Image review record placeholder.",
  training:"Approved batch and checkpoint placeholder.",
  evaluation:"Validation and release record placeholder."
};
function write(container, tag, text) {
  const el = document.createElement(tag); el.textContent = text; container.append(el); return el;
}
function metricTable(container, models) {
  const table = document.createElement("table");
  const head = table.createTHead().insertRow();
  for (const t of ["Detector","Target misses","Ordinary ducks found","False boxes on duck-free photos"]) {
    const th=document.createElement("th"); th.scope="col"; th.textContent=t; head.append(th);
  }
  const body=table.createTBody();
  for(const [name,m] of Object.entries(models)) {
    const row=body.insertRow();
    for(const value of [name,m.target_misses,m.ordinary_detected+" / "+m.ordinary_objects,m.false_boxes_on_negatives])
      row.insertCell().textContent=value;
  }
  container.append(table);
}
const labels = {condition:"Condition",reason:"Reason",prompt:"Prompt",seed:"Seed",source_reference:"Training reference",image_id:"Image ID",
  decision:"Decision",correction:"Reviewer’s correction",approved_batch_sha256:"Approved batch SHA-256",b1_sha256:"Starting B1 weights",candidate_sha256:"Candidate weights",
  dataset_fingerprint:"Dataset fingerprint",summary:"Summary",confidence:"Confidence threshold",image_count:"Approved images"};
function checkRecordedLinks(run) {
  const links = [[run.generation?.image_id, run.review?.image_id],
    [run.review?.approved_batch_sha256, run.training?.approved_batch_sha256],
    [run.diagnostic?.b1_sha256, run.training?.b1_sha256],
    [run.training?.candidate_sha256, run.evaluation?.candidate_sha256]];
  if (links.some(([a,b]) => a && b && a !== b)) throw Error("The recorded stages refer to different inputs.");
}
function sameRecordedInputs(stage) {
  if (!replay?.run_id || replay.run_id !== service?.run_id) return true;
  const ids=service.identities;
  const pairs=stage === "diagnostic" ? [[replay.diagnostic?.dataset_fingerprint,ids.diagnostic],[replay.diagnostic?.b1_sha256,ids.b1_sha256]]
    : [[replay.evaluation?.dataset_fingerprint,ids.validation],[replay.training?.candidate_sha256,ids.candidate_sha256],
       [replay.training?.b1_sha256,ids.b1_sha256],[replay.training?.approved_batch_sha256,ids.approved_batch_sha256]];
  return pairs.every(([recorded,local])=>!recorded || recorded===local);
}
function paintReplay(run) {
  checkRecordedLinks(run);
  replay=run;
  element("demo-pass").textContent=run.run_id ? "Recorded pass · "+run.run_id : "End-to-end run pending";
  for(const stage of Object.keys(waiting)) {
    const box=element("record-"+stage), item=run[stage]; box.replaceChildren();
    if(!item) {
      if(stage !== "diagnostic") write(box,"p",waiting[stage]);
      continue;
    }
    const badge=element(stage+"-state") || element("generation-state"); badge.textContent="Recorded";
    const dl=document.createElement("dl"); box.append(dl);
    for(const [key,label] of Object.entries(labels)) if(item[key] !== undefined) {write(dl,"dt",label);write(dl,"dd",item[key]);}
    for(const [key,alt] of [["image","Generated candidate"],["review_image","Reviewed duck annotation"]]) {
      if(!item[key] || !/^assets\/[\w/-]+\.(jpg|png)$/.test(item[key]))continue;
      const img=new Image(); img.loading="lazy"; img.src="../"+item[key]; img.alt=alt; box.append(img);
    }
    if(item.results) metricTable(box,item.results);
  }
}
fetch("../assets/demo-run.json").then(r=>{if(!r.ok)throw Error();return r.json()}).then(paintReplay).catch(()=>{
  element("demo-pass").textContent="Recorded run data could not be loaded. Reload to try again.";
});
function lockButtons() {
  for(const b of controls) b.disabled=!service?.available?.[b.dataset.score] || !sameRecordedInputs(b.dataset.score) || service?.job?.state==="running";
}
function paintJob(job) {
  if(!job)return;
  const box=element("live-"+job.stage); box.replaceChildren();
  write(box,"strong","Live job · "+job.id);
  if(job.state==="failed") {write(box,"p",job.message);return;}
  write(box,"p",job.completed+" / "+job.total+" predictions · "+job.state);
  if(job.state!=="complete")return;
  write(box,"p","Run "+service.run_id+" · "+service.target_category+" · confidence "+service.confidence);
  if(job.stage==="validation") metricTable(box,job.results);
  else for(const [category,m] of Object.entries(job.results.B1.categories))
    write(box,"p",category+" · "+m.fn+" misses among "+m.objects+" labelled ducks in "+m.groups_with_misses+" affected groups");
  write(box,"small","Dataset "+job.dataset_fingerprint);
  for(const [role,m] of Object.entries(job.results))write(box,"small",role+" weights "+m.checkpoint_sha256);
  if(job.approved_batch_sha256)write(box,"small","Approved batch "+job.approved_batch_sha256);
}
async function request(path,options={}) {
  const response=await fetch(endpoint+path,{...options,cache:"no-store",signal:AbortSignal.timeout(8000)});
  const body=await response.json();
  if(!response.ok)throw Error(body.message || "The local server could not complete the request.");
  return body;
}
async function refresh(token) {
  const next=await request("/api/demo");
  if(token!==connection)return;
  service=next;
  statusLine.textContent=service.run_id ? "Connected to local run "+service.run_id+(replay?.run_id && replay.run_id!==service.run_id ? ". The recorded pass below has a different ID." : ".") : "Connected. Start the server with a demo configuration to enable live scoring.";
  if (controls.some(b=>service.available[b.dataset.score] && !sameRecordedInputs(b.dataset.score)))
    statusLine.textContent="The local inputs differ from this recorded pass. Check the registration before scoring.";
  lockButtons(); paintJob(service.job);
  if(service.job?.state==="running")timer=setTimeout(()=>refresh(token).catch(e=>failed(e,token)),1000);
}
function failed(error,token) {
  if(token!==connection)return;
  service=null;lockButtons();statusLine.textContent="Local scoring unavailable. "+error.message+" Connect again to check the job.";
}
element("demo-connect").addEventListener("click",async()=>{
  const token=++connection;clearTimeout(timer);service=null;lockButtons();
  element("live-diagnostic").replaceChildren(); element("live-validation").replaceChildren();
  try { endpoint=window.DuckDetectorCore.localEndpoint(element("demo-server").value);statusLine.textContent="Connecting…";await refresh(token); }
  catch(error){failed(error,token);}
});
for(const b of controls)b.addEventListener("click",async()=>{
  const token=connection;controls.forEach(button=>button.disabled=true);
  try{await request("/api/demo/"+b.dataset.score,{method:"POST",headers:{"Content-Type":"application/json"}});await refresh(token);}
  catch(error){failed(error,token);}
});
if (["localhost","127.0.0.1","[::1]"].includes(location.hostname) && document.documentElement.dataset.siteMode==="local") element("demo-server").value=location.origin;
