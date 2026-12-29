// Overview always uses the public, fixed example. Never mirror imported reports here.
// Each tuple is [single, linked, linkage only]. Checked against Studio in check-history.mjs.
const previewCounts=[[0,0,0],[4,14,10],[2,29,23],[6,49,41]];
let previewIndex=3,previewTimer=null;
function stopPreview(){
 clearInterval(previewTimer);
 previewTimer=null;
 const play=$("preview-play");
 play.dataset.running="false";
 play.title="Play release history";
 play.setAttribute("aria-label",play.title);
}
function countChart(box,values,index,choose){
 const width=560,height=182,base=151;
 const x=i=>57+(width-83)*i/(values.length-1);
 const upper=Math.max(1,...values.flatMap(v=>v.slice(0,2)));
 const scale=10**Math.floor(Math.log10(upper/5));
 const step=Math.max(1,Math.ceil(upper/5/scale)*scale);
 const y=v=>base-(base-16)*v/(5*step);
 const svg=S("svg",{viewBox:"0 0 "+width+" "+height,role:"img",
  "aria-label":"Small groups, single and linked counts. "+values.map(([a,b],i)=>"R"+(i+1)+": "+a+" and "+b).join(". ")});
 const id=box.id+"-gradient",gradient=S("linearGradient",{id,x2:0,y2:1});
 gradient.append(S("stop",{"stop-color":"var(--accent)","stop-opacity":.24}),S("stop",{offset:1,"stop-color":"var(--accent)","stop-opacity":.01}));
 const defs=S("defs");defs.append(gradient);svg.append(defs);
 for(let i=0;i<=5;i++){
  const v=i*step;
  svg.append(S("line",{x1:51,x2:width-10,y1:y(v),y2:y(v),class:"guide"}),
   S("text",{x:47,y:y(v)+4,"text-anchor":"end"},v));
 }
 const coords=n=>values.map((v,i)=>x(i)+","+y(v[n])).join(" ");
 svg.append(S("polygon",{points:coords(1)+" "+x(values.length-1)+","+base+" "+x(0)+","+base,fill:"url(#"+id+")"}),
  S("line",{x1:x(index),x2:x(index),y1:8,y2:base,class:"cursor"}));
 for(const n of [1,0]){
  const color=n?"var(--accent)":"var(--amber)";
  svg.append(S("polyline",{points:coords(n),fill:"none",stroke:color,"stroke-width":2.6,"stroke-dasharray":n?"none":"6 5"}));
  values.forEach((v,i)=>{
   const point=S("circle",{cx:x(i),cy:y(v[n]),r:i===index?6:4,fill:i===index?color:"var(--panel)",stroke:i===index?"var(--panel)":color,"stroke-width":2});
   point.append(S("title",{},"R"+(i+1)+" · "+(n?"Linked":"Single")+" "+v[n]));svg.append(point);
   if(n&&box.id==="h-graph")svg.append(S("text",{x:x(i),y:173,"text-anchor":"middle"},"R"+(i+1)));
  });
 }
 svg.onclick=e=>{
  const pt=svg.getScreenCTM();
  if(!pt)return;
  const pos=new DOMPoint(e.clientX,e.clientY).matrixTransform(pt.inverse()).x;
  choose(Math.max(0,Math.min(values.length-1,Math.round((pos-x(0))/(x(1)-x(0))))));
 };
 box.replaceChildren(svg);
}
function previewAt(index){
 previewIndex=index;
 const [single,linked,only]=previewCounts[index];
 t("preview-single",single);t("preview-linked",linked);
 t("preview-note","R"+(index+1)+" · "+linked+" members in groups under 5 after linking, "+single+" in this release alone. "+only+" fall below 5 only after linking.");
 [...$("preview-releases").children].forEach((b,i)=>b.setAttribute("aria-pressed",String(i===index)));
 countChart($("preview-chart"),previewCounts,index,choosePreview);
}
function choosePreview(i){stopPreview();previewAt(i)}
previewCounts.forEach((_,i)=>{
 const b=E("button",null,"Release "+(i+1));
 b.onclick=()=>choosePreview(i);
 $("preview-releases").append(b);
});
action("preview-play",()=>{
 if(previewTimer!==null){stopPreview();return}
 if(previewIndex===3)previewAt(0);
 const play=$("preview-play");
 play.dataset.running="true";play.title="Pause release history";play.setAttribute("aria-label",play.title);
 previewTimer=setInterval(()=>{previewAt(previewIndex+1);if(previewIndex===3)stopPreview()},2200);
});
document.addEventListener("visibilitychange",()=>{if(document.hidden)stopPreview()});
window.addEventListener("pagehide",stopPreview);
choosePreview(3);

function resetHistory(){
 hClear();hStarted=false;hFill(hDefault);choosePreview(3);
 $("h-count").setAttribute("aria-pressed","false");
 $("h-risk").setAttribute("aria-pressed","true");
 $("trace").checked=false;
 $("policy-filters").replaceChildren();
}
action("preview-open",()=>{
 // Only seed a new session. An open report, edited form or cleared analysis wins.
 if(!hStarted&&!hBusy&&!active){
  $("h-count").setAttribute("aria-pressed","true");
  $("h-risk").setAttribute("aria-pressed","false");
  hFill(hDefault);hRun(hDefault,false,previewIndex);
 }
 navigate("history");
});
function clearHistoryChart(){
 $("h-readout").replaceChildren();$("h-readout").hidden=true;
 $("h-legend").hidden=true;$("h-modes").hidden=true;
 t("h-explain","Run a simulation or inspect a report to compare releases.");
}
function renderHistoryChart(series,cohort,k){
 const counts=$("h-count").getAttribute("aria-pressed")==="true";
 $("h-modes").hidden=false;
 $("h-readout").hidden=!counts||!cohort;
 $("h-legend").hidden=counts;
 if(!counts){
  hPlot(series);
  t("h-explain","Risk uses the same people across releases. Workload loss uses each entire release. Select a release to inspect its values.");
  return;
 }
 if(!cohort){
  $("h-graph").replaceChildren();
  t("h-explain","No common cohort. Group counts are undefined. Switch to Risk & loss to inspect workload loss.");
  return;
 }
 const data=series.map(r=>[r.fixed.below_k,r.history.below_k,r.history.composition_below_k]);
 const [single,linked,only]=data[hIndex];
 const readout=$("h-readout");readout.replaceChildren();
 for(const [label,n] of [["Linked releases",linked],["This release",single]]){
  const div=E("div",null,label);div.append(E("strong",null,n));readout.append(div);
 }
 countChart($("h-graph"),data,hIndex,i=>{hIndex=i;hRender()});
 t("h-explain","R"+(hIndex+1)+" · Members in groups smaller than "+k+". "+only+" of "+linked+" fall below the threshold only after linking.");
}
for(const mode of ["h-risk","h-count"])action(mode,()=>{
 if(!timeline)return;
 for(const id of ["h-risk","h-count"])$(id).setAttribute("aria-pressed",String(mode===id));
 const m=timeline.metrics;renderHistoryChart(m.series,m.cohort,m.min_k);
});

// Group field names from the current draft. Insert imported metadata as text only.
function renderPolicies(){
 const filters=$("policy-filters"),strip=$("policy-strip"),list=$("policy-fields");
 const selected=filters.querySelector("[aria-pressed=true]")?.dataset.rule;
 const fields=[];
 for(const table of Object.keys(state.c.tables).sort()){
  for(const col of Object.keys(state.c.tables[table].columns).sort()){
   const path=table+"."+col;
   const rule=state.p.rules[path];
   fields.push({path,rule,table,col,kind:rule?.kind||"unmapped"});
  }
 }
 const groups=["unmapped","pseudonymize","bucket","redact","drop","keep"].map(kind=>({
  kind,count:fields.filter(f=>f.kind===kind).length
 })).filter(g=>g.count);
 const activeRule=groups.some(g=>g.kind===selected)?selected:null;
 t("policy-caption","Current draft · "+fields.length+" fields across "+Object.keys(state.c.tables).length+" tables");
 strip.replaceChildren();filters.replaceChildren();
 let offset=0;
 const svg=S("svg",{viewBox:"0 0 1000 12",preserveAspectRatio:"none"});
 for(const {kind,count} of groups){
  const w=1000*count/fields.length;
  svg.append(S("rect",{x:offset,width:w,height:12,class:"rule-"+kind}));offset+=w;
  const b=E("button","rule-"+kind);
  b.dataset.rule=kind;b.setAttribute("aria-pressed",String(kind===activeRule));
  b.append(E("span",null,kind),E("strong",null,count));
  b.onclick=()=>filter(kind===activeRule?null:kind);
  filters.append(b);
 }
 strip.append(svg);
 function filter(kind){
  for(const b of filters.children)b.setAttribute("aria-pressed",String(kind===b.dataset.rule));
  renderPolicies();
  const focus=[...filters.children].find(b=>b.dataset.rule===(kind||activeRule));
  (focus||$("policy-all")).focus({preventScroll:true});
 }
 $("policy-all").onclick=()=>filter(null);
 $("policy-all").disabled=!activeRule;
 const rows=fields.filter(f=>!activeRule||f.kind===activeRule);
 t("field-title",(activeRule?"Matching fields":"All fields")+" · "+rows.length);
 list.replaceChildren();
 for(const f of rows){
  const b=E("button","field-link rule-"+f.kind);
  b.append(E("span","mono break",f.path),E("span","tag",ruleLabel(f.rule)),E("span","arrow","→"));
  b.onclick=()=>{
   state.selectedTable=f.table;state.selectedColumn=f.col;
   renderInspector();navigate("graph");
   const field=$("columns-list").querySelector("[aria-pressed=true]");
   field?.focus({preventScroll:true});field?.scrollIntoView({block:"nearest"});
  };
  list.append(b);
 }
}
$("trace").onchange=drawGraph;

// Selection and comparison never mutate the draft.
function updateSelection(candidate){
 const box=$("sim-focus");box.hidden=!candidate;
 t("sim-readout",candidate?candidateLabel(candidate)+" · "+candidateState(candidate)+" · Mean risk "+
  pct(candidate.objectives?.[0])+" · Loss "+pct(candidate.objectives?.at(-1)):"");
}
for(const key of ["a","b"])action("set-"+key,()=>{
 const item=state.sim?.candidates.find(c=>c.id===state.selectedCandidate);
 if(!item)return;
 $("compare-"+key).value=item.id;renderComparison();
 t("sim-readout","Scenario "+key.toUpperCase()+" set to "+candidateLabel(item)+" · "+candidateState(item));
});
action("view-comparison",()=>{$("compare-heading").focus();$("compare-heading").scrollIntoView({block:"center"})});

// Search only the fixed navigation labels. Never index draft fields or vault contents.
const switcher=$("switcher"),query=$("jump-query");
const sections=[...$("navigation").querySelectorAll("[data-tab]")];
function searchSections(){
 const q=query.value.trim().toLowerCase(),list=$("jump-list");
 list.replaceChildren();
 for(const source of sections){
  if(!source.textContent.toLowerCase().includes(q))continue;
  const b=E("button","jump-item");
  b.append(source.querySelector("svg").cloneNode(true),E("span",null,source.textContent.trim()));
  b.onclick=()=>{switcher.close();navigate(source.dataset.tab)};
  list.append(b);
 }
 if(!list.children.length)list.append(E("p","muted","No matching section."));
}
function openSwitcher(){
 stopPreview();query.value="";searchSections();switcher.showModal();query.focus();
}
action("jump",openSwitcher);action("jump-close",()=>switcher.close());
switcher.onclose=()=>{query.value="";$("jump-list").replaceChildren()};
query.oninput=searchSections;
switcher.addEventListener("keydown",e=>{
 const items=[...$("jump-list").querySelectorAll("button")];
 const i=items.indexOf(document.activeElement);
 if(e.key==="Enter"&&e.target===query){e.preventDefault();items[0]?.click()}
 if(items.length&&(i>=0||e.target===query)&&["ArrowDown","ArrowUp"].includes(e.key)){
  e.preventDefault();
  const next=e.key==="ArrowDown"?i+1:(i<=0?items.length-1:i-1);
  items[next%items.length].focus();
 }
});
document.addEventListener("keydown",e=>{
 if(e.key==="Escape")stopPreview();
 if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==="k"&&!e.altKey&&!e.shiftKey&&
    !e.target.closest?.("input,textarea,select,[contenteditable]")){
  e.preventDefault();if(!switcher.open)openSwitcher();
 }
});

// A partly visible tab can receive keyboard focus without scrolling into view.
$("navigation").addEventListener("focusin",event=>{
 const item=event.target.closest("button[data-tab]"),bar=event.currentTarget;
 if(!item||!item.matches(":focus-visible")||bar.scrollWidth<=bar.clientWidth)return;
 const bounds=bar.getBoundingClientRect(),rect=item.getBoundingClientRect();
 if(rect.left<bounds.left)bar.scrollLeft-=Math.ceil(bounds.left-rect.left);
 else if(rect.right>bounds.right)bar.scrollLeft+=Math.ceil(rect.right-bounds.right);
});
