// Independent envelope and optional token verification. No product imports.
// Usage: node scripts/verify-vault.mjs SNAPSHOT PASS_FILE [TOKEN_KEY_FILE]
import fs from "node:fs";
import {createDecipheriv,createHash,createHmac,pbkdf2Sync,timingSafeEqual} from "node:crypto";

function requireValid(ok) { if (!ok) throw Error("rejected"); }
function load(path,limit,secret=false) {
  const info=fs.lstatSync(path);
  requireValid(info.isFile() && info.size<=limit);
  const fd=fs.openSync(path,fs.constants.O_RDONLY | (fs.constants.O_NOFOLLOW||0));
  try {
    const s=fs.fstatSync(fd);
    requireValid(s.isFile() && info.dev===s.dev && info.ino===s.ino && info.size===s.size);
    if(secret && process.platform!=="win32") requireValid(!(s.mode & 0o077) && s.uid===process.geteuid());
    const buf=Buffer.alloc(s.size);
    requireValid(fs.readSync(fd,buf,0,s.size,0)===s.size);
    return buf;
  } finally { fs.closeSync(fd); }
}
function authenticated(key,iv,role,aad,ct) {
  const dec=createDecipheriv("aes-256-gcm",key,iv,{authTagLength:16});
  dec.setAAD(Buffer.concat([Buffer.from("ZeroLeak/vault/v1/"+role+"\0"),aad]));
  dec.setAuthTag(ct.subarray(-16));
  const first=dec.update(ct.subarray(0,-16));
  try { return Buffer.concat([first,dec.final()]); }
  finally { first.fill(0); }
}
function verify() {
  const args=process.argv.slice(2);
  requireValid(args.length===2||args.length===3);
  const b=load(args[0],8388608),password=load(args[1],1024,true);
  const utf8=new TextDecoder("utf-8",{fatal:true,ignoreBOM:true});
  const s=utf8.decode(password);
  requireValid([...s].length>=16 && s.trim() && !/[\x00-\x1f\x7f]/.test(s));
  requireValid(b.length>132 && b.subarray(0,8).equals(Buffer.from("ZLVAULT1")) && b.readUInt32BE(24)>0);
  const kek=pbkdf2Sync(password,b.subarray(28,44),600000,32,"sha256");
  password.fill(0);
  let key,body,tokenKey;
  try {
    key=authenticated(kek,b.subarray(44,56),"wrap",b.subarray(0,68),b.subarray(68,116));
    body=authenticated(key,b.subarray(56,68),"data",b.subarray(0,116),b.subarray(116));
    const doc=JSON.parse(utf8.decode(body));
    requireValid(Array.isArray(doc)&&doc.length===4);
    const [sc,sp,rows,file]=doc;
    for(const x of [sc,sp])requireValid(typeof x==="string"&&Buffer.byteLength(x)<=1048576);
    const c=JSON.parse(sc),p=JSON.parse(sp);
    requireValid(typeof c.dataset_id==="string"&&typeof p.release_id==="string");
    const spaces=new Set(Object.values(p.rules).filter(r=>r.kind==="pseudonymize").map(r=>r.namespace));
    if(file!==null){
      const raw=Buffer.from(file,"base64");
      requireValid(raw.length<=4194304&&raw.toString("base64")===file);
      raw.fill(0);
    }
    if(args[2]){tokenKey=load(args[2],32,true);requireValid(tokenKey.length===32&&rows.length>0)}
    const values=new Set(),tokens=new Set();
    requireValid(Array.isArray(rows)&&rows.length<=20000);
    for(const row of rows){
      requireValid(Array.isArray(row)&&row.length===3);
      const [n,t,v]=row,id=JSON.stringify([n,v]);
      requireValid(typeof v==="string"&&v.length&&Buffer.byteLength(v)<=4096&&Buffer.from(v).toString()===v);
      requireValid(typeof n==="string"&&spaces.has(n)&&typeof t==="string"&&/^zl1_[a-f0-9]{64}$/.test(t));
      requireValid(!tokens.has(t)&&!values.has(id));tokens.add(t);values.add(id);
      if(tokenKey){
        const h=createHmac("sha256",tokenKey);
        for(const x of ["ZeroLeak/token/v1",c.dataset_id,p.release_id,n,v]){
          const length=Buffer.alloc(4);length.writeUInt32BE(Buffer.byteLength(x));
          h.update(length).update(x);
        }
        requireValid(timingSafeEqual(h.digest(),Buffer.from(t.slice(4),"hex")));
      }
    }
    return {status:"envelope_verified",snapshot_sha256:createHash("sha256").update(b).digest("hex"),
      revision:b.readUInt32BE(24),entries:rows.length,token_values_checked:tokenKey?rows.length:0,planner_replayed:false};
  } finally { for(const x of [key,body,kek,tokenKey])x?.fill(0); }
}
try{process.stdout.write(JSON.stringify(verify())+"\n")}
catch{process.stderr.write('{"status":"rejected"}\n');process.exitCode=2}
