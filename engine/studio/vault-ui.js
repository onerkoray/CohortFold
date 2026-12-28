const vaultModes={
 create:["Encrypt & download","Save a validated contract and policy with an optional attachment. Mappings start empty."],
 verify:["Verify snapshot","Authenticate both encryption layers and validate the project with Rust WASM."],
 restore:["Replace current draft","Restore only the contract and policy. Keep the original file for its mappings and attachment.","Replace the current workspace with decrypted project metadata."],
 rotate:["Rotate & download","Set a new passphrase and data key. Existing pseudonyms stay unchanged."],
 add:["Add & download","Use your release key and the namespace from the encrypted policy. Enter the exact text, including spaces.","Store this original and its pseudonym in the new encrypted snapshot."],
 reveal:["Reveal for 30 seconds","Enter an exact namespace and token. Only the selected original will be displayed.","Display this private original on screen."],
 extract:["Download plaintext","The attachment is downloaded as a binary file without its original name. Open only trusted files.","Save a decrypted copy outside the vault."],
 retire:["Remove mappings & download","Keep the project and attachment. Earlier copies still hold their mappings.","Remove every mapping from the new snapshot."]
};
let vaultEpoch=0,vaultTimer,vaultBusy=false,vaultRunning=false;
function clearVault(){
 ++vaultEpoch;clearTimeout(vaultTimer);
 if(vaultRunning)cancelActive();
 vaultBusy=vaultRunning=false;
 for(const i of $("v-form").querySelectorAll("input")){i.value="";i.checked=false}
 $("v-submit").disabled=false;$("v-mode").disabled=false;
 t("v-state","Locked");t("v-result","No active receipt.");t("v-output","");t("v-digest","");
}
function vaultMode(){
 const op=$("v-mode").value;clearVault();
 for(const label of document.querySelectorAll("[data-modes]")){
  const modes=label.dataset.modes;
  label.hidden=modes==="existing"?op==="create":!modes.split(" ").includes(op);
  const input=label.querySelector("input");
  input.required=!label.hidden&& !["v-att","v-pin"].includes(input.id);
  input.disabled=label.hidden;
 }
 const [title,help,consent]=vaultModes[op];t("v-submit",title);t("v-help",help);t("v-consent-text",consent||"");
}
function vaultDownload(file,bytes){
 const url=URL.createObjectURL(new Blob([bytes],{type:"application/octet-stream"}));
 const a=document.createElement("a");a.download=file;a.href=url;a.click();
 setTimeout(()=>URL.revokeObjectURL(url),1000);
}
$("v-mode").addEventListener("change",vaultMode);
action("v-clear",clearVault);
action("v-lock",()=>{resetDemo();status("Workspace reset. Downloaded files are unchanged.")});
window.addEventListener("pagehide",clearVault);
document.addEventListener("visibilitychange",()=>{if(document.hidden&&state.tab==="vault")clearVault()});
form("v-form",async()=>{
 if(active||vaultBusy)throw new Error("another_job_running");
 clearTimeout(vaultTimer);const epoch=++vaultEpoch,revision=state.rev;
 const op=$("v-mode").value,creating=op==="create";
 vaultBusy=true;$("v-submit").disabled=true;$("v-mode").disabled=true;
 t("v-output","");t("v-digest","");t("v-result","Processing locally…");t("v-state","Working");
 try{
  const params={mode:op,pass:$("v-pass").value,next:$("v-next").value,consent:$("v-allow").checked,
   namespace:$("v-ns").value,value:$("v-value").value,token:$("v-token").value,pin:$("v-pin").value.trim(),
   attach:creating&&!!$("v-att").files.length};
  const match=$("v-confirm").value;
  for(const id of ["v-pass","v-next","v-confirm","v-value","v-token"])$(id).value="";
  $("v-allow").checked=false;
  if((creating||op==="rotate")&&match!==(creating?params.pass:params.next))throw new Error("passphrase_confirmation");
  const empty=()=>new ArrayBuffer(0);
  const inputs=await Promise.all([creating?empty():fileBytes("v-file",8388608),creating?jsonBytes(state.c):empty(),
   creating?jsonBytes(state.p):empty(),op==="add"?fileBytes("v-key",32):empty(),params.attach?fileBytes("v-att",4194304):empty()]);
  if(epoch!==vaultEpoch)return;
  vaultRunning=true;
  const r=await job("vault",inputs,{params});
  if(epoch!==vaultEpoch||revision!==state.rev)return;
  vaultRunning=false;
  if(op==="restore"){
   assertEditorShape(r.c,r.p);
   for(const rule of Object.values(r.p.rules))if(rule.kind==="bucket"&&!Number.isSafeInteger(rule.width))throw new Error("studio_integer_limit");
   adoptPair(r.c,r.p,r.plan);
  }
  if(r.blob)vaultDownload("zeroleak-r"+r.revision+".zlv",r.blob);
  if(r.file)vaultDownload("private-attachment.bin",r.file);
  t("v-digest","SHA-256 · "+r.pin);
  t("v-result","Revision "+r.revision+" · "+r.count+" mappings · "+(r.hasFile?"Attachment included":"No attachment")+
   (r.blob?" · Save the new file and verify it before retiring any previous copy.":op==="restore"?" · Project restored.":" · Authenticated."));
  if(r.token)t("v-output",r.token);
  if(op==="reveal"){t("v-output",r.value);vaultTimer=setTimeout(()=>t("v-output",""),30000)}
  status("Vault operation completed locally. Keys are not retained between operations.");
 }catch(e){
  if(epoch!==vaultEpoch)return;
  t("v-result","Rejected. Check the snapshot, phrase, pin and selected operation. No output produced.");throw e;
 }finally{
  if(epoch===vaultEpoch){
   vaultBusy=vaultRunning=false;t("v-state","Locked");
   $("v-submit").disabled=false;$("v-mode").disabled=false;
   for(const i of $("v-form").querySelectorAll("input")){i.value="";i.checked=false}
  }
 }
});
vaultMode();
