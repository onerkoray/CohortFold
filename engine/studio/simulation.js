/* Studio synthetic research profile v1. Exact rational arithmetic; no file/network APIs. */
"use strict";
const SIM_PROTOCOL="zeroleak-studio-simulation-v1";
const SCENARIOS=Object.freeze({balanced:"Balanced retail cohort",clustered:"Clustered customer ages",sparse:"Sparse customer ages"});
const QIDS=["customer_count","age_average","orders_total","age_order_distribution"];
const failSim=(condition,code)=>{if(!condition)throw new Error(code)};
function gcd(a,b){a=a<0n?-a:a;b=b<0n?-b:b;while(b){[a,b]=[b,a%b]}return a}
function frac(n,d=1n){n=BigInt(n);d=BigInt(d);failSim(d!==0n,"zero_denominator");if(d<0n){n=-n;d=-d}let g=gcd(n,d);return [n/g,d/g]}
const fadd=(a,b)=>frac(a[0]*b[1]+b[0]*a[1],a[1]*b[1]);
const fsub=(a,b)=>frac(a[0]*b[1]-b[0]*a[1],a[1]*b[1]);
const fmul=(a,b)=>frac(a[0]*b[0],a[1]*b[1]);
const fdiv=(a,b)=>frac(a[0]*b[1],a[1]*b[0]);
const fabs=a=>[a[0]<0n?-a[0]:a[0],a[1]];
const fcmp=(a,b)=>a[0]*b[1]<b[0]*a[1]?-1:a[0]*b[1]>b[0]*a[1]?1:0;
const fstring=a=>a[1]===1n?String(a[0]):a[0]+"/"+a[1];
const fnum=a=>Number(a[0])/Number(a[1]);
function parseFraction(s){
  failSim(typeof s==="string" && /^(0|[1-9][0-9]{0,119})(\/[1-9][0-9]{0,119})?$/.test(s),"invalid_exact_objective");
  const [n,d="1"]=s.split("/");const a=frac(n,d);
  failSim(fstring(a)===s && fcmp(a,frac(0))>=0 && fcmp(a,frac(1))<=0,"invalid_exact_objective");return a;
}
function strictKeys(obj,keys){failSim(obj!==null && typeof obj==="object" && !Array.isArray(obj) && Object.keys(obj).length===keys.length && keys.every(k=>Object.hasOwn(obj,k)),"invalid_fields")}
function boundedInt(v,min,max){failSim(Number.isSafeInteger(v)&&v>=min&&v<=max,"invalid_integer")}
function checkParams(p){
 strictKeys(p,["scenario","customers","seed","minK","maxLossBp","widths","weights"]);
 failSim(typeof p.scenario==="string"&&Object.hasOwn(SCENARIOS,p.scenario),"invalid_scenario");boundedInt(p.customers,20,1200);boundedInt(p.seed,0,9999);
 boundedInt(p.minK,1,100);boundedInt(p.maxLossBp,0,10000);
 failSim(Array.isArray(p.widths)&&p.widths.length>=1&&p.widths.length<=16,"invalid_grid");
 p.widths.forEach(v=>boundedInt(v,2,60));failSim(new Set(p.widths).size===p.widths.length,"duplicate_width");
 failSim(Array.isArray(p.weights)&&p.weights.length===4,"invalid_weights");p.weights.forEach(v=>boundedInt(v,1,10));
 return {...p,widths:[...p.widths].sort((a,b)=>a-b),weights:[...p.weights]};
}
function syntheticRows(input){
 const p=checkParams(input),ages=[];
 for(let i=0;i<p.customers;i++){
   const s=p.seed;
   ages.push(p.scenario==="balanced"?18+(i*37+s)%70:p.scenario==="clustered"?[24,36,49,61][(i+s)%4]+(Math.floor(i/4)*7+s)%9-4:18+(i*i*7+i*13+s)%70);
 }
 const orders=Array.from({length:p.customers*3},(_,i)=>({customer:(i+p.seed)%p.customers,total:100+(i*79+p.seed*13)%5000}));
 return {ages,orders};
}
function bucketAge(age,w){return Math.floor(age/w)*w}
function classRisk(ages,minK){
 const bins=new Map();for(const age of ages)bins.set(age,(bins.get(age)||0)+1);
 const ns=[...bins.values()],n=ages.length,k=Math.min(...ns);
 return {rows:n,classes:ns.length,min_k:k,mean_match_risk:frac(ns.length,n),max_match_risk:frac(1,k),
   unique_fraction:frac(ns.filter(x=>x===1).length,n),below_k_fraction:frac(ns.filter(x=>x<minK).reduce((a,b)=>a+b,0),n)};
}
function aggregates(ages,orders){
 const totals=new Map();let total=0n,sumAge=0n;
 for(const age of ages)sumAge+=BigInt(age);
 for(const o of orders){let amount=BigInt(o.total),age=ages[o.customer];total+=amount;totals.set(age,fadd(totals.get(age)||frac(0),frac(amount)))}
 return [new Map([["all",frac(ages.length)]]),new Map([["all",frac(sumAge,ages.length)]]),new Map([["all",frac(total)]]),totals];
}
function vectorLoss(a,b){
 let numerator=frac(0),denominator=frac(0);
 for(const k of new Set([...a.keys(),...b.keys()])){
   const x=a.get(k)||frac(0),y=b.get(k)||frac(0);
   numerator=fadd(numerator,fabs(fsub(x,y)));denominator=fadd(denominator,fadd(fabs(x),fabs(y)));
 }
 return denominator[0]===0n?frac(0):fdiv(numerator,denominator);
}
function isDominant(a,b){return a.length===b.length&&a.every((v,i)=>fcmp(v,b[i])<=0)&&a.some((v,i)=>fcmp(v,b[i])<0)}
function front(points){const feasible=points.filter(p=>p.feasible&&p.exact);return feasible.filter(p=>!feasible.some(q=>q.id!==p.id&&isDominant(q.exact,p.exact))).map(p=>p.id)}
function metricReport(r){return {rows:r.rows,classes:r.classes,min_k:r.min_k,mean_match_risk:fnum(r.mean_match_risk),max_match_risk:fnum(r.max_match_risk),unique_fraction:fnum(r.unique_fraction),below_k_fraction:fnum(r.below_k_fraction)}}
function simulate(input){
 const params=checkParams(input),{ages,orders}=syntheticRows(params);
 const baseline=aggregates(ages,orders),source=classRisk(ages,params.minK);
 const pts=params.widths.map((width,i)=>{
   const target=ages.map(a=>bucketAge(a,width)),r=classRisk(target,params.minK),q=aggregates(target,orders),losses=q.map((x,i)=>vectorLoss(baseline[i],x));
   const weighted=fdiv(losses.reduce((sum,x,i)=>fadd(sum,fmul(x,frac(params.weights[i]))),frac(0)),frac(params.weights.reduce((a,b)=>a+b,0)));
   const exact=[r.mean_match_risk,r.max_match_risk,weighted],reasons=[];
   if(r.min_k<params.minK)reasons.push("customer_age:min_k");
   if(fcmp(weighted,frac(params.maxLossBp,10000))>0)reasons.push("workload:max_loss");
   return {id:"candidate_"+String(i+1).padStart(3,"0"),width,feasible:reasons.length===0,exact,reason:reasons,
      min_k:r.min_k,risk:metricReport(r),query_losses:losses.map((x,i)=>({id:QIDS[i],loss:fnum(x),loss_exact:fstring(x)}))};
 });
 const pareto=front(pts);
 return {protocol:SIM_PROTOCOL,status:"synthetic_simulation_not_release_approval",params,rows:{customers:ages.length,orders:orders.length},
   objective_order:["customer_age:mean_match_risk","customer_age:max_match_risk","weighted_utility_loss"],source_risk:metricReport(source),
   candidates:pts.map(({exact,feasible,...p})=>({...p,status:feasible?"constraints_met_not_approval":"constraints_failed",objective_exact:exact.map(fstring),objectives:exact.map(fnum),pareto:pareto.includes(p.id)})),
   feasible_count:pts.filter(p=>p.feasible).length,pareto_frontier:pareto,
   limitations:["Synthetic deterministic cohort only; no real records are read or transformed.","One declared age QI, conditional known inclusion and uniform matching; not population re-identification probability.","Exact finite-grid three-objective dominance; no global optimum or release approval."]};
}
// Inspect native aggregate reports without claiming semantic replay or authenticity.
function inspectNative(v){
 failSim(v && v.schema_version===1 && v.engine_version==="0.4.0-preview.1" && v.mode==="optimize" && v.status==="analysis_completed_not_release_approval","unsupported_native_report");
 failSim(Array.isArray(v.objective_order)&&v.objective_order.length>=3&&v.objective_order.length<=49&&v.objective_order[0].endsWith(":mean_match_risk")&&v.objective_order[1].endsWith(":max_match_risk")&&v.objective_order.at(-1)==="weighted_utility_loss"&&v.objective_order.every(x=>typeof x==="string"&&/^[A-Za-z_][A-Za-z0-9_:]{0,150}$/.test(x))&&new Set(v.objective_order).size===v.objective_order.length,"invalid_objective_order");
 failSim(Array.isArray(v.candidates)&&v.candidates.length>0&&v.candidates.length<=64,"invalid_candidates");
 const ids=new Set(),points=[];
 for(const c of v.candidates){
   failSim(c&&typeof c.id==="string"&&/^candidate_[0-9]{3}$/.test(c.id)&&!ids.has(c.id),"invalid_candidate_id");ids.add(c.id);
   const a=c.assessment;failSim(a&&["unknown","constraints_failed","constraints_met_not_approval"].includes(a.status),"invalid_candidate_status");
   const feasible=a.status==="constraints_met_not_approval";
   failSim(Array.isArray(a.constraint_violations)&&a.constraint_violations.length<=64&&a.constraint_violations.every(x=>typeof x==="string"&&x.length<=180),"invalid_constraints");
   failSim(feasible?a.constraint_violations.length===0:a.constraint_violations.length>0,"inconsistent_feasibility");
   let exact=null;
   if(c.objective_exact!==null){
     failSim(Array.isArray(c.objective_exact)&&c.objective_exact.length===v.objective_order.length,"invalid_exact_vector");
     exact=c.objective_exact.map(parseFraction);
   }
   failSim((a.status==="unknown")===(exact===null),"inconsistent_unknown");
   failSim(c.rule_overrides&&typeof c.rule_overrides==="object"&&!Array.isArray(c.rule_overrides),"invalid_overrides");
   const rules=Object.entries(c.rule_overrides);failSim(rules.length>0&&rules.length<=4,"invalid_overrides");
   for(const [k,r] of rules){failSim(/^[A-Za-z_][A-Za-z0-9_]{0,63}\.[A-Za-z_][A-Za-z0-9_]{0,63}$/.test(k)&&r&&r.kind==="bucket"&&Number.isSafeInteger(r.width)&&r.width>=2,"invalid_override")}
   const minK=a.risks?.[0]?.target?.min_k;
   if(exact){
     boundedInt(minK,1,100000);
     failSim(fcmp(exact[1],frac(1,minK))===0,"inconsistent_min_k");
     const names=[],metrics=[];
     failSim(Array.isArray(a.risks)&&a.risks.length>=1&&a.risks.length<=16,"invalid_risks");
     for(const profile of a.risks){
       failSim(profile&&typeof profile.id==="string"&&profile.target?.status==="measured","invalid_risk");
       boundedInt(profile.target.min_k,1,100000);
       names.push(profile.id+":mean_match_risk",profile.id+":max_match_risk");
       metrics.push(profile.target.mean_match_risk,profile.target.max_match_risk);
       if(profile.target.max_t!==null){names.push(profile.id+":max_t");metrics.push(profile.target.max_t)}
     }
     names.push("weighted_utility_loss");metrics.push(a.utility?.weighted_loss);
     failSim(JSON.stringify(names)===JSON.stringify(v.objective_order)&&metrics.every((x,i)=>typeof x==="number"&&Number.isFinite(x)&&Math.abs(x-fnum(exact[i]))<=1e-12),"inconsistent_objective_metrics");
   }
   points.push({id:c.id,exact,feasible,status:a.status,width:null,label:rules.map(([k,r])=>k+" / "+r.width).join("; "),min_k:exact?minK:null,reason:a.constraint_violations});
 }
 const pf=front(points);
 failSim(Array.isArray(v.pareto_frontier)&&v.pareto_frontier.length===pf.length&&new Set(v.pareto_frontier).size===pf.length&&pf.every(id=>v.pareto_frontier.includes(id))&&v.feasible_count===points.filter(x=>x.feasible).length,"inconsistent_frontier");
 return {protocol:"native-report-inspection-v1",status:"imported_native_report_not_replayed",objective_order:[...v.objective_order],feasible_count:v.feasible_count,pareto_frontier:pf,candidates:points.map(({exact,feasible,...p})=>({...p,objective_exact:exact?exact.map(fstring):null,objectives:exact?exact.map(fnum):null,pareto:pf.includes(p.id)})),limitations:["Only exact objective-vector dominance and reported feasibility consistency are checked; no provenance, source data, semantic replay or release approval."]};
}
// Bounded JSON parser for imported reports. Duplicate keys are rejected before
// object creation; JSON strings are decoded by the platform JSON parser.
function strictJSON(text){
 let i=0,nodes=0;
 const ws=()=>{while(i<text.length&&/[\x20\t\r\n]/.test(text[i]))i++};
 function str(){
  failSim(text[i]==='"',"invalid_json");const start=i++;let escaped=false;
  while(i<text.length){const ch=text[i++];if(escaped){escaped=false;continue}if(ch==="\\"){escaped=true;continue}if(ch==='"')return JSON.parse(text.slice(start,i));if(ch.charCodeAt(0)<32)throw new Error("invalid_json")}
  throw new Error("invalid_json");
 }
 function val(depth){
  failSim(depth<=48&&++nodes<=200000,"report_complexity_limit");ws();const c=text[i];
  if(c==='"')return str();
  if(c==="{"){
   i++;ws();const obj=Object.create(null);if(text[i]==="}"){i++;return obj}
   while(true){ws();const k=str();failSim(!Object.hasOwn(obj,k),"duplicate_json_key");ws();failSim(text[i++]===":","invalid_json");obj[k]=val(depth+1);ws();const next=text[i++];if(next==="}")return obj;failSim(next===",","invalid_json")}
  }
  if(c==="["){i++;ws();const arr=[];if(text[i]==="]"){i++;return arr}while(true){arr.push(val(depth+1));ws();const next=text[i++];if(next==="]")return arr;failSim(next===",","invalid_json")}}
  const match=/^(?:true|false|null|-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[Ee][+-]?[0-9]+)?)/.exec(text.slice(i));
  failSim(match!==null,"invalid_json");i+=match[0].length;const v=JSON.parse(match[0]);failSim(typeof v!=="number"||Number.isFinite(v),"invalid_json");return v;
 }
 const result=val(0);ws();failSim(i===text.length,"invalid_json");return result;
}
