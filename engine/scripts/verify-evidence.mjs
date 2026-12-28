#!/usr/bin/env node
// Cross-language verifier: no npm packages, no Python or Rust imports.
import fs from 'node:fs';
import path from 'node:path';
import {createHash,createPublicKey,verify,timingSafeEqual} from 'node:crypto';
const V='0.5.0-preview.1',P='zeroleak-evidence-v1',CHUNK=1048576,MAX=8*1024**3,MAXTOTAL=64*1024**3;
const D=s=>Buffer.from('ZeroLeak/evidence/v1/'+s+'\0','ascii');
const hash=(...parts)=>{const h=createHash('sha256');for(const b of parts)h.update(b);return h.digest()};
const ensure=(x,msg)=>{if(!x)throw new Error(msg)};
const same=(a,b)=>a.length===b.length&&timingSafeEqual(a,b);
const hex=(s,n)=>{ensure(typeof s==='string'&&s.length===2*n&&/^[0-9a-f]+$/.test(s),'hex');return Buffer.from(s,'hex')};
const num=(x,min,max)=>ensure(Number.isSafeInteger(x)&&x>=min&&x<=max,'integer');
const uid=s=>ensure(typeof s==='string'&&/^[A-Za-z_][A-Za-z0-9_]{0,63}$/.test(s),'identifier');
function keys(x,list){ensure(x!==null&&typeof x==='object'&&!Array.isArray(x)&&JSON.stringify(Object.keys(x).sort())===JSON.stringify([...list].sort()),'fields')}
function canonical(x,depth=0){
 ensure(depth<=32,'depth');
 if(x===null||typeof x==='boolean')return JSON.stringify(x);
 if(typeof x==='number'){num(x,0,Number.MAX_SAFE_INTEGER);return String(x)}
 if(typeof x==='string'){ensure(/^[\x20-\x7e]*$/.test(x),'ascii');return JSON.stringify(x)}
 if(Array.isArray(x))return '['+x.map(v=>canonical(v,depth+1)).join(',')+']';
 ensure(typeof x==='object','type');
 return '{'+Object.keys(x).sort().map(k=>canonical(k,depth+1)+':'+canonical(x[k],depth+1)).join(',')+'}';
}
function fileSize(p,cap=MAX){const s=fs.lstatSync(p);ensure(s.isFile()&&s.size<=cap,'file');return s.size}
function read(p,cap){const len=fileSize(p,cap);const b=fs.readFileSync(p);ensure(b.length===len&&b.length<=cap,'file_changed');return b}
function wire(p,cap=4*CHUNK){const b=read(p,cap);const s=b.toString('utf8');const v=JSON.parse(s);ensure(s===canonical(v),'noncanonical_wire');return [v,b]}
function scope(x){ensure(['release_replayed','release_and_analysis_replayed'].includes(x),'scope')}
function publicCheck(p,key,expected,required){
 const [v]=wire(p,8192);keys(v,['body','signature']);const b=v.body;
 keys(b,['protocol','version','purpose','evidence_id','signer_id','private_commitment','scope']);
 ensure(b.protocol===P&&b.version===V&&b.purpose==='integrity_evidence_not_release_approval','protocol');
 scope(b.scope);hex(b.evidence_id,32);hex(b.signer_id,32);hex(b.private_commitment,32);
 const pk=read(key,32);ensure(pk.length===32,'public_key_length');
 ensure(same(hash(D('signer-id'),pk),hex(b.signer_id,32)),'untrusted_signer');
 if(expected)ensure(b.evidence_id===expected,'unexpected_evidence_id');
 if(required)ensure(b.scope===required,'unexpected_scope');
 const spki=Buffer.concat([Buffer.from('302a300506032b6570032100','hex'),pk]);
 const pub=createPublicKey({key:spki,format:'der',type:'spki'});
 ensure(verify(null,Buffer.concat([D('signature'),Buffer.from(canonical(b))]),pub,hex(v.signature,64)),'invalid_signature');
 return b;
}
function merkle(xs,node,empty){
 if(!xs.length)return hash(D(empty));
 if(xs.length===1)return xs[0];
 let k=1;while(2*k<xs.length)k*=2;
 return hash(D(node),merkle(xs.slice(0,k),node,empty),merkle(xs.slice(k),node,empty));
}
function setEqual(a,b){return JSON.stringify([...a].sort())===JSON.stringify([...b].sort())}
function openBundle(dir,key,expected,required){
 ensure(fs.lstatSync(dir).isDirectory(),'bundle_directory');
 const b=publicCheck(path.join(dir,'public-envelope.json'),key,expected,required);
 const [m,raw]=wire(path.join(dir,'private-manifest.json'));
 keys(m,['protocol','version','evidence_id','opening_nonce','scope','planner_version','analysis_version','input_format','output_format','chunk_bytes','artifacts','artifact_root']);
 ensure(m.protocol===P&&m.version===V&&m.evidence_id===b.evidence_id&&m.scope===b.scope&&m.planner_version==='0.3.0-preview.1','binding');
 hex(m.opening_nonce,32);hex(m.artifact_root,32);ensure(m.chunk_bytes===CHUNK&&['arrow','parquet'].includes(m.input_format)&&['arrow','parquet'].includes(m.output_format),'format');
 const analysis=b.scope==='release_and_analysis_replayed';ensure(m.analysis_version===(analysis?'0.4.0-preview.1':null),'analysis_version');
 ensure(same(hash(D('private-commitment'),raw),hex(b.private_commitment,32)),'commitment_mismatch');
 ensure(Array.isArray(m.artifacts),'artifacts');num(m.artifacts.length,8,270);
 const identifiers=[],non=[],src=[],out=[];let total=0;
 for(const d of m.artifacts){
  keys(d,['id','role','table','bytes','sha256','chunk_count','merkle_root']);
  ensure(['source','output','contract','policy','planner','spec','release_report','release_manifest','analysis_report','runtime_manifest'].includes(d.role),'role');
  if(['source','output'].includes(d.role)){uid(d.table);ensure(d.id===d.role+':'+d.table,'artifact_id');(d.role==='source'?src:out).push(d.table)}
  else {ensure(d.table===null&&d.id===d.role,'artifact_id');non.push(d.role)}
  num(d.bytes,0,MAX);num(d.chunk_count,0,MAX/CHUNK);ensure(d.chunk_count===Math.ceil(d.bytes/CHUNK),'chunk_count');
  hex(d.sha256,32);hex(d.merkle_root,32);total+=d.bytes;identifiers.push(d.id);
 }
 ensure(total<=MAXTOTAL,'total_file_limit');
 ensure(identifiers.every((v,i)=>i===0||identifiers[i-1]<v),'artifact_order');
 const roles=['contract','policy','planner','release_report','release_manifest','runtime_manifest',...(analysis?['spec','analysis_report']:[])];
 ensure(setEqual(non,roles)&&src.length>0&&setEqual(src,out),'artifact_roles');
 ensure(same(merkle(m.artifacts.map(d=>hash(D('artifact'),Buffer.from(canonical(d)))),'bundle-node','bundle-empty'),hex(m.artifact_root,32)),'artifact_root_mismatch');
 const names=['public-envelope.json','private-manifest.json','release-report.json','runtime-manifest.json',...(analysis?['analysis-report.json']:[])];
 ensure(setEqual(fs.readdirSync(dir),names),'unexpected_bundle_files');
 return [b,m];
}
function u64(n){const b=Buffer.alloc(8);b.writeBigUInt64BE(BigInt(n));return b}
function leaf(b,i){return hash(D('chunk'),u64(i),u64(b.length),b)}
function checkFile(p,d){
 ensure(fileSize(p)===d.bytes,'artifact_size_mismatch');
 const fd=fs.openSync(p,'r'),leaves=[],raw=createHash('sha256');let size=0;
 try{
  const buffer=Buffer.alloc(CHUNK);
  while(true){let n=0;while(n<CHUNK){const r=fs.readSync(fd,buffer,n,CHUNK-n,null);if(!r)break;n+=r}if(!n)break;
   const b=buffer.subarray(0,n);size+=n;ensure(size<=MAX,'file_limit');raw.update(b);leaves.push(leaf(b,leaves.length));
  }
 }finally{fs.closeSync(fd)}
 ensure(size===d.bytes&&leaves.length===d.chunk_count&&same(raw.digest(),hex(d.sha256,32)),'artifact_digest_mismatch');
 ensure(same(merkle(leaves,'file-node','file-empty'),hex(d.merkle_root,32)),'artifact_merkle_mismatch');
}
function privateCheck(dir,key,args){
 const [b,m]=openBundle(dir,key,args['expected-id'],args['required-scope']);
 const source=args.source,dest=args.destination;ensure(source&&dest&&fs.realpathSync(source)!==fs.realpathSync(dest),'input_output_overlap');
 ensure(Boolean(args.spec)===(m.analysis_version!==null),'spec_required_or_unexpected');
 const bases={contract:args.contract,policy:args.policy,planner:args.planner,spec:args.spec,release_report:path.join(dir,'release-report.json'),analysis_report:path.join(dir,'analysis-report.json'),runtime_manifest:path.join(dir,'runtime-manifest.json'),release_manifest:path.join(dest,'private-manifest.json')};
 const expected=['private-manifest.json'];
 for(const d of m.artifacts){
  let p=bases[d.role];
  if(d.role==='source')p=path.join(source,d.table+'.'+m.input_format);
  if(d.role==='output'){const file=d.table+'.'+m.output_format;expected.push(file);p=path.join(dest,file)}
  ensure(typeof p==='string','missing_artifact_path');checkFile(p,d);
 }
 ensure(setEqual(fs.readdirSync(dest),expected),'unexpected_output_files');
 const raw=read(args.contract,4*CHUNK),contract=JSON.parse(raw.toString('utf8'));
 ensure(setEqual(Object.keys(contract.tables),m.artifacts.filter(d=>d.role==='source').map(d=>d.table)),'contract_table_coverage');
 ensure(same(hash(raw),hex(m.artifacts.find(d=>d.role==='contract').sha256,32)),'contract_changed');
 return b;
}
function checkChunk(dir,key,args){
 const [b,m]=openBundle(dir,key,args['expected-id'],args['required-scope']);
 const [p]=wire(args.proof,8192);keys(p,['protocol','evidence_id','artifact_id','index','siblings']);ensure(p.protocol===P&&p.evidence_id===b.evidence_id,'proof_binding');
 const d=m.artifacts.find(x=>x.id===p.artifact_id);ensure(d,'artifact_not_found');num(p.index,0,d.chunk_count-1);
 ensure(Array.isArray(p.siblings)&&p.siblings.length<=14,'proof_length');const s=p.siblings.map(x=>hex(x,32));let pos=0;
 const block=read(args.chunk,CHUNK);ensure(block.length===Math.min(CHUNK,d.bytes-p.index*CHUNK),'chunk_size');const l=leaf(block,p.index);
 function walk(i,n){
  if(n===1)return l;let k=1;while(k*2<n)k*=2;
  if(i<k){const a=walk(i,k);ensure(pos<s.length,'short_proof');return hash(D('file-node'),a,s[pos++])}
  const r=walk(i-k,n-k);ensure(pos<s.length,'short_proof');return hash(D('file-node'),s[pos++],r);
 }
 const got=walk(p.index,d.chunk_count);ensure(pos===s.length&&same(got,hex(d.merkle_root,32)),'chunk_merkle_mismatch');return b;
}
function main(){
 const [cmd,...rest]=process.argv.slice(2);ensure(['public','opening','private','chunk'].includes(cmd)&&rest.length%2===0,'usage');
 const args=Object.create(null),allowed=['trusted-key','expected-id','required-scope',...(cmd==='public'?['envelope']:['bundle']),...(cmd==='private'?['contract','policy','planner','source','destination','spec']:[]),...(cmd==='chunk'?['proof','chunk']:[])];
 for(let i=0;i<rest.length;i+=2){const k=rest[i].slice(2);ensure(rest[i].startsWith('--')&&allowed.includes(k)&&!(k in args),'argument');args[k]=rest[i+1]}
 ensure(args['trusted-key'],'trusted_key_required');
 const k=args['trusted-key'];let b,status;
 if(cmd==='public'){b=publicCheck(args.envelope,k,args['expected-id'],args['required-scope']);status='trusted_signature_verified_commitment_unopened'}
 else if(cmd==='opening'){[b]=openBundle(args.bundle,k,args['expected-id'],args['required-scope']);status='private_commitment_opened_not_file_verification'}
 else if(cmd==='private'){b=privateCheck(args.bundle,k,args);status='private_artifact_integrity_verified_not_semantic_replay'}
 else {b=checkChunk(args.bundle,k,args);status='private_chunk_membership_verified_not_release_approval'}
 console.log(JSON.stringify({status,evidence_id:b.evidence_id,scope:b.scope}));
}
try{main()}catch(e){process.stderr.write(JSON.stringify({error:'independent_verification_failed'})+'\n');process.exitCode=2}
