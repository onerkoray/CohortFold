// Compare the homepage counts to the default synthetic Studio calculation.
// Run only on a trusted checkout. Child code has no dependency on the DOM.
import {readFileSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
import assert from 'node:assert/strict';
import cohortModel from '../web/site.js';
const read = name => readFileSync(new URL('../'+name, import.meta.url),'utf8');
const studio = name => read('engine/studio/'+name+'.js');
const defaults = studio('history-ui').match(/^const hDefault=.*;$/m);
assert.ok(defaults, 'Review changes to the default scenario');
const input = [studio('simulation'),studio('history'),defaults[0],
  'console.log(JSON.stringify([2,3,5,8,10].map(k=>hSim({...hDefault,k}).metrics)))'].join('\n');
const results=JSON.parse(execFileSync(process.execPath,['-'],{input,encoding:'utf8'}));
const model=cohortModel();
assert.equal(model.members.length,108);
assert.deepEqual(model.members[0],[
  {band:'60–71',single:22,linked:22},
  {band:'63–71',single:17,linked:13},
  {band:'60–74',single:26,linked:11},
  {band:'64–71',single:14,linked:4}
]);
// Independently rebuild the size of each age band and each linked subgroup
// from the displayed bands. A matching total alone could hide swapped members.
let groups=[model.members];
for(let j=0;j<4;j++){
  function partition(rows){
    const buckets=new Map();
    for(const row of rows){
      const band=row[j].band;
      if(!buckets.has(band))buckets.set(band,[]);
      buckets.get(band).push(row);
    }
    return [...buckets.values()];
  }
  for(const block of partition(model.members)){
    for(const row of block)assert.equal(row[j].single,block.length);
  }
  groups=groups.flatMap(partition);
  for(const block of groups){
    for(const row of block)assert.equal(row[j].linked,block.length);
  }
}
const html=read('web/index.html');
const thresholds=Array.from(html.matchAll(/<option(?: selected)?>(\d+)<\/option>/g),m=>Number(m[1]));
assert.deepEqual(thresholds,results.map(m=>m.min_k));
for(const actual of results){
  assert.equal(actual.cohort,108);
  const k=actual.min_k;
  const expected=actual.series.map(x=>[x.fixed.below_k,x.history.below_k,x.history.composition_below_k]);
  assert.deepEqual(model.series(k),expected);
  for(const row of model.members){
    row.forEach(({single,linked},j)=>{
      assert.ok(linked>0 && linked<=single && (!j || linked<=row[j-1].linked));
      const minimum=Math.min(...row.slice(0,j+1).map(v=>v.single));
      assert.equal(model.classify(row,j,k),minimum<k?'alone':linked<k?'linked':'regular');
    });
  }
}
const counts=model.series(5);
const preview=read("engine/studio/workspace.js").match(/^const previewCounts=(.*);$/m);
assert.deepEqual(JSON.parse(preview[1]),counts,"Studio dashboard and homepage must agree");
assert.deepEqual(counts.at(-1),[6,49,41],'Review the README, guide and product example');
assert.ok(html.includes('<option selected>5</option>'));
assert.ok(html.includes('id="combined">49</strong>') && html.includes('id="single">6</strong>'));
for (const [i,cls] of ['orange','blue'].entries()){
  const line=html.match(new RegExp('<g class="'+cls+'"><polyline class="trace" points="([^"]+)"'));
  assert.ok(line, cls);
  assert.deepEqual(line[1].split(' '),counts.map((v,j)=>(48+132*j)+','+(178-3*v[i])));
}
console.log('PASS 108 member histories, 5 thresholds, 4 releases, Studio counts and chart geometry');
