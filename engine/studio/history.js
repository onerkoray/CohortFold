/* Synthetic timeline and independent arithmetic checks for private reports. */
const HPROTOCOL="zeroleak-history-v1";
function hCount(values){
 const bins=new Map();
 for(const v of values)bins.set(v,1+(bins.get(v)||0));
 return bins;
}
function hRatio(n,d){return d?fstring(frac(n,d)):null}
function hRisk(bins,n,k){
 const sizes=Array.from(bins.values()),min=Math.min(...sizes);
 return {classes:sizes.length,min_k:min,mean:hRatio(sizes.length,n),maximum:hRatio(1,min),
  singletons:sizes.filter(x=>x===1).length,below_k:sizes.filter(x=>x<k).reduce((x,y)=>x+y,0)};
}
function hInterval(a,b,d,common){
 const left=hCount([...a.values()].map(v=>v[0])),right=hCount([...b.values()].map(v=>v[0]));
 const match=(x,y)=>x<=y+b.width-1+d&&y<=x+a.width-1+d;
 const forward=new Map(),reverse=new Map();
 let total=0,hits=0,one=0,correct=0;
 for(const [x,n] of left)for(const [y,m] of right)if(match(x,y)){
  total+=n*m;forward.set(x,(forward.get(x)||0)+m);reverse.set(y,(reverse.get(y)||0)+n);
 }
 const mutual=(x,y)=>forward.get(x)===1&&reverse.get(y)===1;
 for(const x of left.keys())for(const y of right.keys())if(match(x,y)&&mutual(x,y))one++;
 for(const id of common){
  const x=a.get(id)[0],y=b.get(id)[0];
  if(match(x,y)){hits++;if(mutual(x,y))correct++}
 }
 return {candidates:total,correct:hits,false_pairs:total-hits,precision:hRatio(hits,total),recall:hRatio(hits,common.length),
  unique_pairs:one,unique_correct:correct,unique_precision:hRatio(correct,one),unique_recall:hRatio(correct,common.length)};
}
function hPair(a,b,i,j,drift){
 const common=[...a.keys()].filter(id=>b.has(id));
 function rates(index){
  const left=hCount([...a.values()].map(v=>v[index])),right=hCount([...b.values()].map(v=>v[index]));
  let all=0,hits=0,unique=0,correct=0;
  for(const [label,n] of left){const m=right.get(label)||0;all+=n*m;if(n===1&&m===1)unique++}
  for(const id of common){
   const v=a.get(id)[index];
   if(v===b.get(id)[index]){hits++;if(left.get(v)===1&&right.get(v)===1)correct++}
  }
  return {candidates:all,correct:hits,false_pairs:all-hits,precision:hRatio(hits,all),recall:hRatio(hits,common.length),
   unique_pairs:unique,unique_correct:correct,unique_precision:hRatio(correct,unique),unique_recall:hRatio(correct,common.length)};
 }
 const shared=common.length;
 return {left:i+1,right:j+1,shared,departed:a.size-shared,entered:b.size-shared,jaccard:hRatio(shared,a.size+b.size-shared),
  same_encoding:a.width===b.width,qi:rates(0),primary:rates(1),interval:hInterval(a,b,drift*(j-i),common)};
}
function hWeighted(values,w){
 if(values.includes(null))return null;
 return fdiv(values.reduce((sum,v,i)=>fadd(sum,fmul(v,frac(w[i]))),frac(0)),frac(w.reduce((a,b)=>a+b)));
}
function hSim(p){
 strictKeys(p,["size","widths","shift","drift","seed","k","reuse"]);
 boundedInt(p.size,20,5000);boundedInt(p.shift,0,p.size);boundedInt(p.drift,0,5);
 boundedInt(p.seed,0,9999);boundedInt(p.k,1,100000);
 failSim(typeof p.reuse==="boolean"&&Array.isArray(p.widths),"invalid_inputs");boundedInt(p.widths.length,2,12);
 const weights=[1,2,1,2],waves=[],series=[],pairs=[];
 let base,previous;
 p.widths.forEach((w,j)=>{
  boundedInt(w,2,60);
  const map=new Map(),ages=[],orders=[];
  map.width=w;
  for(let z=0;z<p.size;z++){
   const i=z+p.shift*j,a=20+(i*37+p.seed)%60+j*p.drift*(1+i%3);
   ages.push(a);orders.push({customer:z,total:100+(i*79+p.seed*13+j*31)%5000});
   map.set(i,[bucketAge(a,w),p.reuse?i:j*1000000+i]);
  }
  const ref=aggregates(ages,orders);
  function losses(width){return aggregates(ages.map(a=>bucketAge(a,width)),orders).map((v,i)=>vectorLoss(ref[i],v))}
  const actual=losses(w),locked=losses(p.widths[0]),loss=hWeighted(actual,weights),fixed=hWeighted(locked,weights);
  if(!j)base=loss;
  const utility={query_loss:actual.map(fstring),frozen_query_loss:locked.map(fstring),loss:fstring(loss),frozen:fstring(fixed),
   from_first:fstring(fsub(loss,base)),from_previous:j?fstring(fsub(loss,previous)):null,
   data_effect:fstring(fsub(fixed,base)),policy_effect:fstring(fsub(loss,fixed))};
  previous=loss;
  series.push({index:j+1,rows:p.size,full:hRisk(hCount([...map.values()].map(x=>x[0])),p.size,p.k),fixed:null,history:null,utility});
  waves.push(map);
 });
 const ids=[...waves[0].keys()].filter(id=>waves.every(w=>w.has(id))),n=ids.length;
 let best=0,last=0;
 const safe=new Set(ids),stable=new Set(ids);
 let old=new Map();
 for(let j=0;j<waves.length;j++){
  const w=waves[j];
  for(let i=j+1;i<waves.length;i++)pairs.push(hPair(w,waves[i],j,i,3*p.drift));
  if(!n)continue;
  const full=hCount([...w.values()].map(x=>x[0])),single=hCount(ids.map(id=>w.get(id)[0]));
  const labels=ids.map(id=>JSON.stringify(waves.slice(0,j+1).map(x=>x.get(id)[0])));
  const cumulative=hCount(labels);
  let newly=0,hidden=0,composition=0;
  ids.forEach((id,i)=>{
   const label=w.get(id)[0],count=cumulative.get(labels[i]);
   if(full.get(label)<p.k)safe.delete(id);
   if(single.get(label)<p.k)stable.delete(id);
   if(count===1&&old.get(id)>1)newly++;
   if(count<p.k&&safe.has(id))hidden++;
   if(count<p.k&&stable.has(id))composition++;
   old.set(id,count);
  });
  best=Math.max(best,single.size);
  series[j].fixed=hRisk(single,n,p.k);
  series[j].history={...hRisk(cumulative,n,p.k),excess:hRatio(cumulative.size-best,n),
   increment:hRatio(j?cumulative.size-last:0,n),newly_unique:newly,hidden_below_k:hidden,composition_below_k:composition};
  last=cumulative.size;
 }
 return {protocol:HPROTOCOL,status:"synthetic_history",params:p,metrics:{cohort:n,min_k:p.k,weights,sensitive:false,interval_drift:3*p.drift,series,pairs}};
}
function hInspect(report){
 const valid=x=>failSim(x,"history_inconsistent");
 strictKeys(report,["protocol","version","status","dates","bindings","contract_sha256","spec_sha256","manifest_sha256","metrics"]);
 valid(report.protocol===HPROTOCOL&&report.version==="0.9.0-preview.1"&&report.status==="verified_inputs_private_analysis");
 const m=report.metrics;
 strictKeys(m,["cohort","min_k","weights","sensitive","interval_drift","series","pairs"]);
 if(m.interval_drift!==null)boundedInt(m.interval_drift,0,1000000);
 const {cohort:n,min_k:k,series,weights,pairs}=m;
 valid([series,weights,pairs,report.dates,report.bindings].every(Array.isArray));
 boundedInt(series.length,2,12);boundedInt(weights.length,1,32);boundedInt(k,1,100000);boundedInt(n,0,100000);
 weights.forEach(v=>boundedInt(v,1,100));valid(typeof m.sensitive==="boolean");
 valid(report.dates.length===series.length&&report.bindings.length===series.length);
 for(const h of [...report.bindings,report.contract_sha256,report.spec_sha256,report.manifest_sha256])valid(typeof h==="string"&&/^[0-9a-f]{64}$/.test(h));
 report.dates.forEach((d,i)=>valid(typeof d==="string"&&/^\d{4}-\d{2}-\d{2}$/.test(d)&&new Date(d).toISOString().slice(0,10)===d&&(!i||d>report.dates[i-1])));
 function risk(x,size,history=false,attr=false){
  strictKeys(x,["classes","min_k","mean","maximum","singletons","below_k",...(history?["excess","increment","newly_unique","hidden_below_k","composition_below_k"]:[]),...(attr?["attribute"]:[])]);
  boundedInt(x.classes,1,size);boundedInt(x.min_k,1,Math.floor(size/x.classes));boundedInt(x.singletons,0,x.classes);boundedInt(x.below_k,0,size);
  valid(x.mean===hRatio(x.classes,size)&&x.maximum===hRatio(1,x.min_k)&&(x.min_k===1)===(x.singletons>0)&&(x.min_k<k)===(x.below_k>0));
  valid(size>=x.singletons+2*(x.classes-x.singletons)&&(k===1||x.below_k>=x.singletons));
  if(attr&&x.attribute!==null){strictKeys(x.attribute,["min_l","modal_success"]);boundedInt(x.attribute.min_l,1,x.min_k);parseFraction(x.attribute.modal_success)}
 }
 const parse=v=>v===null?null:parseFraction(v);
 const eq=(v,a)=>valid(v===(a?fstring(a):null));
 const diff=(x,y)=>x&&y?fsub(x,y):null;
 let best=0,last=0,unique=0,base,prior=null,total=0;
 series.forEach((s,i)=>{
  strictKeys(s,["index","rows","full","fixed","history","utility"]);
  valid(s.index===i+1);boundedInt(s.rows,Math.max(n,1),100000);total+=s.rows;risk(s.full,s.rows);
  if(!n)valid(s.fixed===null&&s.history===null);
  else{
   risk(s.fixed,n,false,m.sensitive);const h=s.history;risk(h,n,true,m.sensitive);
   best=Math.max(best,s.fixed.classes);valid(h.classes>=Math.max(best,last)&&h.min_k<=s.fixed.min_k&&s.fixed.classes<=s.full.classes);
   valid(h.increment===hRatio(i?h.classes-last:0,n)&&h.excess===hRatio(h.classes-best,n)&&h.newly_unique===(i?h.singletons-unique:0)&&h.singletons>=unique);
   boundedInt(h.hidden_below_k,0,h.below_k);boundedInt(h.composition_below_k,0,h.hidden_below_k);
   valid(i||h.composition_below_k===0);
   if(i)valid(h.min_k<=series[i-1].history.min_k&&h.below_k>=series[i-1].history.below_k);
   last=h.classes;unique=h.singletons;
  }
  const u=s.utility;strictKeys(u,["query_loss","frozen_query_loss","loss","frozen","from_first","from_previous","data_effect","policy_effect"]);
  for(const v of [u.query_loss,u.frozen_query_loss])valid(Array.isArray(v)&&v.length===weights.length);
  const l=hWeighted(u.query_loss.map(parse),weights),f=hWeighted(u.frozen_query_loss.map(parse),weights);
  if(!i){base=l;valid(JSON.stringify(u.query_loss)===JSON.stringify(u.frozen_query_loss))}
  eq(u.loss,l);eq(u.frozen,f);eq(u.from_first,diff(l,base));eq(u.from_previous,diff(l,prior));eq(u.data_effect,diff(f,base));eq(u.policy_effect,diff(l,f));prior=l;
 });
 valid(total<=200000&&pairs.length===series.length*(series.length-1)/2);
 let pos=0;
 for(let i=0;i<series.length;i++)for(let j=i+1;j<series.length;j++){
  const p=pairs[pos++],a=series[i].rows,b=series[j].rows,x=p.shared;
  strictKeys(p,["left","right","shared","departed","entered","jaccard","same_encoding","qi","primary","interval"]);
  boundedInt(x,n,Math.min(a,b));
  valid(p.left===i+1&&p.right===j+1&&p.entered===b-x&&p.departed===a-x&&p.jaccard===hRatio(x,a+b-x)&&typeof p.same_encoding==="boolean");
  valid((m.interval_drift===null)===(p.interval===null));
  for(const t of [p.qi,p.primary,...(p.interval===null?[]:[p.interval])]){
   strictKeys(t,["candidates","correct","false_pairs","precision","recall","unique_pairs","unique_correct","unique_precision","unique_recall"]);
   boundedInt(t.candidates,0,a*b);boundedInt(t.correct,0,Math.min(t.candidates,x));boundedInt(t.unique_pairs,0,Math.min(a,b,t.candidates));
   boundedInt(t.unique_correct,0,Math.min(t.correct,t.unique_pairs));
   valid(t.false_pairs===t.candidates-t.correct&&t.precision===hRatio(t.correct,t.candidates)&&t.recall===hRatio(t.correct,x));
   valid(t.unique_precision===hRatio(t.unique_correct,t.unique_pairs)&&t.unique_recall===hRatio(t.unique_correct,x));
  }
  valid(p.primary.candidates===p.primary.unique_pairs&&p.primary.correct===p.primary.unique_correct);
 }
 return {...report,status:"history_inspected_only"};
}
