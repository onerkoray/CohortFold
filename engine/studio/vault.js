/* Vault v1. Loaded only inside a dedicated worker. */
const VMAX=8388608, VMAGIC=ENCODER.encode("ZLVAULT1");
const vHex=b=>Array.from(b,x=>x.toString(16).padStart(2,"0")).join("");
const vRandom=n=>crypto.getRandomValues(new Uint8Array(n));
function vInt(n){
 integer(n,0,4294967295);
 const b=new Uint8Array(4);new DataView(b.buffer).setUint32(0,n);return b;
}
function vText(s,max){
 ensure(typeof s==="string"&&s.length>0&&s.length<=max,"vault_text");
 const b=ENCODER.encode(s);
 ensure(b.length<=max&&DECODER.decode(b)===s,"vault_utf8");return b;
}
function vB64(b){
 let out="";
 for(let i=0;i<b.length;i+=16384)out+=String.fromCharCode(...b.subarray(i,i+16384));
 return btoa(out);
}
function vPassword(s){
 const raw=vText(s,1024);
 ensure([...s].length>=16&&s.trim()&&!/[\x00-\x1f\x7f]/.test(s),"passphrase_policy");return raw;
}
async function vDerive(s,salt){
 const raw=vPassword(s);
 try{
  const base=await crypto.subtle.importKey("raw",raw,"PBKDF2",false,["deriveKey"]);
  return await crypto.subtle.deriveKey({name:"PBKDF2",salt,hash:"SHA-256",iterations:600000},base,
     {name:"AES-GCM",length:256},false,["encrypt","decrypt"]);
 }finally{raw.fill(0)}
}
const vAead=(iv,role,...chunks)=>({name:"AES-GCM",iv,tagLength:128,
 additionalData:concat(ENCODER.encode("ZeroLeak/vault/v1/"+role+"\0"),...chunks)});
async function vDataKey(raw){
 try{return await crypto.subtle.importKey("raw",raw,"AES-GCM",false,["encrypt","decrypt"])}
 finally{raw.fill(0)}
}
async function vSeal(doc,s,identity,rev){
 const payload=ENCODER.encode(JSON.stringify(doc));
 ensure(payload.length<=VMAX-132,"vault_size_limit");
 const salt=vRandom(16),wn=vRandom(12),dn=vRandom(12);
 const h=concat(VMAGIC,identity,vInt(rev),salt,wn,dn),k=await vDerive(s,salt);
 const raw=vRandom(32);
 try{
  const wrap=new Uint8Array(await crypto.subtle.encrypt(vAead(wn,"wrap",h),k,raw));
  const data=await crypto.subtle.encrypt(vAead(dn,"data",h,wrap),await vDataKey(raw),payload);
  return concat(h,wrap,new Uint8Array(data));
 }finally{raw.fill(0);payload.fill(0)}
}
async function vOpen(b,s){
 ensure(b.length>132&&b.length<=VMAX&&equal(b.subarray(0,8),VMAGIC),"vault_format");
 const h=b.slice(0,68),wrap=b.slice(68,116),rev=new DataView(h.buffer).getUint32(24);
 ensure(rev>0,"vault_revision");
 const k=await vDerive(s,h.slice(28,44));
 const raw=await crypto.subtle.decrypt(vAead(h.slice(44,56),"wrap",h),k,wrap);
 const payload=new Uint8Array(await crypto.subtle.decrypt(vAead(h.slice(56),"data",h,wrap),await vDataKey(new Uint8Array(raw)),b.slice(116)));
 try{return {doc:strictJSON(DECODER.decode(payload)),identity:h.slice(8,24),rev}}
 finally{payload.fill(0)}
}
async function vPlan(doc,wasm){
 ensure(Array.isArray(doc)&&doc.length===4,"vault_shape");
 const [sc,sp,rows,attachment]=doc;
 const plan=await runRust("plan",[vText(sc,1048576).buffer,vText(sp,1048576).buffer],wasm);
 ensure(plan.status==="planned_not_executed","vault_plan");
 const c=JSON.parse(sc),p=JSON.parse(sp);
 const allowed=new Set(Object.values(p.rules).filter(r=>r.kind==="pseudonymize").map(r=>r.namespace));
 ensure(Array.isArray(rows)&&rows.length<=20000,"vault_entries");
 const values=new Set(),tokens=new Set();
 for(const row of rows){
  ensure(Array.isArray(row)&&row.length===3,"vault_entry");
  const [ns,t,v]=row;vText(v,4096);
  const id=JSON.stringify([ns,v]);
  ensure(allowed.has(ns)&&typeof t==="string"&&/^zl1_[a-f0-9]{64}$/.test(t)&&!tokens.has(t)&&!values.has(id),"vault_duplicate_or_scope");
  values.add(id);tokens.add(t);
 }
 let file=null;
 if(attachment!==null){
  ensure(typeof attachment==="string"&&attachment.length<=5592408,"vault_attachment");
  file=Uint8Array.from(atob(attachment),x=>x.charCodeAt(0));
  ensure(file.length<=4194304&&vB64(file)===attachment,"vault_attachment");
 }
 return {c,p,plan,allowed,file};
}
async function vToken(key,c,p,n,v){
 const parts=["ZeroLeak/token/v1",c.dataset_id,p.release_id,n,v].map(s=>ENCODER.encode(s));
 const m=concat(...parts.flatMap(b=>[vInt(b.length),b]));
 try{return "zl1_"+vHex(new Uint8Array(await crypto.subtle.sign("HMAC",key,m)))}
 finally{m.fill(0)}
}
async function vaultJob(job,wasm){
 exactKeys(job,["v","id","op","inputs","params"]);
 ensure(job.v===1&&job.op==="vault"&&/^[a-f0-9]{32}$/.test(job.id)&&Array.isArray(job.inputs)&&job.inputs.length===5,"vault_job");
 const q=job.params;
 exactKeys(q,["mode","pass","next","consent","namespace","value","token","pin","attach"]);
 const [b,sc,sp,key,att]=job.inputs.map((x,i)=>bytes(x,[VMAX,1048576,1048576,32,4194304][i]));
 const op=q.mode;
 ensure(["create","verify","restore","extract","rotate","add","reveal","retire"].includes(op),"vault_operation");
 if(["extract","add","reveal","retire","restore"].includes(op))ensure(q.consent===true,"explicit_consent");
 if(q.pin!=="")ensure(op!=="create"&&q.pin===vHex(await hash(b)),"snapshot_mismatch");
 const {doc,identity,rev}=op==="create"?{doc:[DECODER.decode(sc),DECODER.decode(sp),[],q.attach?vB64(att):null],identity:vRandom(16),rev:0}:await vOpen(b,q.pass);
 const {c,p,plan,allowed,file}=await vPlan(doc,wasm);
 const r={status:"vault_ok",revision:rev,id:vHex(identity),hasFile:file!==null};
 if(op==="add"){
  ensure(key.length===32&&allowed.has(q.namespace),"mapping_scope");vText(q.value,4096);
  const k=await crypto.subtle.importKey("raw",key,{name:"HMAC",hash:"SHA-256"},false,["sign"]);key.fill(0);
  for(const [n,t,v] of doc[2])ensure(t===await vToken(k,c,p,n,v),"token_key_mismatch");
  r.token=await vToken(k,c,p,q.namespace,q.value);
  ensure(!doc[2].some(row=>row[1]===r.token)&&doc[2].length<20000,"duplicate_or_full");
  doc[2].push([q.namespace,r.token,q.value]);
 }else if(op==="reveal"){
  const row=doc[2].find(([n,t])=>n===q.namespace&&t===q.token);
  ensure(row,"mapping_not_found");r.value=row[2];
 }else if(op==="restore"){
  Object.assign(r,{c,p,plan});
 }else if(op==="extract"){
  ensure(file!==null,"no_attachment");r.file=file.buffer;
 }else if(op==="retire"){doc[2]=[]}
 if(op==="rotate")ensure(q.pass!==q.next,"passphrase_reused");
 if(["create","rotate","retire","add"].includes(op)){
  const phrase=op==="rotate"?q.next:q.pass;
  const sealed=await vSeal(doc,phrase,identity,rev+1);
  const check=await vOpen(sealed,phrase);
  ensure(check.rev===rev+1&&equal(check.identity,identity)&&JSON.stringify(check.doc)===JSON.stringify(doc),"write_check");
  r.blob=sealed.buffer;r.revision++;
 }
 r.pin=vHex(await hash(r.blob?new Uint8Array(r.blob):b));r.count=doc[2].length;
 return r;
}
