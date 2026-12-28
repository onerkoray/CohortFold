// Independent Node worker_threads adaptation of the exact browser worker script.
// This tests message and cryptographic semantics, not browser CSP or DOM isolation.
import assert from 'node:assert/strict';
import {Worker} from 'node:worker_threads';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import {spawnSync} from 'node:child_process';
import {createPrivateKey, sign, createHash} from 'node:crypto';
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'zl-worker-'));
const proc=spawnSync('python',['tests/portable/make_evidence.py',tmp],{encoding:'utf8',env:{...process.env,PYTHONPATH:'.'}});
assert.equal(proc.status,0,proc.stderr);
const source=[
  'const {parentPort}=require("node:worker_threads");globalThis.self=globalThis;self.postMessage=v=>parentPort.postMessage(v);self.close=()=>parentPort.close();',
  'const WASM_BASE64='+JSON.stringify(fs.readFileSync('target/wasm32-unknown-unknown/release/zeroleak_wasm.wasm').toString('base64'))+';',
  fs.readFileSync('portable/engine.js','utf8'),fs.readFileSync('portable/worker.js','utf8'),
  'parentPort.on("message",data=>self.onmessage({data}));'
].join('\n');
const ab=x=>Uint8Array.from(x).buffer;
const load=n=>fs.readFileSync(path.join(tmp,n));
const pub=load('envelope.json'),key=load('test.pub'),manifest=load('manifest.json'),proof=load('proof.json'),chunk=load('chunk');
const b=JSON.parse(pub).body;
let checks=0;
async function worker(op,input,expect='',scope='',mutator=j=>j){
  const inputs=input.map(ab);
  const w=new Worker(source,{eval:true});
  try{
    const result=new Promise((resolve,reject)=>{
      w.once('message',resolve);w.once('error',reject);
      w.once('exit',code=>{if(code)reject(Error('worker exit '+code))});
    });
    const job=mutator({v:1,id:'a'.repeat(32),op,inputs,expected:expect,scope});
    w.postMessage(job,inputs);
    assert.ok(inputs.every(x=>x.byteLength===0),'sender buffers must detach');
    const answer=await result;
    assert.equal(answer.v,1);assert.equal(answer.id,'a'.repeat(32));checks++;
    return answer;
  }finally{await w.terminate()}
}
const canon=v=>v===null||typeof v!=='object'?JSON.stringify(v):Array.isArray(v)?'['+v.map(canon).join(',')+']':
  '{'+Object.keys(v).sort().map(k=>JSON.stringify(k)+':'+canon(v[k])).join(',')+'}';
const mutate=(buf,f)=>{const v=JSON.parse(buf);f(v);return Buffer.from(canon(v))};
const secret=createPrivateKey({format:'der',type:'pkcs8',key:Buffer.concat([Buffer.from('302e020100300506032b657004220420','hex'),Buffer.from(Array.from({length:32},(_,i)=>i))])});
function resigned(m){
  const body={...b,private_commitment:createHash('sha256').update(Buffer.from('ZeroLeak/evidence/v1/private-commitment\0')).update(m).digest('hex')};
  return Buffer.from(canon({body,signature:sign(null,Buffer.concat([Buffer.from('ZeroLeak/evidence/v1/signature\0'),Buffer.from(canon(body))]),secret).toString('hex')}));
}
try{
  const golden=await worker('public',[fs.readFileSync('examples/evidence-wire-vector/public-envelope.json'),fs.readFileSync('examples/evidence-wire-vector/test-public.pub')]);
  assert.ok(golden.ok);
  for(const [op,files,status] of [
    ['public',[pub,key],'trusted_signature_verified_commitment_unopened'],
    ['opening',[pub,key,manifest],'private_commitment_opened_not_file_verification'],
    ['chunk',[pub,key,manifest,proof,chunk],'private_chunk_membership_verified_not_release_approval']
  ]){
    const r=await worker(op,files,b.evidence_id,b.scope);assert.ok(r.ok);assert.equal(r.result.status,status);
  }
  const failures=[
    ['public',[pub,Buffer.alloc(32)],'untrusted_signer'],
    ['public',[pub,Buffer.alloc(31)],'public_key_length'],
    ['public',[Buffer.concat([pub,Buffer.from('\n')]),key],'noncanonical_wire'],
    ['public',[Buffer.from(pub.toString().replace('"body":','"body":null,"body":')),key],'noncanonical_wire'],
    ['public',[Buffer.concat([Buffer.from([0xef,0xbb,0xbf]),pub]),key],'invalid_wire'],
    ['public',[mutate(pub,x=>x.signature='0'.repeat(128)),key],'invalid_signature'],
    ['public',[mutate(pub,x=>x.body.scope='release_and_analysis_replayed'),key],'invalid_signature'],
    ['public',[pub,key],'unexpected_evidence_id','0'.repeat(64)],
    ['public',[pub,key],'unexpected_scope','','release_and_analysis_replayed'],
    ['opening',[pub,key,mutate(manifest,x=>x.opening_nonce='0'.repeat(64))],'commitment_mismatch'],
    ['chunk',[pub,key,manifest,proof,Buffer.concat([chunk,Buffer.from('x')])],'chunk_size'],
    ['chunk',[pub,key,manifest,proof,Buffer.from(chunk.map(x=>x^1))],'chunk_merkle_mismatch'],
    ['chunk',[pub,key,manifest,mutate(proof,x=>x.siblings=[]),chunk],'short_proof'],
    ['chunk',[pub,key,manifest,mutate(proof,x=>x.siblings.push('0'.repeat(64))),chunk],'chunk_merkle_mismatch'],
    ['chunk',[pub,key,manifest,mutate(proof,x=>x.index=3),chunk],'invalid_integer']
  ];
  // Even a valid signature over malformed inventory must not pass opening.
  for(const [f,code] of [
    [x=>x.artifact_root='0'.repeat(64),'artifact_root_mismatch'],
    [x=>x.artifacts.reverse(),'artifact_order_or_size'],
    [x=>x.artifacts[0].chunk_count=99,'chunk_count'],
    [x=>x.artifacts[0].id='bad','invalid_artifact_id'],
    [x=>x.artifacts[0].role='unknown','invalid_role']
  ]){
    const m=mutate(manifest,f);failures.push(['opening',[resigned(m),key,m],code]);
  }
  for(const [op,files,code,expected,scope] of failures){
    const r=await worker(op,files,expected,scope);assert.equal(r.ok,false,code);assert.equal(r.code,code);
  }
  const bad=await worker('text',[Buffer.from('data')],'','',j=>({...j,v:2}));assert.equal(bad.ok,false);
  const raw=await worker('text',[Buffer.from('example@example.invalid <script>literal</script>')]);
  assert.ok(raw.ok);assert.ok(!JSON.stringify(raw).includes('example@example.invalid'));
  const prior=await worker('text',[Buffer.from('synthetic data')]);assert.ok(prior.ok);
  const fresh=await worker('text',[Buffer.from('synthetic data')]);assert.deepEqual(prior.result,fresh.result);
  // Cancellation: no application result after termination; new job is independent.
  const w=new Worker(source,{eval:true});let posted=false;
  w.on('message',()=>posted=true);w.postMessage({v:1,id:'b'.repeat(32),op:'text',inputs:[ab(Buffer.alloc(4*1024*1024,65))],expected:'',scope:''});
  await w.terminate();assert.equal(posted,false);checks++;
  const report={worker_checks:checks,crypto_negative_cases:failures.length,environment:'Node worker_threads; no browser CSP claim'};
  console.log(JSON.stringify(report,null,2));
  if(process.env.ZEROLEAK_WORKER_REPORT)fs.writeFileSync(process.env.ZEROLEAK_WORKER_REPORT,JSON.stringify(report,null,2)+'\n');
}finally{fs.rmSync(tmp,{recursive:true,force:true})}
