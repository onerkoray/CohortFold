/* One-shot dedicated worker. The generated file defines WASM_BASE64. */
let started=false;
self.onmessage=async event=>{
  if(started) { self.close(); return; }
  started=true;
  const job=event.data;
  let id=null, result;
  try {
    if(typeof job?.id==="string" && /^[a-f0-9]{32}$/.test(job.id)) id=job.id;
    const start=performance.now();
    const wasm=Object.hasOwn(MODES,job?.op)
      ? Uint8Array.from(atob(WASM_BASE64),c=>c.charCodeAt(0)) : new Uint8Array();
    result={v:1,id,ok:true,result:await executeJob(job,wasm),elapsed_ms:performance.now()-start};
  } catch(e) {
    result={v:1,id,ok:false,code:e instanceof Rejected?e.code:"worker_execution_failed"};
  }
  self.postMessage(result);
  self.close();
};
