"use strict";
const $=id=>document.getElementById(id);
const enc=new TextEncoder(),dec=new TextDecoder("utf-8",{fatal:true,ignoreBOM:true});
const from64=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0)).buffer;
const jsonBytes=x=>enc.encode(JSON.stringify(x)).buffer;
const sampleContract=JSON.parse(dec.decode(from64(DEMO.contract))),samplePolicy=JSON.parse(dec.decode(from64(DEMO.policy)));
const sampleSpec=JSON.parse(dec.decode(from64(DEMO.spec)));
const defaultParams={scenario:"balanced",customers:140,seed:101,minK:5,maxLossBp:4500,widths:[2,5,10,15,20,30],weights:[1,2,1,2]};
const state={c:clone(sampleContract),p:clone(samplePolicy),bound:true,rev:0,plan:null,planRev:-1,prior:[],future:[],positions:graphLayout(sampleContract),selectedTable:"customers",selectedColumn:"customer_id",editRelation:null,sim:null,selectedCandidate:null,scan:null,evidence:null,tab:"overview",sortLoss:false,epoch:0,simDirty:false};
let active=null, camera={x:0,y:0,z:1}, drag=null;
const ns="http://www.w3.org/2000/svg";
function E(tag,cls,value){const el=document.createElement(tag);if(cls)el.className=cls;if(value!==undefined)el.textContent=String(value);return el}
function S(tag,attrs={},value){const el=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))el.setAttribute(k,String(v));if(value!==undefined)el.textContent=String(value);return el}
function t(id,value){$(id).textContent=String(value)}
function tag(id,value,variant=""){const el=$(id);el.textContent=value;el.className="tag"+(variant?" "+variant:"")}
function status(message,kind=""){const el=$("global-status");el.className="notice compact"+(kind?" "+kind:"");el.lastElementChild.textContent=message}
function safeError(e){const s=e?.message;return typeof s==="string"&&/^[a-z0-9_]{1,100}$/.test(s)?s.replaceAll("_"," "):"local operation failed"}
function reportError(e){status("Rejected: "+safeError(e)+".","error")}
function shorten(v,n=26){return v.length>n?v.slice(0,n-1)+"…":v}
function pretty(v){return JSON.stringify(v,null,2)}
function pct(x){return x===null||x===undefined?"—":(x*100).toFixed(2)+"%"}
function setOptions(el,options,value){
 const nodes=options.map(item=>{const [v,l]=Array.isArray(item)?item:[item,item];const o=E("option",null,l);o.value=v;return o});
 el.replaceChildren(...nodes);if(options.some(item=>(Array.isArray(item)?item[0]:item)===value))el.value=value;
}
function clearActive(task){
 if(task.worker)task.worker.terminate();if(task.url)URL.revokeObjectURL(task.url);clearTimeout(task.timer);if(active===task){active=null;$("jobbar").hidden=true}
}
function cancelActive(reason="cancelled"){
 if(active){const a=active;clearActive(a);a.reject(new Error(reason))}
}
function job(op,inputs=[],extra={}){
 if(active)return Promise.reject(new Error("another_job_running"));
 return new Promise((resolve,reject)=>{
  const id=Array.from(crypto.getRandomValues(new Uint8Array(16)),x=>x.toString(16).padStart(2,"0")).join("");
  const task={id,reject,worker:null,url:null,timer:null};active=task;$("jobbar").hidden=false;t("job-text","Running "+op+" locally…");
  task.timer=setTimeout(()=>{if(active===task){clearActive(task);reject(new Error("job_time_limit"))}},30000);
  try {
   task.url=URL.createObjectURL(new Blob([from64(WORKER_BASE64)],{type:"text/javascript"}));
   task.worker=new Worker(task.url);
   task.worker.onmessage=e=>{
    if(active!==task)return;const v=e.data;
    clearActive(task);
    if(!v||v.v!==1||v.id!==id||typeof v.ok!=="boolean"){reject(new Error("invalid_worker_response"));return}
    if(!v.ok){reject(new Error(typeof v.code==="string"&&/^[a-z0-9_]{1,64}$/.test(v.code)?v.code:"worker_execution_failed"));return}
    if(!v.result||typeof v.result!=="object"||typeof v.result.status!=="string"||!Number.isFinite(v.elapsed_ms)||v.elapsed_ms<0){reject(new Error("invalid_worker_response"));return}
    resolve(v.result);
   };
   task.worker.onerror=()=>{if(active===task){clearActive(task);reject(new Error("worker_execution_failed"))}};
   task.worker.onmessageerror=()=>{if(active===task){clearActive(task);reject(new Error("worker_message_error"))}};
   const payload=["vault","history","history_inspect"].includes(op)?{v:1,id,op,inputs,params:extra.params}:op==="simulate"?{v:1,id,op,params:extra.params}:op==="inspect"?{v:1,id,op,inputs}:{v:1,id,op,inputs,expected:extra.expected||"",scope:extra.scope||""};
   task.worker.postMessage(payload,inputs);
  }catch(e){clearActive(task);reject(new Error("worker_start_failed"))}
 });
}
async function fileBytes(id,cap){
 const input=$(id),file=input.files[0];if(!file)throw new Error("file_required");if(file.size>cap)throw new Error("input_byte_limit");
 const b=await file.arrayBuffer();if(b.byteLength>cap)throw new Error("input_byte_limit");return b;
}
function snapshot(){return {c:clone(state.c),p:clone(state.p),bound:state.bound}}
function invalidate(){state.rev++;state.plan=null;state.planRev=-1}
function updateModel(fn,kind="metadata"){
 // Stage every edit on a clone. No partial mutation on failure.
 const c=clone(state.c),p=clone(state.p);fn(c,p);assertEditorShape(c,p);
 if(state.prior.length>=EDIT_LIMITS.history)state.prior.shift();state.prior.push(snapshot());state.future=[];
 state.c=c;state.p=p;if(kind==="metadata")state.bound=false;else if(kind==="bind")state.bound=true;
 invalidate();syncPositions();refreshModel();status(kind==="metadata"?"Draft metadata changed. Review and bind the new digest before compiling.":kind==="bind"?"Contract digest reviewed and bound. Compile the policy to test the new revision.":"Policy draft changed. Recompile before exporting a plan.","warn");
}
function syncPositions(){
 const layout=graphLayout(state.c);for(const k of Object.keys(state.positions))if(!own(state.c.tables,k))delete state.positions[k];
 for(const k of Object.keys(layout))if(!own(state.positions,k))state.positions[k]=layout[k];
 if(!own(state.c.tables,state.selectedTable))state.selectedTable=Object.keys(state.c.tables).sort()[0];
 const cols=state.c.tables[state.selectedTable].columns;
 if(!own(cols,state.selectedColumn))state.selectedColumn=Object.keys(cols).sort()[0];
}
function restoreHistory(from,to){
 if(!from.length)return;to.push(snapshot());const x=from.pop();state.c=x.c;state.p=x.p;state.bound=x.bound;invalidate();state.positions=graphLayout(state.c);camera={x:0,y:0,z:1};state.editRelation=null;syncPositions();refreshModel();status("Draft history restored; compile again before using a plan.","warn");
}
function validPlan(){return state.planRev===state.rev&&state.plan?.status==="planned_not_executed"}
function refreshOverview(){
 renderPolicies();
 const cov=coverage(state.c,state.p),cycle=graphCycle(state.c);
 t("metric-tables",Object.keys(state.c.tables).length);t("metric-fields",cov.fields+" fields");
 t("metric-relations",Object.keys(state.c.relations).length);t("metric-dag",cycle?"Cyclic graph":"Acyclic dependency graph");
 t("metric-coverage",cov.mapped+"/"+cov.fields);
 const gate=validPlan()?"Compiled":state.plan?.status==="rejected"||state.plan?.status==="error"?"Rejected":"Draft";
 t("metric-gate",gate);$("metric-gate").className="metric-number gate "+(gate==="Compiled"?"green":gate==="Rejected"?"red":"amber");
 t("metric-binding",state.bound?"Contract digest bound":"Review binding required");
 t("side-dataset",state.c.dataset_id);t("side-status",gate+" · "+(state.bound?"bound":"unbound"));
 t("flow-contract",cov.mapped+" of "+cov.fields+" fields mapped · "+(cycle?"cyclic":"DAG"));
 t("flow-pareto",state.sim?state.sim.pareto_frontier.length+" nondominated candidates":"Inspect exact finite-grid simulation");
 t("flow-evidence",state.evidence?state.evidence.status.replaceAll("_"," "):"Verify a pinned signature or Merkle proof");
 const box=$("overview-plan");box.replaceChildren();
 if(validPlan()){
  box.className="";const d=E("dl","facts");
  for(const [k,v] of [["Engine",state.plan.engine_version],["Key components",state.plan.key_components.length],["Plan status","Planned · not executed"],["Contract digest",state.plan.contract_digest],["Policy digest",state.plan.policy_digest]]){
   const r=E("div");r.append(E("dt",null,k),E("dd","break",v));d.append(r);
  }box.append(d);
 }else{box.className="empty muted";box.textContent=state.plan?"The current draft was rejected. Inspect planner diagnostics in Contract & DAG.":"Compile the draft using the Rust WASM planner."}
 $("export-plan").disabled=!validPlan();$("export-sim").disabled=!state.sim;$("export-spec").disabled=state.sim?.protocol!==SIM_PROTOCOL;
 t("policy-export-hint",state.bound?"Bound draft policy (private)":"Unbound draft; review required");
 $("undo").disabled=!state.prior.length;$("redo").disabled=!state.future.length;
}
function refreshDiagnostics(){
 const r=state.plan,box=$("plan-diagnostics");box.replaceChildren();
 if(!r){tag("plan-tag","Draft");box.textContent="No compiled result for this revision.";t("plan-json","");return}
 t("plan-json",pretty(r));
 if(validPlan()){
  tag("plan-tag","Planned","green");box.append(E("p","green","Rust planner accepted the current contract and policy. No records have been transformed."));
  const d=E("dl","facts");for(const c of r.key_components){const row=E("div");row.append(E("dt","break",c.fields.join(" ↔ ")),E("dd","break",ruleLabel(c.action)));d.append(row)}box.append(d);
 }else{
  tag("plan-tag","Rejected","red");
  if(Array.isArray(r.diagnostics)){const list=E("div","diagnostic-list");for(const q of r.diagnostics)list.append(E("div","diagnostic",q.code+" · "+q.location));box.append(list)}
  else box.append(E("p","red",r.code||"Planner rejected the draft."));
 }
}
async function compilePlan(){
 const rev=state.rev,c=jsonBytes(state.c),p=jsonBytes(state.p);
 try{
  const r=await job("plan",[c,p]);if(rev!==state.rev)throw new Error("stale_revision");
  state.plan=r;state.planRev=rev;state.bound=validPlan()?true:state.bound;
  refreshOverview();refreshDiagnostics();
  status(validPlan()?"Rust WASM compiled this exact revision. No release executed.":"Rust planner rejected the draft; inspect diagnostics.",validPlan()?"":"error");
 }catch(e){reportError(e)}
}
async function bindDigest(){
 const rev=state.rev;
 try{
  const r=await job("validate",[jsonBytes(state.c)]);if(rev!==state.rev)throw new Error("stale_revision");
  if(r.status!=="metadata_valid"){state.plan=r;state.planRev=rev;refreshDiagnostics();refreshOverview();throw new Error("contract_validation_failed")}
  updateModel((c,p)=>{p.contract_digest=r.contract_digest},"bind");
 }catch(e){reportError(e)}
}
// Only constant panel names enter browser history. Never serialize workspace state.
const sectionNames = new Set(["overview","graph","pareto","history","scan","evidence","vault","artifacts"]);
function navigate(tab,focus=true,record=true){
 if(!sectionNames.has(tab))return;
 const target=$("panel-"+tab);if(!target)return;
 if(record && tab!==state.tab && location.hash!=="#"+tab){
  try { window.history.pushState(null,"","#"+tab); }
  catch { location.hash=tab; } // Some offline viewers restrict the History API.
 }
 if(tab!=="overview")stopPreview();
 if(state.tab==="vault"&&tab!=="vault")clearVault();
 state.tab=tab;document.querySelectorAll(".page").forEach(p=>p.hidden=p!==target);
 document.querySelectorAll("#navigation [data-tab]").forEach(b=>{if(b.dataset.tab===tab)b.setAttribute("aria-current","page");else b.removeAttribute("aria-current")});
 const current=document.querySelector("#navigation [aria-current]");
 if(current&&matchMedia("(max-width:760px)").matches){
  $("navigation").scrollLeft=current.offsetLeft-$("navigation").offsetLeft-8;
 }
 if(focus){$("title-"+tab).focus({preventScroll:true});window.scrollTo({top:0,behavior:"instant"})}
 if(tab==="history"&&!hStarted&&!timeline&&!hBusy&&!active)hPreset(hDefault);
 if(tab==="graph")drawGraph();if(tab==="pareto"){renderSim();if(!state.sim&&!active){fillParams(defaultParams);runSimulation(defaultParams)}}
}
function ruleLabel(r){return !r?"Unmapped":r.kind==="pseudonymize"?"pseudonymize · "+r.namespace:r.kind==="bucket"?"bucket · "+r.width:r.kind}
function drawGraph(){
 const svg=$("dag"),pos=state.positions,names=Object.keys(state.c.tables).sort(),cycle=graphCycle(state.c),W=224,H=116;
 const maxX=Math.max(700,...names.map(n=>pos[n].x+W+40)),maxY=Math.max(380,...names.map(n=>pos[n].y+H+40));
 svg.setAttribute("viewBox",camera.x+" "+camera.y+" "+(maxX/camera.z)+" "+(maxY/camera.z));
 svg.replaceChildren();const defs=S("defs"),marker=S("marker",{id:"dag-arrow",markerWidth:8,markerHeight:8,refX:7,refY:4,orient:"auto",markerUnits:"strokeWidth"});marker.append(S("path",{d:"M0 0 L8 4 L0 8 Z",class:"marker-arrow"}));defs.append(marker);svg.append(defs);
 const connected=new Set([state.selectedTable]);
 const trace=$("trace").checked;
 for(const r of Object.values(state.c.relations)){
  if(r.from_table===state.selectedTable)connected.add(r.to_table);
  if(r.to_table===state.selectedTable)connected.add(r.from_table);
 }
 t("trace-summary",trace?shorten(state.selectedTable,20)+" · "+(connected.size-1)+" direct neighbors":"");
 const egroup=S("g",{"aria-hidden":"true"});
 for(const [id,r] of Object.entries(state.c.relations).sort(([a],[b])=>a.localeCompare(b))){
  const a=pos[r.from_table],b=pos[r.to_table];if(!a||!b)continue;
  let x1,y1,x2,y2,path;
  if(r.from_table===r.to_table){x1=a.x+W;y1=a.y+38;x2=a.x+W;y2=a.y+78;path="M"+x1+","+y1+" C"+(x1+75)+","+y1+" "+(x2+75)+","+y2+" "+x2+","+y2}
  else{const backwards=a.x>=b.x;x1=a.x+(backwards?0:W);y1=a.y+H/2;x2=b.x+(backwards?W:0);y2=b.y+H/2;const mid=(x1+x2)/2;path="M"+x1+","+y1+" C"+mid+","+y1+" "+mid+","+y2+" "+x2+","+y2}
  egroup.append(S("path",{d:path,class:"edge"+(cycle?" cyclic":"")+(trace?(r.from_table===state.selectedTable||r.to_table===state.selectedTable?" traced":" dim"):""),"marker-end":"url(#dag-arrow)"}));
  egroup.append(S("text",{x:(x1+x2)/2,y:(y1+y2)/2-8,"text-anchor":"middle",class:"edge-label"},shorten(id,14)));
 }
 svg.append(egroup);
 for(const n of names){
  const table=state.c.tables[n],{x,y}=pos[n],count=Object.keys(table.columns).length;
  const g=S("g",{transform:"translate("+x+" "+y+")",tabindex:"0",role:"button","aria-description":"Select table "+n+". Use arrow keys to move.","aria-pressed":n===state.selectedTable?"true":"false",class:"dag-node"+(n===state.selectedTable?" selected":trace&&connected.has(n)?" adjacent":""),"data-node":n});
  g.append(S("rect",{width:W,height:H,rx:9,class:"node-card"}),S("text",{x:14,y:26,class:"node-title"},shorten(n,24)),S("line",{x1:12,y1:40,x2:W-12,y2:40,class:"node-separator"}),
   S("text",{x:14,y:59,class:"node-key"},"PK  "+shorten(table.primary_key.join(", ")||"(none)",26)),
   S("text",{x:14,y:78,class:"node-meta"},count+" fields · "+Object.keys(table.columns).filter(k=>own(state.p.rules,n+"."+k)).length+" mapped"),
   S("text",{x:14,y:98,class:"node-meta"},Object.values(state.c.relations).filter(r=>r.from_table===n).length+" outgoing FK"));
  for(const node of g.querySelectorAll("text")) node.append(document.createTextNode(" "));
  g.addEventListener("keydown",e=>{
   if(e.key==="Enter"||e.key===" "){e.preventDefault();selectTable(n);focusGraphNode(n)}
   else if(["ArrowLeft","ArrowRight","ArrowUp","ArrowDown"].includes(e.key)){
    e.preventDefault();const p=state.positions[n];if(e.key==="ArrowLeft")p.x=Math.max(0,p.x-20);if(e.key==="ArrowRight")p.x+=20;if(e.key==="ArrowUp")p.y=Math.max(0,p.y-20);if(e.key==="ArrowDown")p.y+=20;drawGraph();focusGraphNode(n);
   }
  });svg.append(g);
 }
 t("zoom-value",Math.round(camera.z*100)+"%");t("graph-label",cycle?"Cyclic relation graph · "+cycle.join(" → "):"Child FK → parent PK · acyclic");
}
function focusGraphNode(n){for(const node of $("dag").querySelectorAll("[data-node]"))if(node.dataset.node===n){node.focus();break}}
function graphPoint(e){
 const svg=$("dag"),p=svg.createSVGPoint();p.x=e.clientX;p.y=e.clientY;const matrix=svg.getScreenCTM();return matrix?p.matrixTransform(matrix.inverse()):{x:0,y:0}
}
function selectTable(n){
 if(!own(state.c.tables,n))return;
 state.selectedTable=n;state.selectedColumn=Object.keys(state.c.tables[n].columns).sort()[0];renderInspector();drawGraph();
}
function renderInspector(){
 const names=Object.keys(state.c.tables).sort(),n=state.selectedTable,table=state.c.tables[n];
 setOptions($("table-select"),names,n);t("table-summary","Primary key order: "+(table.primary_key.join(" → ")||"None"));$("columns-list").replaceChildren();
 for(const key of Object.keys(table.columns).sort()){
  const col=table.columns[key],b=E("button","column-row");b.type="button";b.setAttribute("aria-pressed",key===state.selectedColumn?"true":"false");
  const main=E("span");if(table.primary_key.includes(key))main.append(E("span","pk-label","PK"+(table.primary_key.indexOf(key)+1)));
  main.append(E("strong",null,key),E("small",null,col.data_type+" · "+col.sensitivity.replaceAll("_"," ")));
  b.append(main,E("span","tag",shorten(ruleLabel(state.p.rules[n+"."+key]),19)));b.addEventListener("click",()=>{state.selectedColumn=key;renderInspector()});$("columns-list").append(b);
 }
 loadColumn();$("delete-table").disabled=names.length<=1;
}
function loadColumn(){
 const table=state.c.tables[state.selectedTable],key=state.selectedColumn,col=key?table.columns[key]:null;
 t("column-heading",col?"Edit "+shorten(key,35):"Add new field");$("col-name").value=col?key:"";$("col-name").readOnly=!!col;
 $("col-type").value=col?.data_type||"text";$("col-sensitivity").value=col?.sensitivity||"unknown";
 $("col-null").checked=col?.nullable||false;$("col-pk").checked=!!col&&table.primary_key.includes(key);
 const rule=col?state.p.rules[state.selectedTable+"."+key]:null;$("col-rule").value=rule?.kind||"";$("col-namespace").value=rule?.namespace||"";$("col-width").value=rule?.width||5;
 $("delete-field").disabled=!col||Object.keys(table.columns).length<=1;ruleInputs();
}
function ruleInputs(){
 const k=$("col-rule").value;$("namespace-wrap").hidden=k!=="pseudonymize";$("width-wrap").hidden=k!=="bucket";$("col-namespace").required=k==="pseudonymize";$("col-width").required=k==="bucket";
}
function editRelation(id){
 const r=state.c.relations[id];state.editRelation=id;
 $("relation-id").value=id;$("relation-id").readOnly=true;
 $("rel-from").value=r.from_table;$("rel-to").value=r.to_table;renderMapping(r.from_columns);
 $("relation-form").scrollIntoView({behavior:"smooth",block:"nearest"});
}
function resetRelation(){
 state.editRelation=null;$("relation-id").value="";$("relation-id").readOnly=false;
 const names=Object.keys(state.c.tables).sort();setOptions($("rel-from"),names,names.at(-1));setOptions($("rel-to"),names,names[0]);renderMapping();
}
function renderRelations(){
 const list=$("relation-list");list.replaceChildren();
 for(const [id,r] of Object.entries(state.c.relations).sort(([a],[b])=>a.localeCompare(b))){
  const row=E("div","relation-row"),d=E("div");d.append(E("strong","mono",id),E("p","small muted",r.from_table+"."+r.from_columns.join(", ")+" → "+r.to_table+"."+r.to_columns.join(", ")));
  const edit=E("button","quiet","Edit");edit.type="button";edit.addEventListener("click",()=>editRelation(id));
  const del=E("button","danger","Remove");del.type="button";del.addEventListener("click",()=>{try{updateModel(c=>{delete c.relations[id]});resetRelation()}catch(e){reportError(e)}});
  row.append(d,edit,del);list.append(row);
 }
 const names=Object.keys(state.c.tables).sort();
 const a=$("rel-from").value,b=$("rel-to").value;setOptions($("rel-from"),names,names.includes(a)?a:names.at(-1));setOptions($("rel-to"),names,names.includes(b)?b:names[0]);
 if(state.editRelation&&own(state.c.relations,state.editRelation)){const r=state.c.relations[state.editRelation];$("rel-from").value=r.from_table;$("rel-to").value=r.to_table;renderMapping(r.from_columns)}else{state.editRelation=null;$("relation-id").readOnly=false;renderMapping()}
}
function renderMapping(selected=[]){
 const from=state.c.tables[$("rel-from").value],to=state.c.tables[$("rel-to").value],box=$("rel-mapping");box.replaceChildren();
 if(!from||!to||!to.primary_key.length){box.append(E("p","small red","Parent has no primary key."));return}
 for(const [i,k] of to.primary_key.entries()){
  const label=E("label",null,"Child column for "+k),select=E("select");select.id="rel-map-"+i;select.required=true;
  const compatible=Object.keys(from.columns).filter(c=>from.columns[c].data_type===to.columns[k]?.data_type).sort();
  setOptions(select,[["","Select child column"],...compatible],selected[i]||"");label.append(select);box.append(label)
 }
}
function refreshModel(){
 syncPositions();refreshOverview();refreshDiagnostics();renderInspector();renderRelations();drawGraph();renderCandidateDetail();
 $("binding-note").className="notice"+(state.bound?"":" warn");t("binding-note",state.bound?"Contract digest bound. Policy changes still require compilation.":"Contract metadata changed: the previous policy digest binding is stale. Review and bind explicitly.");
}
function resetDemo(){
 resetHistory();
 clearVault();
 state.epoch++;cancelActive();state.c=clone(sampleContract);state.p=clone(samplePolicy);state.bound=true;state.prior=[];state.future=[];state.positions=graphLayout(state.c);state.selectedTable="customers";state.selectedColumn="customer_id";state.editRelation=null;camera={x:0,y:0,z:1};invalidate();state.scan=null;state.evidence=null;state.sim=null;state.selectedCandidate=null;state.simDirty=false;
 ["scan-file","import-contract","import-policy","native-file"].forEach(id=>$(id).value="");renderEvidenceFiles();fillParams(defaultParams);refreshModel();renderScan(null);renderEvidence(null);renderSim();resetRelation();status("Synthetic demo reset. Prior workspace state and undo history cleared.");
}
function simParams(){
 const raw=$("sim-widths").value.split(",").map(x=>x.trim());
 if(raw.some(x=>!/^[0-9]{1,2}$/.test(x)))throw new Error("invalid_width_grid");
 return {scenario:$("sim-scenario").value,customers:Number($("sim-customers").value),seed:Number($("sim-seed").value),minK:Number($("sim-k").value),maxLossBp:Math.round(Number($("sim-loss").value)*100),widths:raw.map(Number),weights:[0,1,2,3].map(i=>Number($("weight-"+i).value))};
}
function fillParams(p){
 $("sim-scenario").value=p.scenario;$("sim-customers").value=p.customers;$("sim-seed").value=p.seed;$("sim-k").value=p.minK;$("sim-loss").value=p.maxLossBp/100;$("sim-widths").value=p.widths.join(", ");p.weights.forEach((v,i)=>$("weight-"+i).value=v);
}
async function runSimulation(p){
 const epoch=state.epoch;
 try{
  const r=await job("simulate",[],{params:p});if(epoch!==state.epoch)return;
  state.sim=r;$("only-feasible").checked=false;try{const current=simParams();state.simDirty=JSON.stringify({...current,widths:[...current.widths].sort((a,b)=>a-b)})!==JSON.stringify(r.params)}catch{state.simDirty=true}
state.selectedCandidate=r.pareto_frontier[0]||r.candidates[0]?.id;renderSim();refreshOverview();status("Synthetic simulation completed. "+r.feasible_count+" feasible candidates; "+r.pareto_frontier.length+" nondominated.");
 }catch(e){reportError(e)}
}
function pickCandidate(id){
 if(!state.sim?.candidates.some(c=>c.id===id))return;state.selectedCandidate=id;drawChart();renderCandidateTable();renderCandidateDetail();
}
function candidateState(c){return c.pareto?"Pareto":c.status==="constraints_met_not_approval"?"Feasible":c.status==="unknown"?"Unknown":"Infeasible"}
function candidateColor(c){return c.pareto?"green":c.status==="constraints_met_not_approval"?"green":"amber"}
function candidateLabel(c){return c.width!==null&&c.width!==undefined?c.width+" years":c.label||"—"}
function drawChart(){
 const svg=$("pareto-chart");svg.replaceChildren();const all=state.sim?.candidates.filter(c=>Array.isArray(c.objectives))||[],points=$("only-feasible").checked?all.filter(c=>c.status==="constraints_met_not_approval"):all;
 const left=68,top=22,width=550,height=256;
 if(!points.length){svg.append(S("text",{x:330,y:170,class:"axis-text","text-anchor":"middle"},"No measured candidates to display"));return}
 const bound=v=>Math.min(1,Math.max(.05,Math.ceil(v*1.12*20)/20));
 const maxX=bound(Math.max(...points.map(c=>c.objectives.at(-1)))),maxY=bound(Math.max(...points.map(c=>c.objectives[0])));
 const X=v=>left+v/maxX*width,Y=v=>top+height-v/maxY*height;
 for(let i=0;i<=5;i++){
  const x=left+i*width/5,y=top+height-i*height/5;
  svg.append(S("line",{x1:x,y1:top,x2:x,y2:top+height,class:"grid-line"}),S("text",{x,y:top+height+18,class:"axis-text","text-anchor":"middle"},(maxX*i*20).toFixed(0)+"%"),
    S("line",{x1:left,y1:y,x2:left+width,y2:y,class:"grid-line"}),S("text",{x:left-8,y:y+4,class:"axis-text","text-anchor":"end"},(maxY*i*20).toFixed(0)+"%"));
 }
 svg.append(S("line",{x1:left,y1:top,x2:left,y2:top+height,class:"axis-line"}),S("line",{x1:left,y1:top+height,x2:left+width,y2:top+height,class:"axis-line"}),
   S("text",{x:left+width/2,y:326,class:"axis-title","text-anchor":"middle"},"Weighted utility loss →"),S("text",{x:16,y:top+height/2,transform:"rotate(-90 16 "+(top+height/2)+")",class:"axis-title","text-anchor":"middle"},"Mean match risk →"));
 for(const c of points){
  const x=X(c.objectives.at(-1)),y=Y(c.objectives[0]),selected=c.id===state.selectedCandidate;
  if(selected){
   svg.append(S("path",{d:"M"+left+" "+y+"H"+x+"V"+(top+height),class:"crosshair"}));
  }
  const cls=c.pareto?"frontier":c.status==="constraints_met_not_approval"?"feasible":"failed";
  const point=S("circle",{cx:x,cy:y,r:selected?8:6.5,"aria-pressed":String(selected),class:"chart-point "+cls+(selected?" selected":""),tabindex:"0",role:"button","aria-label":candidateLabel(c)+", mean risk "+pct(c.objectives[0])+", utility loss "+pct(c.objectives.at(-1))+", "+candidateState(c),"data-candidate":c.id});
  point.append(S("title",{},candidateLabel(c)+" · "+pct(c.objectives[0])+" risk · "+pct(c.objectives.at(-1))+" loss"));
  point.addEventListener("click",()=>pickCandidate(c.id));point.addEventListener("keydown",e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();pickCandidate(c.id);[...svg.querySelectorAll("[data-candidate]")].find(n=>n.dataset.candidate===c.id)?.focus()}});
  svg.append(point);if(selected)svg.append(S("text",{x:Math.min(left+width-6,Math.max(left+6,x)),y:Math.max(top+11,y-12),class:"point-label","text-anchor":"middle"},shorten(candidateLabel(c),24)));
 }
}
function renderCandidateTable(){
 const box=$("candidate-table");box.replaceChildren();
 let candidates=[...(state.sim?.candidates||[])];if($("only-feasible").checked)candidates=candidates.filter(c=>c.status==="constraints_met_not_approval");
 if(state.sortLoss)candidates.sort((a,b)=>(a.objectives?.at(-1)??Infinity)-(b.objectives?.at(-1)??Infinity)||a.id.localeCompare(b.id));
 if(!candidates.length){const tr=E("tr"),td=E("td","muted","No candidates in this view.");td.colSpan=7;tr.append(td);box.append(tr);return}
 for(const c of candidates){
  const tr=E("tr",c.id===state.selectedCandidate?"selected":""),first=E("td"),btn=E("button",null,c.id.replace("candidate_","#"));btn.type="button";btn.setAttribute("aria-label",btn.textContent+" · Inspect "+c.id);btn.setAttribute("aria-pressed",String(c.id===state.selectedCandidate));btn.addEventListener("click",()=>{
   pickCandidate(c.id);$("candidate-table").querySelector("button[aria-pressed=true]")?.focus({preventScroll:true});
  });first.append(btn);tr.append(first);
  for(const v of [candidateLabel(c),c.min_k??"—",pct(c.objectives?.[0]),pct(c.objectives?.[1]),pct(c.objectives?.at(-1))])tr.append(E("td",null,v));
  tr.append(E("td","status-cell "+candidateColor(c),candidateState(c)));box.append(tr);
 }
}
function metricTiles(items,cls="metric-detail"){
 const d=E("div",cls);for(const [k,v] of items){const cell=E("div");cell.append(E("small",null,k),E("strong",null,v));d.append(cell)}return d;
}
function renderCandidateDetail(){
 const c=state.sim?.candidates.find(x=>x.id===state.selectedCandidate),box=$("candidate-detail");box.replaceChildren();
 updateSelection(c);
 if(!c){tag("selected-tag","—");box.textContent="Select a point or table row.";$("apply-candidate").disabled=true;return}
 tag("selected-tag",candidateState(c),candidateColor(c));box.append(E("strong",null,candidateLabel(c)),metricTiles([["Minimum k",c.min_k??"—"],["Mean match risk",pct(c.objectives?.[0])],["Max match risk",pct(c.objectives?.[1])],["Weighted loss",pct(c.objectives?.at(-1))]]));
 if(c.reason?.length)box.append(E("p","amber small","Constraints: "+c.reason.join(", ")));
 if(c.query_losses){const list=E("div","detail-list");for(const q of c.query_losses){const r=E("div");r.append(E("span","small",q.id.replaceAll("_"," ")),E("strong","mono",pct(q.loss)));list.append(r)}box.append(list)}
 if(c.objective_exact){const det=E("details"),sum=E("summary",null,"Exact objective vector");det.append(sum,E("pre",null,c.objective_exact.map((x,i)=>state.sim.objective_order[i]+": "+x).join("\n")));box.append(det)}
 $("apply-candidate").disabled=!(!state.simDirty&&state.sim.protocol===SIM_PROTOCOL&&c.status==="constraints_met_not_approval"&&compatibleDemo(state.c,state.p,sampleContract,samplePolicy));
}
function renderComparison(){
 const a=state.sim?.candidates.find(c=>c.id===$("compare-a").value),b=state.sim?.candidates.find(c=>c.id===$("compare-b").value),box=$("comparison");box.replaceChildren();
 if(!a||!b){box.textContent="Select two candidates.";return}
 const table=E("table","compare-table"),head=E("thead"),hr=E("tr");["Metric","A","B"].forEach(x=>hr.append(E("th",null,x)));head.append(hr);const body=E("tbody");
 const vals=[["Bucket / rule",candidateLabel(a),candidateLabel(b)],["Min k",a.min_k??"—",b.min_k??"—"],["Mean risk",pct(a.objectives?.[0]),pct(b.objectives?.[0])],["Max risk",pct(a.objectives?.[1]),pct(b.objectives?.[1])],["Utility loss",pct(a.objectives?.at(-1)),pct(b.objectives?.at(-1))],["Status",candidateState(a),candidateState(b)]];
 for(const row of vals){const tr=E("tr");row.forEach(x=>tr.append(E("td",null,x)));body.append(tr)}table.append(head,body);box.append(table);
 if(a.objectives&&b.objectives)box.append(E("p","small muted","B − A: utility loss "+((b.objectives.at(-1)-a.objectives.at(-1))*100).toFixed(2)+" percentage points; mean risk "+((b.objectives[0]-a.objectives[0])*100).toFixed(2)+" points."));
}
function renderSim(){
 const r=state.sim;tag("sim-tag",r?r.pareto_frontier.length?"Frontier found":"No feasible candidate":"Not run",r?.pareto_frontier.length?"green":r?"amber":"");
 t("sim-source",r?r.protocol===SIM_PROTOCOL?SCENARIOS[r.params.scenario]+" · seed "+r.params.seed+(state.simDirty?" · previous settings":""):"Imported native objective report · not replayed":"Synthetic simulation");
 t("sim-count",r?.candidates.length??"—");t("sim-feasible",r?.feasible_count??"—");t("sim-frontier",r?.pareto_frontier.length??"—");t("sim-rows",r?.rows?r.rows.customers+r.rows.orders:"—");
 const opts=(r?.candidates||[]).map(c=>[c.id,candidateLabel(c)+" · "+c.id.replace("candidate_","#")]);
 const a=$("compare-a").value,b=$("compare-b").value;setOptions($("compare-a"),opts,opts.some(x=>x[0]===a)?a:opts[0]?.[0]);setOptions($("compare-b"),opts,opts.some(x=>x[0]===b)?b:opts.at(-1)?.[0]);
 drawChart();renderCandidateTable();renderCandidateDetail();renderComparison();refreshOverview();
}
function renderScan(r){
 state.scan=r;const box=$("scan-result");box.replaceChildren();t("scan-json",r?pretty(r):"");
 if(!r){tag("scan-tag","Not run");box.textContent="Select a local file or the synthetic sample.";return}
 if(r.status!=="scan_completed_not_release_approval"){tag("scan-tag","Rejected","red");box.append(E("p","red",r.code||r.status));return}
 tag("scan-tag","Completed","green");box.append(metricTiles([["Rows",r.rows],["Fields",r.fields_scanned],["Input bytes",r.input_bytes]],"result-metrics"));
 const list=E("dl","facts");for(const [name,counts] of Object.entries(r.candidates)){const row=E("div");row.append(E("dt",null,name.replaceAll("_"," ")),E("dd","mono",Object.values(counts).reduce((a,b)=>a+b,0)));list.append(row)}
 box.append(E("h3",null,"Candidate evidence counts"),list);if(!Object.keys(r.candidates).length)box.append(E("p","muted small","No candidate evidence under this profile."));
}
const evidenceDefs={public:[["Public envelope",8192],["Trusted public key (raw, 32 bytes)",32]],opening:[["Public envelope",8192],["Trusted public key (raw, 32 bytes)",32],["Private manifest",4*1024*1024]],chunk:[["Public envelope",8192],["Trusted public key (raw, 32 bytes)",32],["Private manifest",4*1024*1024],["Chunk proof",8192],["Chunk bytes",1024*1024]]};
function renderEvidenceFiles(){
 const box=$("evidence-files");box.replaceChildren();evidenceDefs[$("evidence-op").value].forEach(([name,cap],i)=>{const l=E("label",null,name),f=E("input");f.type="file";f.id="evidence-file-"+i;f.required=true;l.append(f,E("small","muted","Max "+cap.toLocaleString("en-US")+" bytes"));box.append(l)});
}
function renderEvidence(r){
 state.evidence=r;const box=$("evidence-result");box.replaceChildren();t("evidence-json",r?pretty(r):"");
 if(!r){tag("evidence-tag","Not run");box.textContent="No evidence has been verified.";refreshOverview();return}
 if(r.status==="error"){tag("evidence-tag","Rejected","red");box.append(E("p","red",r.code));refreshOverview();return}
 tag("evidence-tag","Verified","green");box.append(E("p","green",r.status.replaceAll("_"," ")));
 const d=E("dl","facts");for(const k of ["evidence_id","scope"]){const row=E("div");row.append(E("dt",null,k.replaceAll("_"," ")),E("dd","break",r[k]));d.append(row)}box.append(d,E("p","small muted","Integrity evidence is not semantic release replay or privacy approval."));refreshOverview();
}
function exportJSON(file,value){
 const url=URL.createObjectURL(new Blob([pretty(value)+"\n"],{type:"application/json"})),a=E("a");a.href=url;a.download=file;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);status("Private artifact exported locally. Review before sharing.");
}
function nativeSpec(){
 const p=state.sim.params,s=clone(sampleSpec);s.risk_profiles[0].min_k=p.minK;s.workload.forEach((q,i)=>q.weight=p.weights[i]);s.search.axes[0].widths=p.widths;s.search.max_utility_loss=(p.maxLossBp/10000).toFixed(4).replace(/0+$/,"").replace(/\.$/,"");return s;
}
function action(id,fn){$(id).addEventListener("click",()=>{try{fn()}catch(e){reportError(e)}})}
function form(id,fn){$(id).addEventListener("submit",async e=>{e.preventDefault();try{await fn()}catch(err){reportError(err)}})}
document.querySelectorAll("#navigation [data-tab]").forEach(b=>b.addEventListener("click",()=>navigate(b.dataset.tab)));
document.querySelectorAll("[data-go]").forEach(b=>b.addEventListener("click",()=>navigate(b.dataset.go)));
// CohortFold RC1 only stores a theme preference. No workspace content is persisted.
const colorScheme = matchMedia("(prefers-color-scheme: dark)");
let preference;
try { preference = localStorage.getItem("theme"); } catch {}
function applyTheme() {
 const mode = ["light","dark"].includes(preference) ? preference : (colorScheme.matches ? "dark" : "light");
 document.documentElement.dataset.theme = mode;
 const next = mode==="dark" ? "Light" : "Dark";
 t("theme",next);
 $("theme").setAttribute("aria-label","Switch to "+next.toLowerCase()+" theme");
}
applyTheme();
colorScheme.onchange = applyTheme;
action("theme",()=>{
 preference = document.documentElement.dataset.theme==="dark" ? "light" : "dark";
 try { localStorage.setItem("theme",preference); } catch {}
 applyTheme();
});
action("cancel-job",()=>cancelActive());action("reset-demo",resetDemo);
action("overview-compile",compilePlan);action("compile",compilePlan);action("bind",bindDigest);
action("undo",()=>restoreHistory(state.prior,state.future));action("redo",()=>restoreHistory(state.future,state.prior));
setOptions($("col-type"),TYPES,"text");setOptions($("new-pk-type"),TYPES,"text");setOptions($("col-sensitivity"),SENS.map(x=>[x,x.replaceAll("_"," ")]),"unknown");setOptions($("col-rule"),[["","Unmapped"],...RULES],"");
$("table-select").addEventListener("change",()=>selectTable($("table-select").value));$("col-rule").addEventListener("change",ruleInputs);
action("new-field",()=>{state.selectedColumn=null;renderInspector();$("col-name").focus()});
form("column-form",()=>{
 const name=$("col-name").value,meta={data_type:$("col-type").value,sensitivity:$("col-sensitivity").value,nullable:$("col-null").checked},primary=$("col-pk").checked;
 const kind=$("col-rule").value,rule=kind?{kind,...(kind==="bucket"?{width:Number($("col-width").value)}:kind==="pseudonymize"?{namespace:$("col-namespace").value}:{})}:null;
 const old=state.c.tables[state.selectedTable].columns[name],was=state.c.tables[state.selectedTable].primary_key.includes(name);
 const changed=!old||JSON.stringify(old)!==JSON.stringify(meta)||was!==primary;
 if(!state.selectedColumn&&own(state.c.tables[state.selectedTable].columns,name))throw new Error("column_exists");
 const table=state.selectedTable;updateModel((c,p)=>setColumn(c,p,table,name,meta,primary,rule),changed?"metadata":"policy");state.selectedColumn=name;renderInspector();
});
action("delete-field",()=>{const t0=state.selectedTable,n=state.selectedColumn;updateModel((c,p)=>removeColumn(c,p,t0,n));resetRelation()});
action("delete-table",()=>{const n=state.selectedTable;updateModel((c,p)=>removeTable(c,p,n));resetRelation()});
form("table-form",()=>{const n=$("new-table").value;updateModel((c,p)=>addTable(c,p,n,$("new-pk").value,$("new-pk-type").value));selectTable(n);$("new-table").value="";resetRelation()});
$("rel-from").addEventListener("change",()=>renderMapping());$("rel-to").addEventListener("change",()=>renderMapping());action("new-relation",resetRelation);
form("relation-form",()=>{
 const id=$("relation-id").value,from=$("rel-from").value,to=$("rel-to").value,cols=state.c.tables[to].primary_key.map((_,i)=>$("rel-map-"+i)?.value||"");
 updateModel(c=>setRelation(c,id,from,to,cols,state.editRelation===id));resetRelation();
});
action("fit",()=>{state.positions=graphLayout(state.c);camera={x:0,y:0,z:1};drawGraph()});
action("zoom-in",()=>{camera.z=Math.min(2.5,camera.z+.2);drawGraph()});action("zoom-out",()=>{camera.z=Math.max(.55,camera.z-.2);drawGraph()});
const dag=$("dag");
dag.addEventListener("pointerdown",e=>{
 if(e.button!==0)return;
 const node=e.target.closest("[data-node]"),pt=graphPoint(e);
 if(node){const n=node.dataset.node;drag={n,dx:pt.x-state.positions[n].x,dy:pt.y-state.positions[n].y};selectTable(n)}
 else{drag={startX:e.clientX,startY:e.clientY,x:camera.x,y:camera.y};}
 dag.setPointerCapture(e.pointerId);
});
dag.addEventListener("pointermove",e=>{
 if(!drag)return;if(drag.n){const pt=graphPoint(e);state.positions[drag.n]={x:Math.max(0,pt.x-drag.dx),y:Math.max(0,pt.y-drag.dy)}}else{const scale=dag.viewBox.baseVal.width/Math.max(1,dag.clientWidth);camera.x=drag.x-(e.clientX-drag.startX)*scale;camera.y=drag.y-(e.clientY-drag.startY)*scale}drawGraph();
});
for(const evt of ["pointerup","pointercancel","lostpointercapture"])dag.addEventListener(evt,()=>{drag=null});
$("sim-form").addEventListener("input",()=>{if(state.sim?.protocol===SIM_PROTOCOL){state.simDirty=true;renderCandidateDetail();t("sim-source",SCENARIOS[state.sim.params.scenario]+" · previous settings; run again")}}); 
form("sim-form",()=>runSimulation(simParams()));action("restore-simulation",()=>{fillParams(defaultParams);runSimulation(defaultParams)});
$("only-feasible").addEventListener("change",()=>{
 const visible=state.sim?.candidates.filter(c=>!$("only-feasible").checked||c.status==="constraints_met_not_approval")||[];
 if(!visible.some(c=>c.id===state.selectedCandidate))state.selectedCandidate=visible[0]?.id;
 drawChart();renderCandidateTable();renderCandidateDetail();
});action("sort-candidate",()=>{state.sortLoss=!state.sortLoss;t("sort-candidate",state.sortLoss?"Sort by candidate ID":"Sort by utility loss");renderCandidateTable()});
$("compare-a").addEventListener("change",renderComparison);$("compare-b").addEventListener("change",renderComparison);
action("apply-candidate",()=>{
 const c=state.sim?.candidates.find(x=>x.id===state.selectedCandidate);
 if(!c||state.simDirty||state.sim.protocol!==SIM_PROTOCOL||c.status!=="constraints_met_not_approval"||!compatibleDemo(state.c,state.p,sampleContract,samplePolicy))throw new Error("candidate_not_compatible");
 updateModel((contract,p)=>{p.rules["customers.age"]={kind:"bucket",width:c.width}},"policy");navigate("graph");status("Synthetic bucket width "+c.width+" applied to the draft only. Compile and independently review before native use.","warn");
});
action("import-native-button",()=>$("native-file").click());
$("native-file").addEventListener("change",async()=>{
 const epoch=state.epoch;try{const b=await fileBytes("native-file",4*1024*1024);if(epoch!==state.epoch)return;const r=await job("inspect",[b]);if(epoch!==state.epoch)return;state.sim=r;$("only-feasible").checked=false;state.simDirty=false;state.selectedCandidate=r.pareto_frontier[0]||r.candidates[0].id;renderSim();status("Native report objective and frontier consistency checked. No semantic replay.","warn")}catch(e){reportError(e)}finally{$("native-file").value=""}
});
form("scan-form",async()=>{const epoch=state.epoch,op=$("scan-format").value;try{const b=await fileBytes("scan-file",8*1024*1024);if(epoch!==state.epoch)return;const r=await job(op,[b]);if(epoch!==state.epoch)return;renderScan(r);status(r.status==="scan_completed_not_release_approval"?"Local scan completed. Review aggregate results.":"Rust scan rejected the input.",r.status==="scan_completed_not_release_approval"?"":"error")}catch(e){if(epoch!==state.epoch)return;renderScan({status:"error",code:safeError(e)});throw e}});
action("scan-demo",()=>{const epoch=state.epoch;job("jsonl",[from64(DEMO.scan)]).then(r=>{if(epoch===state.epoch){renderScan(r);status("Synthetic candidate scan completed.")}}).catch(e=>{if(epoch===state.epoch)reportError(e)})});
$("evidence-op").addEventListener("change",renderEvidenceFiles);
form("evidence-form",async()=>{
 const epoch=state.epoch,op=$("evidence-op").value,expected=$("evidence-id").value.trim(),scope=$("evidence-scope").value;
 try{const inputs=await Promise.all(evidenceDefs[op].map(([,cap],i)=>fileBytes("evidence-file-"+i,cap)));if(epoch!==state.epoch)return;
  const r=await job(op,inputs,{expected,scope});if(epoch!==state.epoch)return;renderEvidence(r);status("Evidence verification completed locally.")
 }catch(e){if(epoch!==state.epoch)return;renderEvidence({status:"error",code:safeError(e)});throw e}
});
action("evidence-demo",()=>{const epoch=state.epoch;job("public",[from64(DEMO.envelope),from64(DEMO.key)]).then(r=>{if(epoch===state.epoch){renderEvidence(r);status("Public synthetic signature vector verified.")}}).catch(e=>{if(epoch===state.epoch)reportError(e)})});
form("import-form",async()=>{
 status("Validating selected contract and policy locally…");
 const revision=state.rev,epoch=state.epoch,inputs=await Promise.all([fileBytes("import-contract",8*1024*1024),fileBytes("import-policy",8*1024*1024)]);
 if(epoch!==state.epoch)return;const backups=inputs.map(x=>x.slice(0));const r=await job("plan",inputs);
 if(revision!==state.rev)throw new Error("stale_revision");if(r.status!=="planned_not_executed")throw new Error("import_pair_rejected");
 const c=JSON.parse(dec.decode(backups[0])),p=JSON.parse(dec.decode(backups[1]));assertEditorShape(c,p);
 for(const rule of Object.values(p.rules))if(rule.kind==="bucket"&&!Number.isSafeInteger(rule.width))throw new Error("studio_integer_limit");
 adoptPair(c,p,r);
 $("import-contract").value="";$("import-policy").value="";status("Validated contract and policy imported atomically. Previous draft history cleared.");
});
action("export-contract",()=>exportJSON("zeroleak-contract.json",state.c));action("export-policy",()=>exportJSON("zeroleak-policy.json",state.p));
action("export-plan",()=>{if(validPlan())exportJSON("zeroleak-plan.json",state.plan)});
action("export-sim",()=>{if(state.sim)exportJSON("zeroleak-studio-report.json",state.sim)});
action("export-spec",()=>{if(state.sim?.protocol===SIM_PROTOCOL)exportJSON("zeroleak-analysis-spec.json",nativeSpec())});
window.addEventListener("pagehide",()=>cancelActive());
renderEvidenceFiles();refreshModel();resetRelation();fillParams(defaultParams);renderSim();

function adoptPair(c,p,r){
 resetHistory();
 // Replace only on successful validation. Do not retain old private work in history.
 state.epoch++;state.c=c;state.p=p;state.bound=true;state.prior=[];state.future=[];state.plan=r;state.rev++;state.planRev=state.rev;state.positions=graphLayout(c);camera={x:0,y:0,z:1};state.editRelation=null;syncPositions();state.scan=null;state.evidence=null;state.sim=null;state.selectedCandidate=null;state.simDirty=false;renderScan(null);renderEvidence(null);renderSim();refreshModel();resetRelation();
}

function restoreSection(focus){
 const tab=location.hash.slice(1)||"overview";
 if(tab!==state.tab && sectionNames.has(tab))navigate(tab,focus,false);
}
addEventListener("DOMContentLoaded",()=>restoreSection(false),{once:true});
addEventListener("hashchange",()=>restoreSection(true));
// The skip link moves keyboard focus without replacing a shareable section URL.
document.querySelector('a.skip[href="#workspace"]').addEventListener("click",event=>{
 event.preventDefault();
 $("workspace").focus();
});
