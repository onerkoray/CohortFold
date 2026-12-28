"use strict";
// WORKER_BASE64 and DEMO are inserted by the deterministic package builder.
const MiB=1024*1024;
const definitions={
  validate:[["Contract JSON",8*MiB]],
  plan:[["Contract JSON",8*MiB],["Policy JSON",8*MiB]],
  csv:[["CSV data",8*MiB]],tsv:[["TSV data",8*MiB]],semicolon:[["Semicolon-delimited data",8*MiB]],
  jsonl:[["JSON Lines data",8*MiB]],text:[["UTF-8 text data",8*MiB]],
  public:[["Public envelope",8192],["Trusted raw Ed25519 public key (32 bytes)",32]],
  opening:[["Public envelope",8192],["Trusted raw Ed25519 public key (32 bytes)",32],["Private manifest",4*MiB]],
  chunk:[["Public envelope",8192],["Trusted raw Ed25519 public key (32 bytes)",32],["Private manifest",4*MiB],["Chunk proof",8192],["Chunk bytes",MiB]]
};
const $=id=>document.getElementById(id);
const op=$("operation"), fields=$("fields"), result=$("result"), status=$("status");
let active=null;
function report(s,value=null) {
  status.textContent=s;
  result.textContent=value===null?"":JSON.stringify(value,null,2);
}
function choose() {
  fields.replaceChildren();
  definitions[op.value].forEach(([name,limit],i)=>{
    const label=document.createElement("label"), input=document.createElement("input"), hint=document.createElement("small");
    input.type="file"; input.id="input-"+i; input.required=true;
    label.textContent=name; hint.textContent="Maximum "+limit.toLocaleString("en-US")+" bytes";
    label.append(input,hint); fields.append(label);
  });
  $("expectations").hidden=!["public","opening","chunk"].includes(op.value);
  $("expected").value=""; $("scope").value="";
  report("Ready. No files have been processed.");
}
function busy(flag) {
  $("run").disabled=flag; $("demo").disabled=flag; op.disabled=flag;
  $("expected").disabled=flag; $("scope").disabled=flag;
  fields.querySelectorAll("input").forEach(el=>el.disabled=flag);
  $("cancel").disabled=!flag;
}
function release(task) {
  if(task.worker) task.worker.terminate();
  if(task.url) URL.revokeObjectURL(task.url);
  clearTimeout(task.timer);
  if(active===task) { active=null; busy(false); }
}
function stop(message) {
  if(active) { release(active); report(message); }
}
function jobID() {
  return Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,"0")).join("");
}
function fromBase64(s) { return Uint8Array.from(atob(s),c=>c.charCodeAt(0)).buffer; }
async function run(demo=false) {
  if(active) return;
  const task={id:jobID(),worker:null,url:null,timer:null};
  active=task; busy(true); report("Processing locally…");
  task.timer=setTimeout(()=>{if(active===task) stop("Stopped: job exceeded the 30-second time limit.");},30000);
  try {
    let inputs;
    const operation=demo?"plan":op.value;
    if(demo) inputs=DEMO.map(fromBase64);
    else {
      const files=definitions[operation].map(([,limit],i)=>{
        const file=$("input-"+i).files[0];
        if(!file) throw new Error("Select every required file.");
        if(file.size>limit) throw new Error("A file exceeds its permitted size.");
        return file;
      });
      inputs=await Promise.all(files.map(f=>f.arrayBuffer()));
    }
    if(active!==task) return;
    task.url=URL.createObjectURL(new Blob([fromBase64(WORKER_BASE64)],{type:"text/javascript"}));
    task.worker=new Worker(task.url);
    task.worker.onmessage=event=>{
      if(active!==task) return;
      const v=event.data;
      const base=v!==null && typeof v==="object" && v.v===1 && v.id===task.id && typeof v.ok==="boolean";
      const valid=base && (v.ok
        ? Object.keys(v).length===5 && v.result!==null && typeof v.result==="object" &&
          typeof v.result.status==="string" && Number.isFinite(v.elapsed_ms) && v.elapsed_ms>=0
        : Object.keys(v).length===4 && typeof v.code==="string" && /^[a-z0-9_]{1,64}$/.test(v.code));
      if(!valid) {
        release(task); report("Rejected: worker response did not match the job."); return;
      }
      release(task);
      if(!v.ok) { report("Rejected: "+v.code); return; }
      const rejected=["error","rejected"].includes(v.result?.status);
      report((rejected?"Input rejected by engine. ":"Completed locally. ")+"Worker compute: "+v.elapsed_ms.toFixed(1)+" ms.",v.result);
    };
    task.worker.onerror=()=>{if(active===task){release(task);report("Rejected: worker could not complete the job.");}};
    task.worker.onmessageerror=()=>{if(active===task){release(task);report("Rejected: worker message could not be decoded.");}};
    const proof=["public","opening","chunk"].includes(operation);
    task.worker.postMessage({v:1,id:task.id,op:operation,inputs,
      expected:proof?$("expected").value.trim():"",scope:proof?$("scope").value:""},inputs);
  } catch(e) {
    if(active!==task) return;
    release(task);
    report(e instanceof Error && ["Select every required file.","A file exceeds its permitted size."].includes(e.message)
      ? e.message : "Rejected: local job could not be started.");
  }
}
op.addEventListener("change",choose);
$("job").addEventListener("submit",e=>{e.preventDefault();run();});
$("demo").addEventListener("click",()=>run(true));
$("cancel").addEventListener("click",()=>stop("Cancelled. Worker terminated; no partial result retained."));
$("clear").addEventListener("click",()=>{
  if(active) stop("Cancelled.");
  choose();
});
window.addEventListener("pagehide",()=>{if(active)release(active);});
choose();
