/* Dedicated one-shot portable worker; Phase 6 engine is included unchanged. */
let started=false;
self.onmessage=async event=>{
 if(started){self.close();return}started=true;
 const job=event.data;let id=null,result;
 try {
  if(typeof job?.id==="string"&&/^[a-f0-9]{32}$/.test(job.id))id=job.id;
  const start=performance.now();
  if(job?.op==="history"||job?.op==="history_inspect"){
    exactKeys(job,["v","id","op","params","inputs"]);
    ensure(job.v===1&&id!==null&&Array.isArray(job.inputs),"invalid_history_job");
    if(job.op==="history"){
      ensure(job.inputs.length===0,"history_inputs");result=hSim(job.params);
    }else{
      ensure(job.inputs.length===1&&job.params===null,"history_inputs");
      result=hInspect(strictJSON(DECODER.decode(bytes(job.inputs[0],2097152))));
    }
  }else if(job?.op==="vault"){
    try{result=await vaultJob(job,Uint8Array.from(atob(WASM_BASE64),c=>c.charCodeAt(0)))}
    catch{throw new Rejected("vault_rejected_check_file_passphrase_scope_and_pin")}
  }else if(job?.op==="simulate"){
    exactKeys(job,["v","id","op","params"]);ensure(job.v===1&&id!==null,"invalid_job");
    result=simulate(job.params);
  }else if(job?.op==="inspect"){
    exactKeys(job,["v","id","op","inputs"]);ensure(job.v===1&&id!==null&&Array.isArray(job.inputs)&&job.inputs.length===1,"invalid_job");
    const raw=bytes(job.inputs[0],4*1024*1024);
    result=inspectNative(strictJSON(DECODER.decode(raw)));
  }else{
    const wasm=Object.hasOwn(MODES,job?.op)?Uint8Array.from(atob(WASM_BASE64),c=>c.charCodeAt(0)):new Uint8Array();
    result=await executeJob(job,wasm);
  }
  self.postMessage({v:1,id,ok:true,result,elapsed_ms:performance.now()-start});
 }catch(e){
  const code=e instanceof Rejected?e.code:typeof e?.message==="string"&&/^[a-z0-9_]{1,64}$/.test(e.message)?e.message:"worker_execution_failed";
  self.postMessage({v:1,id,ok:false,code});
 }
 self.close();
};
