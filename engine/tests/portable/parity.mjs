// Direct semantic equivalence against the native CLI; actual Rust WASM, no mock.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import vm from 'node:vm';
import {spawnSync} from 'node:child_process';
import {performance} from 'node:perf_hooks';
const root=process.cwd();
const wasm=new Uint8Array(fs.readFileSync('target/wasm32-unknown-unknown/release/zeroleak_wasm.wasm'));
const native=path.resolve(process.env.ZEROLEAK_PLANNER||'target/release/zeroleak');
vm.runInThisContext(fs.readFileSync('portable/engine.js','utf8')+'\nglobalThis.portableTest={runRust,executeJob,validateJob};');
const {runRust,executeJob,validateJob}=globalThis.portableTest;
const mod=await WebAssembly.compile(wasm), imports=WebAssembly.Module.imports(mod), exports=WebAssembly.Module.exports(mod);
assert.deepEqual(imports,[]);
assert.deepEqual(exports.map(x=>x.name).sort(),['memory','zl_abi','zl_reserve','zl_result_ptr','zl_run','__data_end','__heap_base'].sort());
const testInstance=await WebAssembly.instantiate(mod,{});
assert.throws(()=>testInstance.exports.memory.grow(2048),RangeError);
const memoryProbe=await WebAssembly.instantiate(mod,{});
const initialPages=memoryProbe.exports.memory.buffer.byteLength/65536;
assert.equal(memoryProbe.exports.memory.grow(2048-initialPages),initialPages);
assert.throws(()=>memoryProbe.exports.memory.grow(1),RangeError);
assert.equal(testInstance.exports.zl_abi(),1);
assert.equal(testInstance.exports.zl_reserve(9,1),0);
assert.equal(testInstance.exports.zl_reserve(0,8*1024*1024+1),0);
assert.ok(testInstance.exports.zl_reserve(0,0)>0);
assert.equal(testInstance.exports.zl_reserve(0,1),0);
assert.ok(testInstance.exports.zl_run(7)>0);
assert.equal(testInstance.exports.zl_run(7),0);
assert.equal(testInstance.exports.zl_reserve(1,1),0);
const temp=fs.mkdtempSync(path.join(os.tmpdir(),'zl-parity-'));
const contract=fs.readFileSync('examples/contract.json'),policy=fs.readFileSync('examples/policy.json');
const ab=x=>Uint8Array.from(typeof x==='string'?Buffer.from(x):x).buffer;
function cli(op,inputs) {
  const files=inputs.map((x,i)=>{const p=path.join(temp,String(i));fs.writeFileSync(p,Buffer.from(x));return p});
  const args=['validate','plan'].includes(op)?[op,...files]:['scan',op,...files,'--max-bytes','8388608','--max-rows','250000'];
  const proc=spawnSync(native,args,{encoding:'utf8',timeout:30000,maxBuffer:16*1024*1024});
  if(proc.error) throw proc.error;
  assert.ok([0,1,2].includes(proc.status),`native unexpected exit ${proc.status}`);
  return JSON.parse(proc.status===0?proc.stdout:proc.stderr);
}
const cases=[];
function add(op,...data){cases.push([op,data.map(ab)])}
add('validate',contract);add('plan',contract,policy);
for(const s of ['','{}','{"tables":{},"tables":{}}','{"x":1e999}','[1,2]','{"__proto__":null}','['.repeat(140)+']'.repeat(140),'{"dataset_id":"é"}']) add('validate',s);
add('validate',Buffer.from([0xff,0xfe]));add('plan',contract,'{}');add('plan',contract,'{"x":1,"x":2}');
const c=JSON.parse(contract);c.dataset_id='different';add('plan',JSON.stringify(c),policy);
const p0=JSON.parse(policy);
for(const width of [1,2,3,10,100,0,-1,1.5]){
  const p=structuredClone(p0);p.rules['customers.age'].width=width;add('plan',contract,JSON.stringify(p));
}
for(const kind of ['keep','drop','redact','pseudonymize']){
  const p=structuredClone(p0);p.rules['orders.customer_id']={kind,...(kind==='pseudonymize'?{namespace:'incorrect'}:{})};add('plan',contract,JSON.stringify(p));
}
const reordered=JSON.stringify(JSON.parse(contract),null,4);add('validate',reordered);add('plan',reordered,policy);
for(const [format,sep] of [['csv',','],['tsv','\t'],['semicolon',';']]){
  for(const s of ['',`a${sep}a\n1${sep}2\n`,`a${sep}b\n1\n`,`a${sep}b\r\n"x\ny"${sep}z\r\n`,`a${sep}b\n"unterminated`,`a${sep}b\n=1+2${sep}<script>alert(1)</script>\n`,`a${sep}b\n${'x'.repeat(20000)}${sep}test\n`,`a${sep}\n1${sep}2\n`])add(format,s);
  add(format,Buffer.from([0xff,0x0a]));
}
for(const s of ['','{"email":"synthetic@example.invalid"}\n','{"x":"<img src=x onerror=alert(1)>"}\n','{"x":1,"x":2}\n','{"x":{"a":1}}\n','[1]\n','not json\n','{"x":1e999}\n','{"x":null}\n'])add('jsonl',s);
add('jsonl',Buffer.from([0xff]));
for(const s of ['','synthetic@example.invalid\n','＝１＋２\n','多言語 αβγ 한국어 العربية\n','<script>alert(1)</script>\n','x'.repeat(20000)+'\n'])add('text',s);
add('text',Buffer.from([0xff]));
add('text','x\n'.repeat(250001));
add('text','x'.repeat(1024*1024+1)+'\n');
add('csv',Array.from({length:4097},(_,i)=>'column'+i).join(',')+'\n');
// Fixed, reproducible LCG; no random real identifiers or real data.
let seed=20261226;
function next(){seed=(Math.imul(1664525,seed)+1013904223)>>>0;return seed}
const values=['synthetic@example.invalid','not-an-id','東京','=2+3','+00 000 000 000','123456789','é','Zürich','العربية','null','00000000','<b>literal</b>'];
for(let i=0;i<40;i++){
  const rows=Array.from({length:1+next()%40},()=>[values[next()%values.length],String(next()%100000)]);
  const fmt=['csv','tsv','semicolon','jsonl','text'][i%5],sep={csv:',',tsv:'\t',semicolon:';'}[fmt];
  add(fmt,sep?'candidate'+sep+'number\n'+rows.map(r=>r.join(sep)).join('\n')+'\n':
    fmt==='jsonl'?rows.map(r=>JSON.stringify({candidate:r[0],number:r[1]})).join('\n')+'\n':rows.map(r=>r.join(' ')).join('\n'));
}
let accepted=0,rejected=0;
try{
  for(const [i,[op,inputs]] of cases.entries()){
    const expected=cli(op,inputs), got=await runRust(op,inputs,wasm);
    assert.deepEqual(got,expected,`case ${i} ${op}`);
    if(['error','rejected'].includes(got.status)) rejected++;else accepted++;
  }
  // Transport gate (outside semantic equivalence domain).
  const j={v:1,id:'a'.repeat(32),op:'text',inputs:[ab('x')],expected:'',scope:''};
  for(const invalid of [{...j,v:2},{...j,id:'x'},{...j,op:'constructor'},{...j,extra:true},{...j,expected:'x'},
    {...j,inputs:[]},{...j,inputs:[new ArrayBuffer(8388609)]},{...j,inputs:['string']}])assert.throws(()=>validateJob(invalid));
  const results=[];
  for(const n of [1000,10000,100000]){
    const input=ab('name,email,amount\n'+Array.from({length:n},(_,i)=>`synthetic-${i},person${i}@example.invalid,${i%1000}\n`).join(''));
    const nt=[],wt=[];
    for(let i=0;i<5;i++){
      let a,b,now;
      if(i%2===0){
        now=performance.now();a=cli('csv',[input]);nt.push(performance.now()-now);
        now=performance.now();b=await runRust('csv',[input],wasm);wt.push(performance.now()-now);
      }else{
        now=performance.now();b=await runRust('csv',[input],wasm);wt.push(performance.now()-now);
        now=performance.now();a=cli('csv',[input]);nt.push(performance.now()-now);
      }
      assert.deepEqual(a,b);
    }
    const median=x=>+[...x].sort((a,b)=>a-b)[2].toFixed(2);
    results.push({rows:n,bytes:input.byteLength,native_ms:median(nt),wasm_ms:median(wt),
      native_trials_ms:nt.map(x=>+x.toFixed(2)),wasm_trials_ms:wt.map(x=>+x.toFixed(2))});
  }
  const summary={semantic_cases:cases.length,accepted,rejected,abi_checks:11,module_checks:2,protocol_rejections:8,
    benchmark_trials:15,wasm_bytes:wasm.length,imports:imports.length,benchmarks:results};
  console.log(JSON.stringify(summary,null,2));
  if(process.env.ZEROLEAK_PARITY_REPORT)fs.writeFileSync(process.env.ZEROLEAK_PARITY_REPORT,JSON.stringify(summary,null,2)+'\n');
}finally{fs.rmSync(temp,{recursive:true,force:true})}
