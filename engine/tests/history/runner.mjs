import fs from 'node:fs';
import vm from 'node:vm';
const text=fs.readFileSync(0,'utf8');
vm.runInThisContext(['simulation','history'].map(f=>fs.readFileSync('studio/'+f+'.js','utf8')).join('\n')+'\nglobalThis.api={hSim,hInspect,strictJSON}');
try{
 const v=api.strictJSON(text);
 console.log(JSON.stringify(process.argv[2]==='inspect'?api.hInspect(v):api.hSim(v)));
}catch{process.exitCode=2}
