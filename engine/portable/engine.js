/* Portable v1 engine. Concatenated into the dedicated worker; no I/O APIs. */
"use strict";
const CAP = 8 * 1024 * 1024;
const CHUNK = 1024 * 1024;
const PROTOCOL = "zeroleak-evidence-v1";
const EVIDENCE_VERSION = "0.5.0-preview.1";
const ENCODER = new TextEncoder();
const DECODER = new TextDecoder("utf-8", {fatal: true, ignoreBOM: true});
const MODES = Object.freeze({validate:1, plan:2, csv:3, tsv:4, semicolon:5, jsonl:6, text:7});
class Rejected extends Error {
  constructor(code) { super(code); this.code = code; }
}
function ensure(ok, code) { if (!ok) throw new Rejected(code); }
function exactKeys(obj, keys) {
  ensure(obj !== null && typeof obj === "object" && !Array.isArray(obj) &&
    Object.keys(obj).sort().join(",") === [...keys].sort().join(",") &&
    Object.keys(obj).length === keys.length &&
    keys.every(k => Object.hasOwn(obj,k)), "unexpected_fields");
}
function integer(v, min, max) {
  ensure(Number.isSafeInteger(v) && v >= min && v <= max, "invalid_integer");
}
function bytes(buffer, cap) {
  ensure(buffer instanceof ArrayBuffer && buffer.byteLength <= cap, "input_byte_limit");
  return new Uint8Array(buffer);
}
function canonical(x, depth=0) {
  ensure(depth <= 32, "wire_depth");
  if (x === null || typeof x === "boolean") return JSON.stringify(x);
  if (typeof x === "number") { integer(x, 0, Number.MAX_SAFE_INTEGER); return String(x); }
  if (typeof x === "string") {
    ensure(/^[\x20-\x7e]*$/.test(x), "wire_ascii");
    return JSON.stringify(x);
  }
  if (Array.isArray(x)) return "[" + x.map(v=>canonical(v,depth+1)).join(",") + "]";
  ensure(typeof x === "object", "wire_type");
  return "{" + Object.keys(x).sort().map(k=>canonical(k,depth+1)+":"+canonical(x[k],depth+1)).join(",") + "}";
}
function wire(buffer, cap) {
  const b = bytes(buffer,cap);
  let s,v;
  try { s = DECODER.decode(b); v = JSON.parse(s); }
  catch { throw new Rejected("invalid_wire"); }
  ensure(s === canonical(v), "noncanonical_wire");
  return [v,b];
}
function hex(s,n) {
  ensure(typeof s === "string" && s.length === 2*n && /^[0-9a-f]+$/.test(s), "invalid_hex");
  return Uint8Array.from(s.match(/../g), h=>parseInt(h,16));
}
function equal(a,b) {
  if (a.length !== b.length) return false;
  let d=0;
  for (let i=0;i<a.length;i++) d |= a[i]^b[i];
  return d===0;
}
function concat(...parts) {
  const result = new Uint8Array(parts.reduce((n,x)=>n+x.length,0));
  let p=0;
  for (const x of parts) { result.set(x,p); p+=x.length; }
  return result;
}
function domain(s) { return ENCODER.encode("ZeroLeak/evidence/v1/"+s+"\0"); }
async function hash(...parts) {
  return new Uint8Array(await crypto.subtle.digest("SHA-256",concat(...parts)));
}
function scope(v) {
  ensure(v==="release_replayed" || v==="release_and_analysis_replayed","invalid_scope");
}
function sameSet(a,b) {
  const sorted=[...b].sort();
  return a.length===b.length && [...a].sort().every((x,i)=>x===sorted[i]);
}
function uid(v) {
  ensure(typeof v==="string" && /^[A-Za-z_][A-Za-z0-9_]{0,63}$/.test(v),"invalid_identifier");
}
async function publicCheck(envelope, key, expected, required) {
  ensure(typeof expected==="string" && typeof required==="string","invalid_expectations");
  if (expected) hex(expected,32);
  if (required) scope(required);
  const [v] = wire(envelope,8192);
  exactKeys(v,["body","signature"]);
  const b=v.body;
  exactKeys(b,["protocol","version","purpose","evidence_id","signer_id","private_commitment","scope"]);
  ensure(b.protocol===PROTOCOL && b.version===EVIDENCE_VERSION && b.purpose==="integrity_evidence_not_release_approval","invalid_protocol");
  scope(b.scope); hex(b.evidence_id,32); hex(b.private_commitment,32);
  const pk=bytes(key,32);
  ensure(pk.length===32,"public_key_length");
  ensure(equal(await hash(domain("signer-id"),pk),hex(b.signer_id,32)),"untrusted_signer");
  ensure(!expected || b.evidence_id===expected,"unexpected_evidence_id");
  ensure(!required || b.scope===required,"unexpected_scope");
  let valid;
  try {
    const pub=await crypto.subtle.importKey("raw",pk,{name:"Ed25519"},false,["verify"]);
    valid=await crypto.subtle.verify({name:"Ed25519"},pub,hex(v.signature,64),
      concat(domain("signature"),ENCODER.encode(canonical(b))));
  } catch (e) { if(e instanceof Rejected) throw e; throw new Rejected("ed25519_unavailable_or_invalid"); }
  ensure(valid,"invalid_signature");
  return b;
}
async function tree(leaves,node,empty,start=0,end=leaves.length) {
  const n=end-start;
  if (!n) return hash(domain(empty));
  if (n===1) return leaves[start];
  let k=1; while(k*2<n) k*=2;
  return hash(domain(node),await tree(leaves,node,empty,start,start+k),await tree(leaves,node,empty,start+k,end));
}
async function openCheck(b, manifest) {
  const [m,raw]=wire(manifest,4*CHUNK);
  exactKeys(m,["protocol","version","evidence_id","opening_nonce","scope","planner_version","analysis_version",
    "input_format","output_format","chunk_bytes","artifacts","artifact_root"]);
  ensure(m.protocol===PROTOCOL && m.version===EVIDENCE_VERSION && m.evidence_id===b.evidence_id &&
    m.scope===b.scope && m.planner_version==="0.3.0-preview.1","manifest_binding");
  hex(m.opening_nonce,32); hex(m.artifact_root,32);
  ensure(m.chunk_bytes===CHUNK && ["arrow","parquet"].includes(m.input_format) &&
    ["arrow","parquet"].includes(m.output_format),"invalid_format");
  const analysis=b.scope==="release_and_analysis_replayed";
  ensure(m.analysis_version===(analysis?"0.4.0-preview.1":null),"analysis_version");
  ensure(equal(await hash(domain("private-commitment"),raw),hex(b.private_commitment,32)),"commitment_mismatch");
  ensure(Array.isArray(m.artifacts),"invalid_artifacts");
  integer(m.artifacts.length,8,270);
  const ids=[],roles=[],src=[],dst=[],leaves=[];
  let total=0;
  for (const d of m.artifacts) {
    exactKeys(d,["id","role","table","bytes","sha256","chunk_count","merkle_root"]);
    ensure(["source","output","contract","policy","planner","spec","release_report","release_manifest","analysis_report","runtime_manifest"].includes(d.role),"invalid_role");
    if (["source","output"].includes(d.role)) {
      uid(d.table); ensure(d.id===d.role+":"+d.table,"invalid_artifact_id");
      (d.role==="source"?src:dst).push(d.table);
    } else { ensure(d.table===null && d.id===d.role,"invalid_artifact_id"); roles.push(d.role); }
    integer(d.bytes,0,8*1024**3); integer(d.chunk_count,0,8192);
    ensure(d.chunk_count===Math.ceil(d.bytes/CHUNK),"chunk_count");
    hex(d.sha256,32); hex(d.merkle_root,32);
    total+=d.bytes; ids.push(d.id);
    leaves.push(await hash(domain("artifact"),ENCODER.encode(canonical(d))));
  }
  ensure(total<=64*1024**3 && ids.every((v,i)=>i===0 || ids[i-1]<v),"artifact_order_or_size");
  ensure(sameSet(roles,["contract","policy","planner","release_report","release_manifest","runtime_manifest",
    ...(analysis?["spec","analysis_report"]:[])]) && src.length>0 && sameSet(src,dst),"artifact_roles");
  ensure(equal(await tree(leaves,"bundle-node","bundle-empty"),hex(m.artifact_root,32)),"artifact_root_mismatch");
  return m;
}
function u64(n) { const b=new Uint8Array(8); new DataView(b.buffer).setBigUint64(0,BigInt(n)); return b; }
async function chunkCheck(b,m,proof,chunk) {
  const [p]=wire(proof,8192);
  exactKeys(p,["protocol","evidence_id","artifact_id","index","siblings"]);
  ensure(p.protocol===PROTOCOL && p.evidence_id===b.evidence_id,"proof_binding");
  const d=m.artifacts.find(x=>x.id===p.artifact_id);
  ensure(d,"artifact_not_found"); integer(p.index,0,d.chunk_count-1);
  ensure(Array.isArray(p.siblings) && p.siblings.length<=14,"proof_length");
  const siblings=p.siblings.map(x=>hex(x,32)); let pos=0;
  const block=bytes(chunk,CHUNK);
  ensure(block.length===Math.min(CHUNK,d.bytes-p.index*CHUNK),"chunk_size");
  const leaf=await hash(domain("chunk"),u64(p.index),u64(block.length),block);
  async function walk(i,n) {
    if(n===1) return leaf;
    let k=1; while(k*2<n) k*=2;
    if(i<k) {
      const left=await walk(i,k); ensure(pos<siblings.length,"short_proof");
      return hash(domain("file-node"),left,siblings[pos++]);
    }
    const right=await walk(i-k,n-k); ensure(pos<siblings.length,"short_proof");
    return hash(domain("file-node"),siblings[pos++],right);
  }
  const root=await walk(p.index,d.chunk_count);
  ensure(pos===siblings.length && equal(root,hex(d.merkle_root,32)),"chunk_merkle_mismatch");
}
const JOBS=Object.freeze({validate:[CAP],plan:[CAP,CAP],csv:[CAP],tsv:[CAP],semicolon:[CAP],jsonl:[CAP],text:[CAP],
  public:[8192,32],opening:[8192,32,4*CHUNK],chunk:[8192,32,4*CHUNK,8192,CHUNK]});
function validateJob(job) {
  exactKeys(job,["v","id","op","inputs","expected","scope"]);
  ensure(job.v===1 && typeof job.id==="string" && /^[a-f0-9]{32}$/.test(job.id),"invalid_job");
  ensure(typeof job.op==="string" && Object.hasOwn(JOBS,job.op),"invalid_operation");
  ensure(Array.isArray(job.inputs) && job.inputs.length===JOBS[job.op].length,"invalid_input_slots");
  ensure(typeof job.expected==="string" && job.expected.length<=64 && typeof job.scope==="string" && job.scope.length<=40,"invalid_expectations");
  if(Object.hasOwn(MODES,job.op)) ensure(!job.expected && !job.scope,"unexpected_expectations");
  for(let i=0;i<job.inputs.length;i++) bytes(job.inputs[i],JOBS[job.op][i]);
}
async function runRust(op,inputs,wasm) {
  ensure(wasm instanceof Uint8Array && wasm.length>0,"wasm_unavailable");
  const mod=await WebAssembly.compile(wasm);
  ensure(WebAssembly.Module.imports(mod).length===0,"wasm_host_imports");
  const {exports:x}=await WebAssembly.instantiate(mod,{});
  ensure(x.zl_abi()===1 && x.memory instanceof WebAssembly.Memory,"wasm_abi");
  for(let i=0;i<inputs.length;i++) {
    const b=new Uint8Array(inputs[i]);
    const p=x.zl_reserve(i,b.length);
    ensure(p>0 && p+b.length<=x.memory.buffer.byteLength,"wasm_input_bounds");
    new Uint8Array(x.memory.buffer,p,b.length).set(b);
  }
  const n=x.zl_run(MODES[op]), p=x.zl_result_ptr();
  ensure(n>0 && n<=CAP && p>0 && p+n<=x.memory.buffer.byteLength,"wasm_output_bounds");
  return JSON.parse(DECODER.decode(new Uint8Array(x.memory.buffer,p,n)));
}
async function executeJob(job,wasm) {
  validateJob(job);
  if(Object.hasOwn(MODES,job.op)) return runRust(job.op,job.inputs,wasm);
  const b=await publicCheck(job.inputs[0],job.inputs[1],job.expected,job.scope);
  let status="trusted_signature_verified_commitment_unopened";
  if(job.op!=="public") {
    const m=await openCheck(b,job.inputs[2]);
    status="private_commitment_opened_not_file_verification";
    if(job.op==="chunk") {
      await chunkCheck(b,m,job.inputs[3],job.inputs[4]);
      status="private_chunk_membership_verified_not_release_approval";
    }
  }
  return {status,evidence_id:b.evidence_id,scope:b.scope};
}
