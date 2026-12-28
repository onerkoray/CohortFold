let timeline=null,hIndex=0,hEpoch=0,hBusy=false,hStarted=false;
const hDefault={size:120,widths:[12,9,15,8],shift:4,drift:2,seed:17,k:5,reuse:false};
function hNumber(x){
 if(x===null||x===undefined)return null;
 const [n,d="1"]=x.split("/");
 return Number(BigInt(n)*1000000000n/BigInt(d))/1e9;
}
function hPercent(x){return pct(hNumber(x))}
function hChange(x){
 const v=hNumber(x);return v===null?"—":(v>0?"+":"")+(100*v).toFixed(2)+" pp";
}
function hTable(id,labels,data){
 const table=E("table"),head=E("thead"),tr=E("tr"),body=E("tbody");
 labels.forEach(label=>tr.append(E("th",null,label)));head.append(tr);
 for(const row of data){
  const line=E("tr");
  row.forEach(value=>line.append(E("td",null,value??"—")));body.append(line);
 }
 table.append(head,body);$(id).replaceChildren(table);
}
function hFacts(id,rows){
 const d=E("dl","facts");
 for(const [key,value] of rows){const row=E("div");row.append(E("dt",null,key),E("dd",null,value??"—"));d.append(row)}
 $(id).replaceChildren(d);
}
function hPlot(series){
 const graph=$("h-graph"),svg=S("svg",{viewBox:"0 0 620 248",role:"img","aria-label":"Fixed-cohort risk and complete-wave workload loss. Numeric values in release comparison."});
 const lines=[series.map(s=>hNumber(s.fixed?.mean)),series.map(s=>hNumber(s.history?.mean)),series.map(s=>hNumber(s.utility.loss))];
 const max=Math.max(.1,Math.ceil(Math.max(...lines.flat().filter(v=>v!==null))*10)/10);
 const x=i=>54+542*i/(series.length-1),y=v=>210-192*v/max;
 for(let i=0;i<=4;i++){
  const v=max*i/4;
  svg.append(S("line",{x1:54,x2:596,y1:y(v),y2:y(v),class:"axis"}),S("text",{x:44,y:y(v)+4,"text-anchor":"end"},+(100*v).toFixed(1)+"%"));
 }
 svg.append(S("line",{x1:x(hIndex),x2:x(hIndex),y1:14,y2:212,stroke:"var(--line2)"}));
 series.forEach((_,i)=>svg.append(S("text",{x:x(i),y:234,"text-anchor":"middle"},"R"+(i+1))));
 lines.forEach((values,j)=>{
  const col=["var(--accent)","var(--amber)","var(--ok)"][j];
  values.forEach((v,i)=>{
   if(v===null)return;
   if(i&&values[i-1]!==null)svg.append(S("line",{x1:x(i-1),y1:y(values[i-1]),x2:x(i),y2:y(v),stroke:col,"stroke-width":2.3,"stroke-dasharray":j===2?"5 4":"none"}));
   const dot=S("circle",{cx:x(i),cy:y(v),r:i===hIndex?5:3.5,fill:col,stroke:"var(--panel)","stroke-width":1});
   dot.append(S("title",{},"R"+(i+1)+" · "+pct(v)));svg.append(dot);
  });
 });
 svg.onclick=e=>{
  const matrix=svg.getScreenCTM();
  if(!matrix)return;
  const point=new DOMPoint(e.clientX,e.clientY).matrixTransform(matrix.inverse());
  hIndex=Math.max(0,Math.min(series.length-1,Math.round((point.x-x(0))/(x(1)-x(0)))));
  hRender();
 };
 graph.replaceChildren(svg);
}
function hPairView(){
 if(!timeline)return;
 const p=timeline.metrics.pairs[Number($("h-pair").value)];
 t("h-overlap",p.shared+" shared · "+p.entered+" entered · "+p.departed+" departed · Jaccard "+hPercent(p.jaccard));
 hTable("h-links",["Link rule","Candidates","Correct","False pairs","Precision","Recall","Unique correct","Unique recall"],
  [p.qi,p.primary,p.interval].filter(Boolean).map((a,i)=>[["Exact QI label","Released primary key","Compatible intervals"][i],a.candidates,a.correct,a.false_pairs,hPercent(a.precision),hPercent(a.recall),a.unique_correct,hPercent(a.unique_recall)]));
 t("h-caption",(p.same_encoding?"":"Different QI encodings. Equal bucket labels may cover different intervals. ")+
  (p.interval?"Interval comparison allows up to "+(p.right-p.left)*timeline.metrics.interval_drift+" units of change across this pair. ":"")+"Unique pairs require a single match in both directions. Recall uses known overlap. No individual records are shown.");
}
function hRender(){
 const {series,cohort,pairs,min_k}=timeline.metrics,s=series[hIndex],h=s.history,u=s.utility;
 const items=[["Common cohort",cohort,"Across all "+series.length+" waves"],["Linked risk",hPercent(h?.mean),"Uniform within class"],["Excess risk",hChange(h?.excess),"Over strongest single wave"],["Workload loss",hPercent(u.loss),"Current release"]];
 $("h-metrics").replaceChildren(...items.map(([label,value,sub])=>{
  const a=E("article","metric");a.append(E("div","metric-label",label),E("div","metric-number",value),E("small",null,sub));return a;
 }));
 t("h-coverage",cohort?"Fixed cohort · "+cohort:"No common cohort");
 renderHistoryChart(series,cohort,min_k);
 $("h-select").replaceChildren(...series.map((r,i)=>{
  const button=E("button",i===hIndex?"primary":"secondary","R"+r.index);
  button.setAttribute("aria-pressed",String(i===hIndex));button.onclick=()=>{hIndex=i;hRender();$("h-select").children[i].focus({preventScroll:true})};return button;
 }));
 t("h-detail-title","R"+s.index+" · Conditional risk");
 if(h){
  const rows=[["Current / linked minimum k",s.fixed.min_k+" / "+h.min_k],["Linked maximum risk",hPercent(h.maximum)],["New singletons",h.newly_unique],["Linked below k = "+min_k,h.below_k],["Below k only after composition",h.composition_below_k],["Below k despite passing in full waves",h.hidden_below_k]];
  if(timeline.metrics.sensitive)rows.push(["Current / linked modal accuracy",hPercent(s.fixed.attribute?.modal_success)+" / "+hPercent(h.attribute?.modal_success)]);
  hFacts("h-detail",rows);
 }else t("h-detail","No person is present in every wave. Linked risk is undefined. Check pairwise overlap below.");
 hFacts("h-loss",[["Current / frozen loss",hPercent(u.loss)+" / "+hPercent(u.frozen)],["Change from first",hChange(u.from_first)],["Change from previous",hChange(u.from_previous)],["Data effect",hChange(u.data_effect)],["Policy effect",hChange(u.policy_effect)]]);
 hTable("h-table",["Release","Rows","Full risk","Fixed risk","Linked risk","Min k · linked","Below k","Loss","Δ loss"],
  series.map((s,i)=>[timeline.dates?.[i]||"R"+s.index+" · "+timeline.params.widths[i]+"y",s.rows,hPercent(s.full.mean),hPercent(s.fixed?.mean),hPercent(s.history?.mean),s.history?.min_k,s.history?.below_k,hPercent(s.utility.loss),hChange(s.utility.from_previous)]));
 const opts=pairs.map((p,i)=>[String(i),"R"+p.left+" → R"+p.right]);
 setOptions($("h-pair"),opts,String(pairs.findIndex(p=>p.left===(hIndex||1)&&p.right===Math.max(2,hIndex+1))));
 hPairView();
}
function hClear(){
 clearHistoryChart();
 hEpoch++;if(hBusy&&active)cancelActive();hBusy=false;timeline=null;
 for(const name of ["metrics","graph","select","detail","loss","links","table","pair","overlap","caption","coverage"])$("h-"+name).replaceChildren();
 $("h-file").value="";$("h-export").disabled=true;t("h-source","Analysis cleared. Run a scenario or inspect a native report.");
}
function hFill(p){
 for(const id of ["size","shift","drift","seed","k"])$("h-"+id).value=p[id];
 $("h-widths").value=p.widths.join(", ");$("h-reuse").value=p.reuse?"yes":"no";
}
async function hRun(p,file=false,initialIndex=null){
 if(active||hBusy){status("Wait for the current job or cancel it.","warn");return}
 const selected=file?$("h-file").files[0]:null;
 if(file&&!selected)return;
 hStarted=true;hClear();hBusy=true;const e=hEpoch;t("h-source","Computing locally…");
 try{
  if(file&&selected.size>2097152)throw new Error("input_byte_limit");
  const inputs=file?[await selected.arrayBuffer()]:[];
  if(e!==hEpoch)return;
  const result=await job(file?"history_inspect":"history",inputs,{params:p});
  if(e!==hEpoch)return;
  timeline=result;hIndex=initialIndex??(timeline.metrics.series.length-1);hRender();
  t("h-source",file?"Private native report · Arithmetic checked only. Replay the original releases in the CLI for verification.":"Synthetic scenario · Age as the only quasi-identifier. Linked risk assumes known trajectories.");
  $("h-export").disabled=false;
 }catch(err){if(e===hEpoch){hClear();t("h-source","Rejected or cancelled. No report loaded.");reportError(err)}}
 finally{if(e===hEpoch)hBusy=false}
}
function hPreset(p){hFill(p);hRun(p)}
form("h-form",()=>{
 const widths=$("h-widths").value.split(",").map(x=>/^\d+$/.test(x.trim())?Number(x):NaN);
 const p={widths,reuse:$("h-reuse").value==="yes"};
 for(const id of ["size","shift","drift","seed","k"])p[id]=Number($("h-"+id).value);
 return hRun(p);
});
$("h-form").addEventListener("input",()=>{if(timeline||hBusy)hClear()});
$("h-pair").addEventListener("change",hPairView);
action("h-reset",()=>hPreset(hDefault));
action("h-disjoint",()=>hPreset({...hDefault,shift:hDefault.size}));
action("h-repeat",()=>hPreset({...hDefault,drift:0,shift:0,widths:[12,12,12,12],reuse:true}));
action("h-clear",hClear);
action("h-import",()=>$("h-file").click());
$("h-file").addEventListener("change",()=>hRun(null,true));
action("h-export",()=>{if(timeline)exportJSON("zeroleak-history.json",timeline)});
